"""Excel → PostgreSQL import pipeline (insert-only, never updates existing rows)."""

from __future__ import annotations

from pathlib import Path

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.catalog import Course, CourseTypeAssignment, CourseTypeTag, Section
from app.models.enums import (
    AssigneeKind,
    CourseTypeCategory,
    OfferingGroup,
    TermSeason,
    TermStatus,
)
from app.models.offerings import CourseOffering, TeachingAssignment
from app.models.people import Assignee, Batch, Faculty, FacultyRole
from app.models.planning import (
    CoursePrerequisite,
    CoursePrerequisiteProgram,
    PlannedCoreStrength,
)
from app.models.reference import (
    CurriculumSlot,
    Department,
    FacultyRank,
    Program,
    RoleType,
    Term,
)
from app.services.audit import record_audit
from app.services.excel_import.normalize import (
    DEPARTMENT_BUCKETS,
    PROGRAM_NAMES,
    RANK_LABELS,
    categorize_course_type,
    map_rank_code,
    normalize_name,
    parse_batch_header,
    parse_credit_hours,
    parse_int,
    parse_section_code,
    re_code,
)
from app.services.excel_import.reader import WorkbookData, read_workbook
from app.services.excel_import.report import (
    ImportIssue,
    ImportReport,
    IssueSeverity,
    StepStats,
    new_report,
)


