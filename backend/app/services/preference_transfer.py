"""Portable Preferences board export/import (stable keys, cross-server safe)."""

from __future__ import annotations

import re
from datetime import datetime, timezone
from typing import Any

from sqlalchemy import func, select
from sqlalchemy.orm import Session, joinedload

from app.core.exceptions import NotFoundError, ValidationAppError
from app.models.catalog import Course, CourseTypeTag, Section
from app.models.enums import AssigneeKind, CourseTypeCategory, OfferingGroup
from app.models.offerings import CourseOffering, TeachingAssignment
from app.models.people import Assignee, Batch
from app.models.reference import Department, Program, Term
from app.services.excel_import.normalize import (
    DEPARTMENT_BUCKETS,
    categorize_course_type,
    parse_section_code,
    re_code,
)

EXPORT_FORMAT = "fwms.preferences_export"
EXPORT_VERSION = 2

# Keep in sync with PreferenceService bootstrap note options.
BOOTSTRAP_NOTE_OPTIONS: tuple[str, ...] = (
    "BS CS Core",
    "BS CS Elec.",
    "BS SE Core",
    "BS AI Core",
    "AI CORE",
    "BS EE Core",
    "BS SS Core",
    "BS SS/MG Elec. I",
    "BS MT Core",
    "BSSE",
    "PhD Elec",
    "MS NC",
    "MS Core",
    "MS Spec. Core",
    "MS CS Core",
    "DS Elective",
    "MS DS Core",
)

_PREF_V1_RE = re.compile(r"Pref V1:\s*(.+)$")


def _assignee_label(assignee: Assignee | None) -> str | None:
    if assignee is None:
        return None
    if assignee.faculty is not None:
        return assignee.faculty.display_name
    if assignee.department is not None:
        code = assignee.department.code
        if code == "SH":
            return "S & H Department"
        if code == "EE_CE":
            return "EE & CE Department"
        return assignee.department.name
    return assignee.label


def _assignment_at(offering: CourseOffering, rank: int) -> TeachingAssignment | None:
    for assignment in offering.teaching_assignments:
        if assignment.preference_rank == rank:
            return assignment
    return None


def _note_and_pref_v1(notes: str | None) -> tuple[str | None, str | None]:
    if not notes:
        return None, None
    match = _PREF_V1_RE.search(notes)
    if match:
        pref_v1 = match.group(1).strip()
        note = notes[: match.start()].rstrip(" |").strip()
        return (note or None), (pref_v1 or None)
    return notes, None


def _season_value(term: Term) -> str:
    season = term.season
    return season.value if hasattr(season, "value") else str(season)


def _assignee_ref(assignee: Assignee | None) -> dict[str, str] | None:
    """Stable assignee key for cross-DB transfer."""
    if assignee is None:
        return None
    if assignee.kind == AssigneeKind.faculty and assignee.faculty is not None:
        return {
            "kind": "faculty",
            "key": assignee.faculty.display_name.strip(),
            "full_name": assignee.faculty.full_name.strip(),
        }
    if assignee.kind == AssigneeKind.department and assignee.department is not None:
        return {"kind": "department", "key": assignee.department.code.strip().upper()}
    if assignee.kind == AssigneeKind.placeholder and assignee.label:
        return {"kind": "placeholder", "key": assignee.label.strip()}
    label = _assignee_label(assignee)
    if not label:
        return None
    return {"kind": "label", "key": label.strip()}


def _assignee_label_from_ref(ref: Any) -> str | None:
    if ref is None:
        return None
    if isinstance(ref, str):
        text = ref.strip()
        return text or None
    if isinstance(ref, dict):
        key = str(ref.get("key") or "").strip()
        if key:
            return key
        full = str(ref.get("full_name") or "").strip()
        return full or None
    return None


def build_portable_board(
    db: Session,
    *,
    term_id: int,
    draft_id: int | None = None,
    draft_name: str | None = None,
) -> dict[str, Any]:
    term = db.get(Term, term_id)
    if term is None:
        raise NotFoundError("Term not found", details={"term_id": term_id})

    offerings = list(
        db.scalars(
            select(CourseOffering)
            .where(CourseOffering.term_id == term_id)
            .options(
                joinedload(CourseOffering.course),
                joinedload(CourseOffering.section),
                joinedload(CourseOffering.batch).joinedload(Batch.program),
                joinedload(CourseOffering.teaching_assignments)
                .joinedload(TeachingAssignment.assignee)
                .joinedload(Assignee.faculty),
                joinedload(CourseOffering.teaching_assignments)
                .joinedload(TeachingAssignment.assignee)
                .joinedload(Assignee.department),
            )
        )
        .unique()
        .all()
    )

    def group_rank(offering: CourseOffering) -> int:
        value = offering.offering_group or OfferingGroup.regular
        if value == OfferingGroup.repeat:
            return 1
        if value in (OfferingGroup.ms_cs, OfferingGroup.graduate):
            return 2
        if value == OfferingGroup.ms_ds:
            return 3
        return 0

    def batch_sort_key(offering: CourseOffering) -> tuple:
        batch = offering.batch
        program = batch.program if batch else None
        return (
            group_rank(offering),
            int(batch.entry_year) if batch and batch.entry_year is not None else 9999,
            (program.code or "").upper() if program else "ZZZ",
            (batch.label or "").casefold() if batch else "",
            int(getattr(offering, "sort_order", 0) or 0),
            int(offering.id),
        )

    offerings.sort(key=batch_sort_key)

    rows: list[dict[str, Any]] = []
    for offering in offerings:
        course = offering.course
        section = offering.section
        batch = offering.batch
        program = batch.program if batch else None
        note, _ = _note_and_pref_v1(offering.notes)
        pref1 = _assignment_at(offering, 1)
        pref2 = _assignment_at(offering, 2)
        pref1_label = _assignee_label(pref1.assignee if pref1 else None)
        pref2_label = _assignee_label(pref2.assignee if pref2 else None)
        group_value = (
            offering.offering_group.value
            if hasattr(offering.offering_group, "value")
            else str(offering.offering_group or "regular")
        )
        # Flat, human-scannable fields. Import still accepts string prefs
        # (and legacy nested pref objects / pref*_label aliases).
        rows.append(
            {
                "batch_label": batch.label if batch else None,
                "entry_year": batch.entry_year if batch else None,
                "program_code": program.code if program else None,
                "course_code": course.code if course else None,
                "course_name": course.name if course else None,
                "section_code": section.code if section else None,
                "note": note,
                "expected_students": offering.expected_students,
                "offering_group": group_value,
                "sort_order": int(getattr(offering, "sort_order", 0) or 0),
                "pref1": pref1_label,
                "pref2": pref2_label,
            }
        )

    return {
        "format": EXPORT_FORMAT,
        "version": EXPORT_VERSION,
        "exported_at": datetime.now(timezone.utc).isoformat(),
        "source": {
            "term_id": term.id,
            "draft_id": draft_id,
            "draft_name": draft_name,
        },
        "term": {
            "name": term.name,
            "season": _season_value(term),
            "year": term.year,
        },
        "mode": "replace_term_board",
        "offering_count": len(rows),
        "offerings": rows,
    }