class ExcelImportService:
    """
    Import workbook data with safety rules:
    - Validate before insert
    - Never UPDATE existing natural-key rows
    - Skip existing records and report them
    - Collect a detailed issue report
    """

    def __init__(self, db: Session) -> None:
        self.db = db

    def import_workbook(
        self,
        *,
        file_path: str | Path,
        term_name: str,
        season: TermSeason,
        year: int,
        dry_run: bool = False,
        mode: str = "best_effort",
    ) -> ImportReport:
        report = new_report(
            source_file=str(file_path),
            term_name=term_name,
            dry_run=dry_run,
            mode=mode,
        )

        try:
            workbook = read_workbook(file_path)
        except Exception as exc:  # noqa: BLE001 — surface as report error
            report.add_issue(
                ImportIssue(
                    severity=IssueSeverity.error,
                    sheet="(file)",
                    code="workbook_unreadable",
                    message=str(exc),
                )
            )
            report.finalize()
            return report

        if not workbook.sheet_names:
            report.add_issue(
                ImportIssue(
                    severity=IssueSeverity.error,
                    sheet="(file)",
                    code="empty_workbook",
                    message="Workbook has no sheets",
                )
            )
            report.finalize()
            return report

        # Context caches (name/code → id), filled as we insert/lookup
        ctx: dict[str, object] = {}

        self._ensure_reference_data(report, ctx, term_name, season, year)
        self._import_courses(report, workbook, ctx)
        self._import_faculty(report, workbook, ctx)
        self._import_preferences(report, workbook, ctx)
        self._import_prerequisites(report, workbook, ctx)
        self._import_core_strengths(report, workbook, ctx)
        self._import_advisor_roles(report, workbook, ctx)

        if dry_run or (mode == "strict" and report.error_count() > 0):
            self.db.rollback()
            if mode == "strict" and report.error_count() > 0 and not dry_run:
                report.add_issue(
                    ImportIssue(
                        severity=IssueSeverity.info,
                        sheet="(pipeline)",
                        code="strict_abort",
                        message="Strict mode: no rows were committed because errors exist",
                    )
                )
            elif dry_run:
                report.add_issue(
                    ImportIssue(
                        severity=IssueSeverity.info,
                        sheet="(pipeline)",
                        code="dry_run",
                        message="Dry run: validation only, nothing was committed",
                    )
                )
        else:
            self.db.commit()
            inserted = sum(s.inserted for s in report.stats)
            term_id = ctx.get("term_id")
            record_audit(
                self.db,
                action="workbook.imported",
                message=f"Imported {term_name} workbook",
                entity_type="term",
                entity_id=int(term_id) if isinstance(term_id, int) else None,
                details={
                    "term_name": term_name,
                    "inserted": inserted,
                    "mode": mode,
                    "source_file": Path(report.source_file).name,
                },
                commit=True,
            )

        report.finalize()
        return report

    # ------------------------------------------------------------------ refs
    def _ensure_reference_data(
        self,
        report: ImportReport,
        ctx: dict[str, object],
        term_name: str,
        season: TermSeason,
        year: int,
    ) -> None:
        stats = StepStats(step="reference")

        departments = {
            "CS": "Computer Science",
            "SH": "Sciences & Humanities",
            "EE_CE": "Electrical & Computer Engineering",
        }
        dept_ids: dict[str, int] = {}
        for code, name in departments.items():
            existing = self.db.scalars(
                select(Department).where(Department.code == code)
            ).first()
            if existing:
                dept_ids[code] = existing.id
                stats.skipped_existing += 1
            else:
                dept = Department(code=code, name=name)
                self.db.add(dept)
                self.db.flush()
                dept_ids[code] = dept.id
                stats.inserted += 1

        rank_ids: dict[str, int] = {}
        for code, (rank_code, rank_name, sort_order) in RANK_LABELS.items():
            existing = self.db.scalars(
                select(FacultyRank).where(FacultyRank.code == rank_code)
            ).first()
            if existing:
                rank_ids[code] = existing.id
                stats.skipped_existing += 1
            else:
                rank = FacultyRank(code=rank_code, name=rank_name, sort_order=sort_order)
                self.db.add(rank)
                self.db.flush()
                rank_ids[code] = rank.id
                stats.inserted += 1

        program_ids: dict[str, int] = {}
        for code, name in PROGRAM_NAMES.items():
            existing = self.db.scalars(select(Program).where(Program.code == code)).first()
            if existing:
                program_ids[code] = existing.id
                stats.skipped_existing += 1
            else:
                dept_id = dept_ids.get("CS") if code in {"CS", "SE", "AI", "MS_CS", "MS_DS", "MS"} else None
                program = Program(code=code, name=name, department_id=dept_id)
                self.db.add(program)
                self.db.flush()
                program_ids[code] = program.id
                stats.inserted += 1

        term = self.db.scalars(select(Term).where(Term.name == term_name)).first()
        if term:
            stats.skipped_existing += 1
            if term.season != season or term.year != year:
                report.add_issue(
                    ImportIssue(
                        severity=IssueSeverity.warning,
                        sheet="(term)",
                        code="term_exists_mismatch",
                        message=(
                            f"Term '{term_name}' already exists with "
                            f"{term.season.value}/{term.year}; using existing row (not overwritten)"
                        ),
                    )
                )
        else:
            term = Term(
                name=term_name,
                season=season,
                year=year,
                status=TermStatus.draft,
            )
            self.db.add(term)
            self.db.flush()
            stats.inserted += 1

        # Placeholder assignee
        placeholder = self.db.scalars(
            select(Assignee).where(
                Assignee.kind == AssigneeKind.placeholder,
                Assignee.label == "No Teacher Assigned",
            )
        ).first()
        if not placeholder:
            placeholder = Assignee(
                kind=AssigneeKind.placeholder,
                label="No Teacher Assigned",
            )
            self.db.add(placeholder)
            self.db.flush()
            stats.inserted += 1
        else:
            stats.skipped_existing += 1

        # Department bucket assignees
        for key, mapped in DEPARTMENT_BUCKETS.items():
            if mapped is None:
                continue
            dept_code, _ = mapped
            dept_id = dept_ids[dept_code]
            existing_a = self.db.scalars(
                select(Assignee).where(
                    Assignee.kind == AssigneeKind.department,
                    Assignee.department_id == dept_id,
                )
            ).first()
            if existing_a:
                stats.skipped_existing += 1
            else:
                self.db.add(
                    Assignee(kind=AssigneeKind.department, department_id=dept_id)
                )
                self.db.flush()
                stats.inserted += 1

        # Role types used by advisor sheet
        for code, name in {
            "hod": "Head of Department",
            "director": "Director",
            "batch_advisor": "Batch Advisor",
            "gpc_coordinator": "GPC Coordinator",
            "fyp_coordinator": "FYP Coordinator",
            "other_role": "Other Role",
        }.items():
            existing_rt = self.db.scalars(
                select(RoleType).where(RoleType.code == code)
            ).first()
            if existing_rt:
                stats.skipped_existing += 1
            else:
                self.db.add(RoleType(code=code, name=name))
                self.db.flush()
                stats.inserted += 1

        self.db.flush()
        ctx["dept_ids"] = dept_ids
        ctx["rank_ids"] = rank_ids
        ctx["program_ids"] = program_ids
        ctx["term_id"] = term.id
        ctx["placeholder_assignee_id"] = placeholder.id
        report.stats.append(stats)

    # ---------------------------------------------------------------- courses
    def _import_courses(
        self,
        report: ImportReport,
        workbook: WorkbookData,
        ctx: dict[str, object],
    ) -> None:
        stats = StepStats(step="courses")
        existing_courses = list(self.db.scalars(select(Course)).all())
        course_ids: dict[str, int] = {c.code: c.id for c in existing_courses}
        # also index by normalized name for prerequisite matching
        course_by_name: dict[str, list[int]] = {}
        for c in existing_courses:
            course_by_name.setdefault(normalize_name(c.name).lower(), []).append(c.id)

        tag_ids: dict[str, int] = {
            t.label: t.id for t in self.db.scalars(select(CourseTypeTag)).all()
        }

        for row in workbook.courses:
            if not row.code:
                report.add_issue(
                    ImportIssue(
                        severity=IssueSeverity.error,
                        sheet="Courses",
                        row=row.row,
                        column="A",
                        code="missing_course_code",
                        message="Course code is required",
                        raw_value=row.name,
                    )
                )
                stats.skipped_invalid += 1
                continue
            if not row.name:
                report.add_issue(
                    ImportIssue(
                        severity=IssueSeverity.error,
                        sheet="Courses",
                        row=row.row,
                        column="B",
                        code="missing_course_name",
                        message=f"Course name missing for code {row.code}",
                        raw_value=row.code,
                    )
                )
                stats.skipped_invalid += 1
                continue

            credits = parse_credit_hours(row.credit_hours)
            if credits is None:
                report.add_issue(
                    ImportIssue(
                        severity=IssueSeverity.error,
                        sheet="Courses",
                        row=row.row,
                        column="D",
                        code="invalid_credit_hours",
                        message=f"Invalid credit hours for {row.code}",
                        raw_value=row.credit_hours,
                    )
                )
                stats.skipped_invalid += 1
                continue

            if row.code in course_ids:
                stats.skipped_existing += 1
                report.add_issue(
                    ImportIssue(
                        severity=IssueSeverity.info,
                        sheet="Courses",
                        row=row.row,
                        code="course_already_entered",
                        message=f"This course is already entered: {row.code}",
                        raw_value=row.code,
                    )
                )
                continue

            course = Course(
                code=row.code,
                name=row.name,
                credit_hours=credits,
                is_active=True,
            )
            self.db.add(course)
            self.db.flush()
            course_ids[row.code] = course.id
            course_by_name.setdefault(normalize_name(row.name).lower(), []).append(
                course.id
            )
            stats.inserted += 1

            if row.course_type:
                tag_id = tag_ids.get(row.course_type)
                if tag_id is None:
                    tag = CourseTypeTag(
                        code=re_code(row.course_type),
                        label=row.course_type,
                        category=CourseTypeCategory(
                            categorize_course_type(row.course_type)
                        ),
                    )
                    # unique code collision → append suffix
                    existing_code = self.db.scalars(
                        select(CourseTypeTag).where(CourseTypeTag.code == tag.code)
                    ).first()
                    if existing_code:
                        tag_ids[row.course_type] = existing_code.id
                        tag_id = existing_code.id
                    else:
                        self.db.add(tag)
                        self.db.flush()
                        tag_ids[row.course_type] = tag.id
                        tag_id = tag.id
                        stats.inserted += 1
                self.db.add(
                    CourseTypeAssignment(course_id=course.id, course_type_tag_id=tag_id)
                )

        ctx["course_ids"] = course_ids
        ctx["course_by_name"] = course_by_name
        report.stats.append(stats)

    # ---------------------------------------------------------------- faculty
    def _import_faculty(
        self,
        report: ImportReport,
        workbook: WorkbookData,
        ctx: dict[str, object],
    ) -> None:
        stats = StepStats(step="faculty")
        dept_ids: dict[str, int] = ctx["dept_ids"]  # type: ignore[assignment]
        rank_ids: dict[str, int] = ctx["rank_ids"]  # type: ignore[assignment]

        faculty_by_key: dict[tuple[int, str], int] = {}
        assignee_by_faculty: dict[int, int] = {}
        for f in self.db.scalars(select(Faculty)).all():
            faculty_by_key[(f.department_id, normalize_name(f.full_name).lower())] = f.id
        for a in self.db.scalars(
            select(Assignee).where(Assignee.kind == AssigneeKind.faculty)
        ).all():
            if a.faculty_id:
                assignee_by_faculty[a.faculty_id] = a.id

        name_to_assignee: dict[str, int] = {}

        all_rows = list(workbook.cs_faculty) + list(workbook.sh_faculty)
        seen_in_file: set[tuple[str, str]] = set()

        for row in all_rows:
            if not row.name:
                report.add_issue(
                    ImportIssue(
                        severity=IssueSeverity.error,
                        sheet=row.sheet,
                        row=row.row,
                        code="missing_faculty_name",
                        message="Faculty name is required",
                    )
                )
                stats.skipped_invalid += 1
                continue

            name = normalize_name(row.name)
            key = (row.department_code, name.lower())
            if key in seen_in_file:
                report.add_issue(
                    ImportIssue(
                        severity=IssueSeverity.warning,
                        sheet=row.sheet,
                        row=row.row,
                        code="duplicate_in_file",
                        message=f"Duplicate faculty in workbook: {name}",
                        raw_value=name,
                    )
                )
                continue
            seen_in_file.add(key)

            dept_id = dept_ids.get(row.department_code)
            if dept_id is None:
                report.add_issue(
                    ImportIssue(
                        severity=IssueSeverity.error,
                        sheet=row.sheet,
                        row=row.row,
                        code="unknown_department",
                        message=f"Unknown department {row.department_code}",
                    )
                )
                stats.skipped_invalid += 1
                continue

            rank_code = map_rank_code(row.designation)
            rank_id = rank_ids[rank_code]
            natural = (dept_id, name.lower())

            if natural in faculty_by_key:
                faculty_id = faculty_by_key[natural]
                stats.skipped_existing += 1
                report.add_issue(
                    ImportIssue(
                        severity=IssueSeverity.info,
                        sheet=row.sheet,
                        row=row.row,
                        code="faculty_exists",
                        message=f"Skipped existing faculty '{name}' (not overwritten)",
                    )
                )
            else:
                from app.services.faculty_sort import allocate_sort_order
                from app.services.teaching_load import default_max_courses_for_rank

                sort_order = allocate_sort_order(
                    self.db,
                    department_id=dept_id,
                    rank_id=rank_id,
                )
                faculty = Faculty(
                    department_id=dept_id,
                    rank_id=rank_id,
                    full_name=name,
                    display_name=name,
                    sort_order=sort_order,
                    max_courses=default_max_courses_for_rank(
                        self.db,
                        rank_id=rank_id,
                    ),
                    is_active=not ("on leave" in (row.designation or "").lower()),
                    on_leave="on leave" in (row.designation or "").lower(),
                )
                self.db.add(faculty)
                self.db.flush()
                faculty_id = faculty.id
                faculty_by_key[natural] = faculty_id
                stats.inserted += 1

            if faculty_id not in assignee_by_faculty:
                assignee = Assignee(kind=AssigneeKind.faculty, faculty_id=faculty_id)
                self.db.add(assignee)
                self.db.flush()
                assignee_by_faculty[faculty_id] = assignee.id
                stats.inserted += 1

            name_to_assignee[name.lower()] = assignee_by_faculty[faculty_id]

        # Map department buckets / placeholder labels for preference matching
        for a in self.db.scalars(select(Assignee)).all():
            if a.kind == AssigneeKind.placeholder and a.label:
                name_to_assignee[a.label.lower()] = a.id
            if a.kind == AssigneeKind.department and a.department_id:
                dept = self.db.get(Department, a.department_id)
                if dept:
                    if dept.code == "SH":
                        name_to_assignee["s & h department"] = a.id
                    if dept.code == "EE_CE":
                        name_to_assignee["ee & ce department"] = a.id

        ctx["faculty_by_key"] = faculty_by_key
        ctx["name_to_assignee"] = name_to_assignee
        report.stats.append(stats)

    # ------------------------------------------------------------ preferences
    def _import_preferences(
        self,
        report: ImportReport,
        workbook: WorkbookData,
        ctx: dict[str, object],
    ) -> None:
        stats = StepStats(step="preferences")
        course_ids: dict[str, int] = ctx["course_ids"]  # type: ignore[assignment]
        program_ids: dict[str, int] = ctx["program_ids"]  # type: ignore[assignment]
        term_id: int = ctx["term_id"]  # type: ignore[assignment]
        name_to_assignee: dict[str, int] = ctx["name_to_assignee"]  # type: ignore[assignment]
        placeholder_id: int = ctx["placeholder_assignee_id"]  # type: ignore[assignment]

        section_ids: dict[str, int] = {
            s.code: s.id for s in self.db.scalars(select(Section)).all()
        }
        batch_ids: dict[tuple[int, int], int] = {
            (b.entry_year, b.program_id): b.id
            for b in self.db.scalars(select(Batch)).all()
        }
        slot_ids: dict[str, int] = {
            s.label: s.id for s in self.db.scalars(select(CurriculumSlot)).all()
        }

        existing_offerings = {
            (
                o.term_id,
                o.course_id,
                o.section_id,
                o.offering_group or OfferingGroup.regular,
            ): o.id
            for o in self.db.scalars(select(CourseOffering)).all()
        }

        for row in workbook.preferences:
            if not row.code:
                continue
            if row.code not in course_ids:
                report.add_issue(
                    ImportIssue(
                        severity=IssueSeverity.error,
                        sheet="Preferences",
                        row=row.row,
                        column="C",
                        code="unknown_course_code",
                        message=f"Course code {row.code} not found in catalog",
                        raw_value=row.code,
                    )
                )
                stats.skipped_invalid += 1
                continue

            section_info = parse_section_code(row.section or "")
            if section_info is None:
                report.add_issue(
                    ImportIssue(
                        severity=IssueSeverity.error,
                        sheet="Preferences",
                        row=row.row,
                        column="E",
                        code="invalid_section",
                        message="Section must look like BCS-6A",
                        raw_value=row.section,
                    )
                )
                stats.skipped_invalid += 1
                continue

            section_code = str(section_info["code"])
            program_code = str(section_info["program_code"])
            if program_code not in program_ids:
                report.add_issue(
                    ImportIssue(
                        severity=IssueSeverity.error,
                        sheet="Preferences",
                        row=row.row,
                        code="unknown_program",
                        message=f"Program {program_code} missing",
                    )
                )
                stats.skipped_invalid += 1
                continue

            if section_code not in section_ids:
                section = Section(
                    code=section_code,
                    program_id=program_ids[program_code],
                    study_year=int(section_info["study_year"]),
                    section_letter=str(section_info["section_letter"]),
                )
                self.db.add(section)
                self.db.flush()
                section_ids[section_code] = section.id
                stats.inserted += 1

            batch_id = None
            if row.batch_label:
                parsed_batch = parse_batch_header(row.batch_label)
                if parsed_batch:
                    prog_id = program_ids[str(parsed_batch["program_code"])]
                    bkey = (int(parsed_batch["entry_year"]), prog_id)
                    if bkey not in batch_ids:
                        batch = Batch(
                            entry_year=int(parsed_batch["entry_year"]),
                            program_id=prog_id,
                            label=str(parsed_batch["label"]),
                        )
                        self.db.add(batch)
                        self.db.flush()
                        batch_ids[bkey] = batch.id
                        stats.inserted += 1
                    batch_id = batch_ids[bkey]

            slot_id = None
            if row.slot_label:
                if row.slot_label not in slot_ids:
                    slot = CurriculumSlot(
                        code=re_code(row.slot_label),
                        label=row.slot_label,
                    )
                    existing_slot = self.db.scalars(
                        select(CurriculumSlot).where(CurriculumSlot.code == slot.code)
                    ).first()
                    if existing_slot:
                        slot_ids[row.slot_label] = existing_slot.id
                    else:
                        self.db.add(slot)
                        self.db.flush()
                        slot_ids[row.slot_label] = slot.id
                        stats.inserted += 1
                slot_id = slot_ids[row.slot_label]

            students = parse_int(row.students)
            course_id = course_ids[row.code]
            section_id = section_ids[section_code]
            offering_group = OfferingGroup.regular
            natural = (term_id, course_id, section_id, offering_group)

            if natural in existing_offerings:
                stats.skipped_existing += 1
                report.add_issue(
                    ImportIssue(
                        severity=IssueSeverity.info,
                        sheet="Preferences",
                        row=row.row,
                        code="offering_exists",
                        message=(
                            f"Skipped existing offering {row.code}/{section_code} "
                            "(not overwritten)"
                        ),
                    )
                )
                continue

            offering = CourseOffering(
                term_id=term_id,
                course_id=course_id,
                section_id=section_id,
                batch_id=batch_id,
                curriculum_slot_id=slot_id,
                expected_students=students,
                offering_group=offering_group,
                notes=row.note,
            )
            self.db.add(offering)
            self.db.flush()
            existing_offerings[natural] = offering.id
            stats.inserted += 1

            assignee_id = placeholder_id
            pref_name = row.pref1 or row.pref_v1
            if pref_name:
                key = normalize_name(pref_name).lower()
                if key in name_to_assignee:
                    assignee_id = name_to_assignee[key]
                elif key in DEPARTMENT_BUCKETS:
                    mapped = DEPARTMENT_BUCKETS[key]
                    if mapped is None:
                        assignee_id = placeholder_id
                    else:
                        # already mapped in name_to_assignee usually
                        assignee_id = name_to_assignee.get(key, placeholder_id)
                else:
                    report.add_issue(
                        ImportIssue(
                            severity=IssueSeverity.warning,
                            sheet="Preferences",
                            row=row.row,
                            column="J",
                            code="unresolved_assignee",
                            message=f"Could not resolve faculty '{pref_name}'; using placeholder",
                            raw_value=pref_name,
                        )
                    )

            existing_primary = self.db.scalars(
                select(TeachingAssignment).where(
                    TeachingAssignment.offering_id == offering.id,
                    TeachingAssignment.preference_rank == 1,
                )
            ).first()
            if existing_primary:
                stats.skipped_existing += 1
            else:
                self.db.add(
                    TeachingAssignment(
                        offering_id=offering.id,
                        assignee_id=assignee_id,
                        preference_rank=1,
                    )
                )
                stats.inserted += 1

        report.stats.append(stats)

    # --------------------------------------------------------- prerequisites
    def _import_prerequisites(
        self,
        report: ImportReport,
        workbook: WorkbookData,
        ctx: dict[str, object],
    ) -> None:
        stats = StepStats(step="prerequisites")
        course_by_name: dict[str, list[int]] = ctx["course_by_name"]  # type: ignore[assignment]
        program_ids: dict[str, int] = ctx["program_ids"]  # type: ignore[assignment]

        def resolve_name(name: str | None) -> int | None:
            if not name:
                return None
            key = normalize_name(name).lower()
            ids = course_by_name.get(key)
            if not ids:
                # fuzzy: contains
                for n, values in course_by_name.items():
                    if key in n or n in key:
                        return values[0]
                return None
            return ids[0]

        for row in workbook.prerequisites:
            course_id = resolve_name(row.course_name)
            prereq_id = resolve_name(row.prerequisite_name)
            if course_id is None or prereq_id is None:
                report.add_issue(
                    ImportIssue(
                        severity=IssueSeverity.error,
                        sheet="Pre-Requisites",
                        row=row.row,
                        code="unresolved_prerequisite_course",
                        message="Could not resolve course name(s) to catalog codes",
                        raw_value={
                            "course": row.course_name,
                            "prerequisite": row.prerequisite_name,
                        },
                    )
                )
                stats.skipped_invalid += 1
                continue
            if course_id == prereq_id:
                report.add_issue(
                    ImportIssue(
                        severity=IssueSeverity.error,
                        sheet="Pre-Requisites",
                        row=row.row,
                        code="self_prerequisite",
                        message="Course cannot be its own prerequisite",
                    )
                )
                stats.skipped_invalid += 1
                continue

            existing = self.db.scalars(
                select(CoursePrerequisite).where(
                    CoursePrerequisite.course_id == course_id,
                    CoursePrerequisite.prerequisite_course_id == prereq_id,
                )
            ).first()
            if existing:
                stats.skipped_existing += 1
                edge = existing
            else:
                edge = CoursePrerequisite(
                    course_id=course_id,
                    prerequisite_course_id=prereq_id,
                )
                self.db.add(edge)
                self.db.flush()
                stats.inserted += 1

            programs = []
            if row.programs:
                programs = [p.strip().upper() for p in row.programs.split(",") if p.strip()]
            for prog in programs:
                # normalize CS/SE/AI
                code = prog if prog in program_ids else prog.replace(" ", "_")
                if code not in program_ids:
                    report.add_issue(
                        ImportIssue(
                            severity=IssueSeverity.warning,
                            sheet="Pre-Requisites",
                            row=row.row,
                            code="unknown_program_scope",
                            message=f"Unknown program '{prog}' on prerequisite edge",
                        )
                    )
                    continue
                exists_link = self.db.scalars(
                    select(CoursePrerequisiteProgram).where(
                        CoursePrerequisiteProgram.prerequisite_id == edge.id,
                        CoursePrerequisiteProgram.program_id == program_ids[code],
                    )
                ).first()
                if exists_link:
                    stats.skipped_existing += 1
                else:
                    self.db.add(
                        CoursePrerequisiteProgram(
                            prerequisite_id=edge.id,
                            program_id=program_ids[code],
                        )
                    )
                    stats.inserted += 1

        report.stats.append(stats)

    # -------------------------------------------------------- core strengths
    def _import_core_strengths(
        self,
        report: ImportReport,
        workbook: WorkbookData,
        ctx: dict[str, object],
    ) -> None:
        stats = StepStats(step="core_strengths")
        course_by_name: dict[str, list[int]] = ctx["course_by_name"]  # type: ignore[assignment]
        term_id: int = ctx["term_id"]  # type: ignore[assignment]

        for row in workbook.core_strengths:
            if not row.course_name:
                continue
            key = normalize_name(row.course_name).lower()
            ids = course_by_name.get(key)
            if not ids:
                report.add_issue(
                    ImportIssue(
                        severity=IssueSeverity.warning,
                        sheet="Core Courses Strength",
                        row=row.row,
                        code="core_course_unresolved",
                        message=f"Could not resolve '{row.course_name}' to a course",
                        raw_value=row.course_name,
                    )
                )
                stats.skipped_invalid += 1
                continue
            course_id = ids[0]
            expected = parse_int(row.expected_sections)
            if expected is None:
                report.add_issue(
                    ImportIssue(
                        severity=IssueSeverity.error,
                        sheet="Core Courses Strength",
                        row=row.row,
                        code="invalid_expected_sections",
                        message="Expected sections must be an integer >= 0",
                        raw_value=row.expected_sections,
                    )
                )
                stats.skipped_invalid += 1
                continue

            existing = self.db.scalars(
                select(PlannedCoreStrength).where(
                    PlannedCoreStrength.term_id == term_id,
                    PlannedCoreStrength.course_id == course_id,
                )
            ).first()
            if existing:
                stats.skipped_existing += 1
                report.add_issue(
                    ImportIssue(
                        severity=IssueSeverity.info,
                        sheet="Core Courses Strength",
                        row=row.row,
                        code="core_strength_exists",
                        message="Skipped existing planned core strength (not overwritten)",
                    )
                )
                continue

            planned = PlannedCoreStrength(
                term_id=term_id,
                course_id=course_id,
                expected_sections=expected,
            )
            self.db.add(planned)
            self.db.flush()
            stats.inserted += 1
            # Batch breakdown text is free-form; store as warning if present but unparsed
            if row.batches_text:
                report.add_issue(
                    ImportIssue(
                        severity=IssueSeverity.info,
                        sheet="Core Courses Strength",
                        row=row.row,
                        code="batches_text_not_parsed",
                        message="Batch breakdown kept as note only (not auto-parsed)",
                        raw_value=row.batches_text,
                    )
                )

        report.stats.append(stats)

    # ----------------------------------------------------------- advisor roles
    def _import_advisor_roles(
        self,
        report: ImportReport,
        workbook: WorkbookData,
        ctx: dict[str, object],
    ) -> None:
        stats = StepStats(step="advisor_roles")
        dept_ids: dict[str, int] = ctx["dept_ids"]  # type: ignore[assignment]
        term_id: int = ctx["term_id"]  # type: ignore[assignment]

        role_types = {
            rt.code: rt.id for rt in self.db.scalars(select(RoleType)).all()
        }

        # Prefetch faculty once; prefer CS department matches (Excel behavior).
        faculty_by_name: dict[str, list[Faculty]] = {}
        for faculty_row in self.db.scalars(select(Faculty)).all():
            key = normalize_name(faculty_row.full_name).lower()
            faculty_by_name.setdefault(key, []).append(faculty_row)

        def resolve_faculty(name: str) -> Faculty | None:
            candidates = faculty_by_name.get(name.lower(), [])
            if not candidates:
                return None
            for candidate in candidates:
                if candidate.department_id == dept_ids["CS"]:
                    return candidate
            return candidates[0]

        for row in workbook.advisors:
            if not row.name or not row.role_text:
                continue
            name = normalize_name(row.name)
            faculty = resolve_faculty(name)
            if faculty is None:
                report.add_issue(
                    ImportIssue(
                        severity=IssueSeverity.warning,
                        sheet="Advisor-Cycle",
                        row=row.row,
                        code="advisor_faculty_missing",
                        message=f"No faculty row for advisor '{name}'",
                    )
                )
                stats.skipped_invalid += 1
                continue

            role_code = "other_role"
            low = row.role_text.lower()
            if "head of department" in low or low == "hod":
                role_code = "hod"
            elif "director" in low:
                role_code = "director"
            elif "gpc" in low:
                role_code = "gpc_coordinator"
            elif "batch" in low:
                role_code = "batch_advisor"
            elif "fyp" in low:
                role_code = "fyp_coordinator"

            role_type_id = role_types[role_code]
            existing = self.db.scalars(
                select(FacultyRole).where(
                    FacultyRole.faculty_id == faculty.id,
                    FacultyRole.role_type_id == role_type_id,
                    FacultyRole.term_id == term_id,
                )
            ).first()
            if existing:
                stats.skipped_existing += 1
                continue

            self.db.add(
                FacultyRole(
                    faculty_id=faculty.id,
                    role_type_id=role_type_id,
                    term_id=term_id,
                    notes=row.role_text,
                )
            )
            stats.inserted += 1

        report.stats.append(stats)