def portable_from_legacy_draft_rows(
    db: Session,
    *,
    term_id: int,
    draft_rows: list[Any],
    draft_id: int | None = None,
    draft_name: str | None = None,
) -> dict[str, Any]:
    """Convert a v1 local draft (numeric ids) into a portable export payload."""
    term = db.get(Term, term_id)
    if term is None:
        raise NotFoundError("Term not found", details={"term_id": term_id})

    offerings = {
        o.id: o
        for o in db.scalars(
            select(CourseOffering)
            .where(CourseOffering.term_id == term_id)
            .options(
                joinedload(CourseOffering.course),
                joinedload(CourseOffering.section),
                joinedload(CourseOffering.batch).joinedload(Batch.program),
                joinedload(CourseOffering.teaching_assignments)
                .joinedload(TeachingAssignment.assignee)
                .joinedload(Assignee.faculty),
                joinedload(CourseOffering.teaching_assignments)
                .joinedload(TeachingAssignment.assignee)
                .joinedload(Assignee.department),
            )
        )
        .unique()
        .all()
    }
    sections = {s.id: s for s in db.scalars(select(Section)).all()}

    portable_rows: list[dict[str, Any]] = []
    for entry in draft_rows:
        if not isinstance(entry, dict):
            continue
        offering_id = entry.get("offering_id")
        if not isinstance(offering_id, int):
            continue
        offering = offerings.get(offering_id)
        if offering is None or offering.course is None:
            continue
        batch = offering.batch
        program = batch.program if batch else None
        section_id = entry.get("section_id")
        section = (
            sections.get(section_id)
            if isinstance(section_id, int)
            else offering.section
        )
        note = entry.get("note")
        if isinstance(note, str):
            note = note.strip() or None
        else:
            note, _ = _note_and_pref_v1(offering.notes)

        def resolve_rank(rank: int, key: str) -> str | None:
            raw = entry.get(key)
            if isinstance(raw, int):
                assignee = db.get(Assignee, raw)
                return _assignee_label(assignee)
            assignment = _assignment_at(offering, rank)
            assignee = assignment.assignee if assignment else None
            return _assignee_label(assignee)

        pref1_label = resolve_rank(1, "pref1_assignee_id")
        pref2_label = resolve_rank(2, "pref2_assignee_id")
        sort_order = entry.get("sort_order")
        students = entry.get("expected_students")
        group_value = (
            offering.offering_group.value
            if hasattr(offering.offering_group, "value")
            else str(offering.offering_group or "regular")
        )
        portable_rows.append(
            {
                "batch_label": batch.label if batch else None,
                "entry_year": batch.entry_year if batch else None,
                "program_code": program.code if program else None,
                "course_code": offering.course.code,
                "course_name": offering.course.name,
                "section_code": section.code if section else None,
                "note": note,
                "expected_students": int(students) if isinstance(students, int) else None,
                "offering_group": group_value,
                "sort_order": int(sort_order) if isinstance(sort_order, int) else 0,
                "pref1": pref1_label,
                "pref2": pref2_label,
            }
        )

    return {
        "format": EXPORT_FORMAT,
        "version": EXPORT_VERSION,
        "exported_at": datetime.now(timezone.utc).isoformat(),
        "source": {
            "term_id": term.id,
            "draft_id": draft_id,
            "draft_name": draft_name,
        },
        "term": {
            "name": term.name,
            "season": _season_value(term),
            "year": term.year,
        },
        "mode": "replace_term_board",
        "offering_count": len(portable_rows),
        "offerings": portable_rows,
    }


def parse_export_payload(raw: Any) -> dict[str, Any]:
    if not isinstance(raw, dict):
        raise ValidationAppError("Import file must be a JSON object")
    fmt = str(raw.get("format") or "").strip()
    # Accept seed-shaped files (no format) and v2 exports.
    if fmt and fmt != EXPORT_FORMAT:
        raise ValidationAppError(
            f"Unsupported preferences export format '{fmt}'",
            details={"expected": EXPORT_FORMAT},
        )
    offerings = raw.get("offerings")
    if not isinstance(offerings, list):
        raise ValidationAppError("Import file is missing an offerings array")
    return raw


def _ensure_programs(db: Session) -> dict[str, int]:
    existing = {p.code: p for p in db.scalars(select(Program)).all()}
    defaults = (
        ("CS", "Computer Science"),
        ("SE", "Software Engineering"),
        ("AI", "Artificial Intelligence"),
        ("MS", "Graduate MS"),
    )
    cs_dept = db.scalars(select(Department).where(Department.code == "CS")).first()
    for code, name in defaults:
        prog = existing.get(code)
        if prog is None:
            prog = Program(
                code=code,
                name=name,
                department_id=cs_dept.id if cs_dept else None,
            )
            db.add(prog)
            db.flush()
            existing[code] = prog
    return {code: existing[code].id for code, _ in defaults if code in existing}


def _ensure_batch(
    db: Session,
    *,
    entry_year: int,
    program_id: int,
    label: str,
    cache: dict[tuple[int, int], Batch],
) -> Batch:
    key = (entry_year, program_id)
    if key in cache:
        batch = cache[key]
        if label and batch.label != label:
            batch.label = label
        return batch
    batch = db.scalars(
        select(Batch).where(
            Batch.entry_year == entry_year,
            Batch.program_id == program_id,
        )
    ).first()
    if batch is None:
        batch = Batch(entry_year=entry_year, program_id=program_id, label=label)
        db.add(batch)
        db.flush()
    elif label and batch.label != label:
        batch.label = label
    cache[key] = batch
    return batch


def _ensure_section(
    db: Session,
    *,
    section_code: str,
    program_ids: dict[str, int],
    cache: dict[str, Section],
) -> Section | None:
    """Resolve section by code (BCS-6A parser, or exact/free-form e.g. MS (CS & DS))."""
    raw = section_code.strip()
    if not raw:
        return None
    cache_key = raw.upper()
    if cache_key in cache:
        return cache[cache_key]

    existing = db.scalars(
        select(Section).where(func.upper(Section.code) == cache_key)
    ).first()
    if existing is not None:
        cache[cache_key] = existing
        return existing

    parsed = parse_section_code(raw)
    if parsed is not None:
        code = str(parsed["code"])
        program_code = str(parsed["program_code"])
        program_id = program_ids.get(program_code)
        if program_id is None:
            return None
        section = Section(
            code=code,
            program_id=program_id,
            study_year=int(parsed["study_year"]),
            section_letter=str(parsed["section_letter"]),
        )
    else:
        program_id = program_ids.get("MS") or program_ids.get("CS")
        if program_id is None:
            return None
        section = Section(
            code=raw,
            program_id=program_id,
            study_year=1,
            section_letter="A",
        )
    db.add(section)
    db.flush()
    cache[cache_key] = section
    return section


def _build_assignee_index(db: Session) -> dict[str, int]:
    by_label: dict[str, int] = {}
    depts = {d.code: d for d in db.scalars(select(Department)).all()}
    for key, mapped in DEPARTMENT_BUCKETS.items():
        if mapped is None:
            continue
        dept_code, _ = mapped
        dept = depts.get(dept_code)
        if dept is None:
            continue
        assignee = db.scalars(
            select(Assignee).where(
                Assignee.kind == AssigneeKind.department,
                Assignee.department_id == dept.id,
            )
        ).first()
        if assignee is None:
            assignee = Assignee(kind=AssigneeKind.department, department_id=dept.id)
            db.add(assignee)
            db.flush()
        by_label[key] = assignee.id
        by_label[dept.code.lower()] = assignee.id
        by_label[dept.name.lower()] = assignee.id
        if dept_code == "SH":
            by_label["s & h department"] = assignee.id
        if dept_code == "EE_CE":
            by_label["ee & ce department"] = assignee.id

    for assignee in db.scalars(
        select(Assignee).options(
            joinedload(Assignee.faculty),
            joinedload(Assignee.department),
        )
    ).unique().all():
        if assignee.kind == AssigneeKind.placeholder and assignee.label:
            by_label[assignee.label.lower()] = assignee.id
        elif assignee.kind == AssigneeKind.faculty and assignee.faculty is not None:
            by_label[assignee.faculty.display_name.lower()] = assignee.id
            by_label[assignee.faculty.full_name.lower()] = assignee.id
        elif assignee.kind == AssigneeKind.department and assignee.department is not None:
            by_label[assignee.department.code.lower()] = assignee.id
            by_label[assignee.department.name.lower()] = assignee.id
            label = _assignee_label(assignee)
            if label:
                by_label[label.lower()] = assignee.id

    # Ensure No Teacher Assigned exists
    if "no teacher assigned" not in by_label:
        placeholder = Assignee(
            kind=AssigneeKind.placeholder,
            label="No Teacher Assigned",
        )
        db.add(placeholder)
        db.flush()
        by_label["no teacher assigned"] = placeholder.id

    return by_label


def _resolve_assignee_id(
    ref: Any,
    by_label: dict[str, int],
) -> tuple[int | None, str | None]:
    """Returns (assignee_id, warning_message)."""
    label = _assignee_label_from_ref(ref)
    if not label:
        return None, None
    key = label.lower()
    if key in by_label:
        return by_label[key], None
    # Department code shortcut
    if isinstance(ref, dict) and str(ref.get("kind") or "") == "department":
        code = str(ref.get("key") or "").strip().lower()
        if code in by_label:
            return by_label[code], None
    return None, f"Assignee '{label}' not found on target server"


def _ensure_note_tag(db: Session, note: str, cache: dict[str, int]) -> None:
    label = note.strip()
    if not label or label in cache:
        return
    existing = db.scalars(select(CourseTypeTag).where(CourseTypeTag.label == label)).first()
    if existing is not None:
        cache[label] = existing.id
        return
    category_raw = categorize_course_type(label)
    try:
        category = CourseTypeCategory(category_raw)
    except ValueError:
        category = CourseTypeCategory.other
    tag = CourseTypeTag(code=re_code(label), label=label, category=category)
    db.add(tag)
    db.flush()
    cache[label] = tag.id


def _upsert_rank(
    db: Session,
    *,
    offering_id: int,
    rank: int,
    assignee_id: int | None,
) -> None:
    existing = db.scalars(
        select(TeachingAssignment).where(
            TeachingAssignment.offering_id == offering_id,
            TeachingAssignment.preference_rank == rank,
        )
    ).first()
    if assignee_id is None:
        if existing is not None:
            db.delete(existing)
            db.flush()
        return
    if existing is None:
        db.add(
            TeachingAssignment(
                offering_id=offering_id,
                assignee_id=assignee_id,
                preference_rank=rank,
            )
        )
    else:
        existing.assignee_id = assignee_id
    db.flush()


def apply_portable_board(
    db: Session,
    *,
    term_id: int,
    payload: dict[str, Any],
) -> dict[str, Any]:
    """
    Replace all offerings for ``term_id`` with the portable payload.

    Matching uses course_code + section_code (+ batch year/program). Faculty are
    resolved by display/full name; departments by code; placeholders by label.
    """
    term = db.get(Term, term_id)
    if term is None:
        raise NotFoundError("Term not found", details={"term_id": term_id})

    offerings_data = payload.get("offerings")
    if not isinstance(offerings_data, list):
        raise ValidationAppError("Import file is missing an offerings array")

    program_ids = _ensure_programs(db)
    by_label = _build_assignee_index(db)
    courses = {
        c.code.upper(): c
        for c in db.scalars(select(Course)).all()
        if c.code
    }
    batch_cache: dict[tuple[int, int], Batch] = {}
    section_cache: dict[str, Section] = {}
    note_tag_cache = {
        t.label: t.id for t in db.scalars(select(CourseTypeTag)).all() if t.label
    }
    for bootstrap in BOOTSTRAP_NOTE_OPTIONS:
        _ensure_note_tag(db, bootstrap, note_tag_cache)

    # Wipe existing term board (teaching_assignments cascade).
    existing = list(
        db.scalars(select(CourseOffering).where(CourseOffering.term_id == term_id)).all()
    )
    removed = len(existing)
    for offering in existing:
        db.delete(offering)
    db.flush()

    created = 0
    skipped: list[dict[str, Any]] = []
    warnings: list[dict[str, Any]] = []
    seen_keys: set[tuple[str, str, str]] = set()

    for index, row in enumerate(offerings_data, start=1):
        if not isinstance(row, dict):
            skipped.append({"row": index, "reason": "Not an object"})
            continue
        course_code = str(row.get("course_code") or "").strip().upper()
        section_code = str(row.get("section_code") or "").strip().upper()
        program_code = str(row.get("program_code") or "").strip().upper()
        entry_year_raw = row.get("entry_year")
        entry_year = int(entry_year_raw) if isinstance(entry_year_raw, int) else 0
        label = str(
            row.get("batch_label")
            or row.get("label")
            or (f"Batch {entry_year} ({program_code})" if entry_year and program_code else "")
        ).strip()
        group_raw = str(row.get("offering_group") or "regular").strip().lower() or "regular"

        if not course_code or not section_code:
            skipped.append(
                {
                    "row": index,
                    "course_code": course_code or None,
                    "section_code": section_code or None,
                    "reason": "Missing course_code or section_code",
                }
            )
            continue

        key = (course_code, section_code, group_raw)
        if key in seen_keys:
            skipped.append(
                {
                    "row": index,
                    "course_code": course_code,
                    "section_code": section_code,
                    "reason": "Duplicate course+section+group in import file",
                }
            )
            continue

        course = courses.get(course_code)
        if course is None:
            skipped.append(
                {
                    "row": index,
                    "course_code": course_code,
                    "section_code": section_code,
                    "reason": f"Course '{course_code}' not found on target server",
                }
            )
            continue

        program_id = program_ids.get(program_code) if program_code else None
        if program_id is None and entry_year:
            skipped.append(
                {
                    "row": index,
                    "course_code": course_code,
                    "section_code": section_code,
                    "reason": f"Program '{program_code or '?'}' not found",
                }
            )
            continue

        batch = None
        if program_id is not None and entry_year:
            batch = _ensure_batch(
                db,
                entry_year=entry_year,
                program_id=program_id,
                label=label or f"Batch {entry_year} ({program_code})",
                cache=batch_cache,
            )

        section = _ensure_section(
            db,
            section_code=section_code,
            program_ids=program_ids,
            cache=section_cache,
        )
        if section is None:
            skipped.append(
                {
                    "row": index,
                    "course_code": course_code,
                    "section_code": section_code,
                    "reason": f"Could not resolve section '{section_code}'",
                }
            )
            continue

        note_raw = row.get("note")
        note = str(note_raw).strip() if isinstance(note_raw, str) and note_raw.strip() else None
        if note:
            _ensure_note_tag(db, note, note_tag_cache)

        students = row.get("expected_students")
        sort_order = row.get("sort_order")
        # Legacy combined MS board → split by note heuristic.
        if group_raw in {"graduate", "ms", "grad"}:
            if note and "ds" in note.casefold():
                group_raw = "ms_ds"
            else:
                group_raw = "ms_cs"
        elif group_raw in {"mscs", "ms-cs", "ms_cs"}:
            group_raw = "ms_cs"
        elif group_raw in {"msds", "ms-ds", "ms_ds"}:
            group_raw = "ms_ds"
        try:
            offering_group = OfferingGroup(group_raw)
        except ValueError:
            offering_group = OfferingGroup.regular
            group_raw = "regular"
        offering = CourseOffering(
            term_id=term.id,
            course_id=course.id,
            section_id=section.id,
            batch_id=batch.id if batch else None,
            expected_students=int(students) if isinstance(students, int) else None,
            offering_group=offering_group,
            notes=note,
            sort_order=int(sort_order) if isinstance(sort_order, int) else created + 1,
        )
        db.add(offering)
        db.flush()

        for rank, ref_key, label_key in (
            (1, "pref1", "pref1_label"),
            (2, "pref2", "pref2_label"),
        ):
            ref = row.get(ref_key)
            if ref is None and label_key in row:
                ref = row.get(label_key)
            assignee_id, warning = _resolve_assignee_id(ref, by_label)
            if warning:
                warnings.append(
                    {
                        "row": index,
                        "course_code": course_code,
                        "section_code": section_code,
                        "rank": rank,
                        "message": warning,
                    }
                )
            _upsert_rank(
                db,
                offering_id=offering.id,
                rank=rank,
                assignee_id=assignee_id,
            )

        seen_keys.add(key)
        created += 1

    source_term = payload.get("term") if isinstance(payload.get("term"), dict) else {}
    return {
        "term_id": term.id,
        "term_name": term.name,
        "mode": "replace_term_board",
        "source_term_name": str(source_term.get("name") or "") or None,
        "removed": removed,
        "created": created,
        "skipped": skipped,
        "warnings": warnings,
    }


def copy_board(
    db: Session,
    *,
    source_term_id: int,
    target_term_id: int,
) -> dict[str, Any]:
    """
    Replace ``target_term_id`` Preferences board with a same-DB clone of
    ``source_term_id``.

    Copies offerings (all ``offering_group`` values) and Pref 1–2 ranks using
    stable internal IDs (``course_id``, ``section_id``, ``batch_id``,
    ``curriculum_slot_id``, ``assignee_id``). Does not modify the source term.
    """
    if source_term_id == target_term_id:
        raise ValidationAppError(
            "Source and target terms must be different",
            details={
                "source_term_id": source_term_id,
                "target_term_id": target_term_id,
            },
        )

    source = db.get(Term, source_term_id)
    if source is None:
        raise NotFoundError(
            "Source term not found",
            details={"term_id": source_term_id},
        )
    target = db.get(Term, target_term_id)
    if target is None:
        raise NotFoundError(
            "Target term not found",
            details={"term_id": target_term_id},
        )

    source_offerings = list(
        db.scalars(
            select(CourseOffering)
            .where(CourseOffering.term_id == source_term_id)
            .options(joinedload(CourseOffering.teaching_assignments))
            .order_by(CourseOffering.sort_order, CourseOffering.id)
        )
        .unique()
        .all()
    )

    existing = list(
        db.scalars(
            select(CourseOffering).where(CourseOffering.term_id == target_term_id)
        ).all()
    )
    removed = len(existing)
    for offering in existing:
        db.delete(offering)
    db.flush()

    created = 0
    for src in source_offerings:
        clone = CourseOffering(
            term_id=target.id,
            course_id=src.course_id,
            section_id=src.section_id,
            batch_id=src.batch_id,
            curriculum_slot_id=src.curriculum_slot_id,
            expected_students=src.expected_students,
            offering_group=src.offering_group,
            notes=src.notes,
            sort_order=src.sort_order,
        )
        db.add(clone)
        db.flush()
        for assignment in sorted(
            src.teaching_assignments,
            key=lambda row: row.preference_rank,
        ):
            db.add(
                TeachingAssignment(
                    offering_id=clone.id,
                    assignee_id=assignment.assignee_id,
                    preference_rank=assignment.preference_rank,
                )
            )
        created += 1

    return {
        "term_id": target.id,
        "term_name": target.name,
        "mode": "replace_term_board",
        "source_term_name": source.name,
        "removed": removed,
        "created": created,
        "skipped": [],
        "warnings": [],
    }
