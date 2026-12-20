"""Preferences use-cases (course offerings + teacher preference ranks)."""

from __future__ import annotations

import re

from sqlalchemy import select

from app.core.exceptions import ConflictError, NotFoundError, ValidationAppError
from app.models.catalog import CourseTypeTag
from app.models.enums import OfferingGroup
from app.models.offerings import CourseOffering
from app.models.people import Assignee
from app.models.preference_drafts import PreferenceDraft
from app.repositories.offering import OfferingRepository
from app.schemas.preferences import (
    PreferenceAssigneeOption,
    PreferenceBackupExportResult,
    PreferenceBoardGroup,
    PreferenceBoardLoadStatusItem,
    PreferenceBoardReorder,
    PreferenceBoardResponse,
    PreferenceBoardRow,
    PreferenceBoardRowPatchResponse,
    PreferenceBoardRowUpdate,
    PreferenceCreate,
    PreferenceDraftCreate,
    PreferenceDraftListResponse,
    PreferenceDraftRead,
    PreferenceImportIssue,
    PreferenceImportReport,
    PreferenceListResponse,
    PreferenceLoadStatus,
    PreferenceRead,
    PreferenceUnassignRequest,
    PreferenceUnassignResult,
    PreferenceUpdate,
)
from app.services.audit import record_audit
from app.services.preference_board_excel import (
    EXPORT_DEPARTMENT_CODES,
    EXPORT_OFFERING_GROUPS,
    EXPORT_OFFERING_KINDS,
    EXPORT_TYPE_CATEGORIES,
    _normalize_department_code,
    _normalize_offering_group,
    _normalize_offering_kind,
    _normalize_type_category,
    export_preference_board_excel,
)
from app.services.preference_load import (
    assignee_faculty_id,
    assignee_max_courses as _assignee_max_courses,
    assignee_rank_code as _assignee_rank_code,
    assignment_at as _assignment_at,
    compute_load_by_offering as _compute_load_by_offering,
)
from app.services.preference_transfer import (
    apply_portable_board,
    build_portable_board,
    copy_board,
    parse_export_payload,
    portable_from_legacy_draft_rows,
)
from app.utils.backup_storage import PREFERENCES_BACKUP_DIR, write_bytes_backup, write_json_backup
from app.utils.catalog_order import catalog_code_sort_key
from app.utils.http import download_filename_stamp, safe_download_filename

# Synthetic Preferences board section for offering_group=repeat.
# Included on the board only when it has ≥1 offering (Add via page actions).
REPEAT_BOARD_GROUP_LABEL = "Repeated courses & labs"
# Synthetic MS boards (after repeats). Shown only when each has ≥1 offering.
MS_CS_BOARD_GROUP_LABEL = "MS (CS) Courses"
MS_DS_BOARD_GROUP_LABEL = "MS (DS) Courses"
# Back-compat alias used by older UI copy / imports.
GRADUATE_BOARD_GROUP_LABEL = MS_CS_BOARD_GROUP_LABEL

_PREF_V1_RE = re.compile(r"Pref V1:\s*(.+)$")

# Bootstrap note labels when course_type_tags is empty (matches Fall 2026 board).
# Runtime prefers DB course_type_tags + distinct notes already on offerings.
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

# Back-compat alias for scripts / older imports.
DEFAULT_NOTE_OPTIONS = BOOTSTRAP_NOTE_OPTIONS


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


def _assignee_department_code(assignee: Assignee | None) -> str | None:
    """Department code for faculty members or department-bucket assignees."""
    if assignee is None:
        return None
    if assignee.faculty is not None and assignee.faculty.department is not None:
        return assignee.faculty.department.code
    if assignee.department is not None:
        return assignee.department.code
    return None


def _primary_assignment(offering: CourseOffering):
    return _assignment_at(offering, 1)


def _compose_notes(note: str | None, pref_v1_label: str | None) -> str | None:
    parts: list[str] = []
    if note:
        parts.append(note.strip())
    if pref_v1_label:
        parts.append(f"Pref V1: {pref_v1_label.strip()}")
    return " | ".join(parts) if parts else None


def _note_and_pref_v1(notes: str | None) -> tuple[str | None, str | None]:
    if not notes:
        return None, None
    match = _PREF_V1_RE.search(notes)
    if match:
        pref_v1 = match.group(1).strip()
        note = notes[: match.start()].rstrip(" |").strip()
        return (note or None), (pref_v1 or None)
    return notes, None


def _label_to_assignee_id(assignees: list[Assignee]) -> dict[str, int]:
    mapping: dict[str, int] = {}
    for assignee in assignees:
        label = _assignee_label(assignee)
        if label:
            mapping[label.casefold()] = assignee.id
    return mapping



def _to_read(offering: CourseOffering) -> PreferenceRead:
    primary = _primary_assignment(offering)
    assignee = primary.assignee if primary else None
    return PreferenceRead(
        id=offering.id,
        term_id=offering.term_id,
        course_id=offering.course_id,
        section_id=offering.section_id,
        batch_id=offering.batch_id,
        curriculum_slot_id=offering.curriculum_slot_id,
        expected_students=offering.expected_students,
        offering_group=offering.offering_group,
        notes=offering.notes,
        assignee_id=primary.assignee_id if primary else None,
        preference_rank=primary.preference_rank if primary else None,
        term_name=offering.term.name if offering.term else None,
        course_code=offering.course.code if offering.course else None,
        course_name=offering.course.name if offering.course else None,
        section_code=offering.section.code if offering.section else None,
        batch_label=offering.batch.label if offering.batch else None,
        curriculum_slot_label=(
            offering.curriculum_slot.label if offering.curriculum_slot else None
        ),
        assignee_label=_assignee_label(assignee),
        created_at=offering.created_at,
        updated_at=offering.updated_at,
    )


def _to_board_row(
    offering: CourseOffering,
    *,
    label_to_assignee_id: dict[str, int],
    load_status: PreferenceLoadStatus | None = None,
) -> PreferenceBoardRow:
    note, pref_v1 = _note_and_pref_v1(offering.notes)
    p1 = _assignment_at(offering, 1)
    p2 = _assignment_at(offering, 2)
    credit = None
    if offering.course is not None and offering.course.credit_hours is not None:
        credit = float(offering.course.credit_hours)
    pref_v1_id = None
    if pref_v1:
        pref_v1_id = label_to_assignee_id.get(pref_v1.casefold())
    group = offering.offering_group or OfferingGroup.regular
    return PreferenceBoardRow(
        id=offering.id,
        course_id=offering.course_id,
        section_id=offering.section_id,
        course_code=offering.course.code if offering.course else "",
        course_name=offering.course.name if offering.course else "",
        section_code=offering.section.code if offering.section else "",
        note=note,
        credit_hours=credit,
        expected_students=offering.expected_students,
        offering_group=group,
        batch_id=offering.batch_id,
        batch_label=offering.batch.label if offering.batch else None,
        batch_entry_year=offering.batch.entry_year if offering.batch else None,
        batch_program_code=(
            offering.batch.program.code
            if offering.batch is not None and offering.batch.program is not None
            else None
        ),
        pref_v1_assignee_id=pref_v1_id,
        pref_v1_label=pref_v1,
        pref1_assignee_id=p1.assignee_id if p1 else None,
        pref1_label=_assignee_label(p1.assignee) if p1 else None,
        pref2_assignee_id=p2.assignee_id if p2 else None,
        pref2_label=_assignee_label(p2.assignee) if p2 else None,
        load_status=load_status,
    )


class PreferenceService:
    def __init__(self, repo: OfferingRepository) -> None:
        self.repo = repo

    def _ensure_refs(
        self,
        *,
        term_id: int,
        course_id: int,
        section_id: int,
        batch_id: int | None,
        curriculum_slot_id: int | None,
        assignee_id: int | None,
    ) -> None:
        if self.repo.get_term(term_id) is None:
            raise ValidationAppError("Term not found", details={"term_id": term_id})
        if self.repo.get_course(course_id) is None:
            raise ValidationAppError("Course not found", details={"course_id": course_id})
        if self.repo.get_section(section_id) is None:
            raise ValidationAppError("Section not found", details={"section_id": section_id})
        if batch_id is not None and self.repo.get_batch(batch_id) is None:
            raise ValidationAppError("Batch not found", details={"batch_id": batch_id})
        if (
            curriculum_slot_id is not None
            and self.repo.get_curriculum_slot(curriculum_slot_id) is None
        ):
            raise ValidationAppError(
                "Curriculum slot not found",
                details={"curriculum_slot_id": curriculum_slot_id},
            )
        if assignee_id is not None and self.repo.get_assignee(assignee_id) is None:
            raise ValidationAppError(
                "Assignee not found",
                details={"assignee_id": assignee_id},
            )

    def _ensure_unique(
        self,
        *,
        term_id: int,
        course_id: int,
        section_id: int,
        offering_group: OfferingGroup,
        exclude_id: int | None = None,
    ) -> None:
        existing = self.repo.find_duplicate(
            term_id=term_id,
            course_id=course_id,
            section_id=section_id,
            offering_group=offering_group,
            exclude_id=exclude_id,
        )
        if existing is not None:
            raise ConflictError(
                "Preference already exists for this term/course/section/group",
                details={
                    "term_id": term_id,
                    "course_id": course_id,
                    "section_id": section_id,
                    "offering_group": offering_group.value
                    if hasattr(offering_group, "value")
                    else str(offering_group),
                    "existing_id": existing.id,
                },
            )

    def list_preferences(
        self,
        *,
        skip: int,
        limit: int,
        term_id: int | None = None,
        course_id: int | None = None,
        section_id: int | None = None,
        batch_id: int | None = None,
        assignee_id: int | None = None,
    ) -> PreferenceListResponse:
        items, total = self.repo.list(
            skip=skip,
            limit=limit,
            term_id=term_id,
            course_id=course_id,
            section_id=section_id,
            batch_id=batch_id,
            assignee_id=assignee_id,
        )
        return PreferenceListResponse(
            items=[_to_read(item) for item in items],
            total=total,
            skip=skip,
            limit=limit,
        )

    def get_preference(self, preference_id: int) -> PreferenceRead:
        offering = self.repo.get_by_id(preference_id)
        if offering is None:
            raise NotFoundError("Preference not found", details={"id": preference_id})
        return _to_read(offering)

    def get_board(self, term_id: int) -> PreferenceBoardResponse:
        term = self.repo.get_term(term_id)
        if term is None:
            raise NotFoundError("Term not found", details={"term_id": term_id})

        offerings = self.repo.list_for_term(term_id, board=True)

        options: list[PreferenceAssigneeOption] = []
        seen: set[int] = set()
        assignees = self.repo.list_assignees()
        for assignee in assignees:
            label = _assignee_label(assignee)
            if not label or assignee.id in seen:
                continue
            seen.add(assignee.id)
            kind = (
                assignee.kind.value if hasattr(assignee.kind, "value") else str(assignee.kind)
            )
            options.append(
                PreferenceAssigneeOption(
                    id=assignee.id,
                    label=label,
                    kind=kind,
                    rank_code=_assignee_rank_code(assignee),
                    department_code=_assignee_department_code(assignee),
                    faculty_id=assignee_faculty_id(assignee),
                )
            )
        options.sort(key=lambda o: (o.kind, o.label.lower()))
        label_to_assignee_id = _label_to_assignee_id(assignees)

        load_by_offering = _compute_load_by_offering(offerings)

        groups_map: dict[str, PreferenceBoardGroup] = {}
        group_order: list[str] = []
        repeat_offerings: list[CourseOffering] = []
        ms_cs_offerings: list[CourseOffering] = []
        ms_ds_offerings: list[CourseOffering] = []
        note_set: set[str] = set(BOOTSTRAP_NOTE_OPTIONS)
        for label in self.repo.db.scalars(select(CourseTypeTag.label)).all():
            text = str(label).strip() if label else ""
            if text:
                note_set.add(text)

        for offering in offerings:
            group_value = offering.offering_group or OfferingGroup.regular
            if group_value == OfferingGroup.repeat:
                repeat_offerings.append(offering)
                continue
            if group_value in (
                OfferingGroup.ms_cs,
                OfferingGroup.graduate,
            ):
                # Legacy ``graduate`` rows (pre-split) land on the MS (CS) board.
                ms_cs_offerings.append(offering)
                continue
            if group_value == OfferingGroup.ms_ds:
                ms_ds_offerings.append(offering)
                continue

            batch = offering.batch
            key = batch.label if batch else "Unassigned"
            if key not in groups_map:
                program_code = None
                if batch is not None and batch.program is not None:
                    program_code = batch.program.code
                groups_map[key] = PreferenceBoardGroup(
                    batch_id=batch.id if batch else None,
                    batch_label=key,
                    program_code=program_code,
                    entry_year=batch.entry_year if batch else None,
                    offering_group=OfferingGroup.regular,
                    rows=[],
                )
                group_order.append(key)
            row = _to_board_row(
                offering,
                label_to_assignee_id=label_to_assignee_id,
                load_status=load_by_offering.get(offering.id),
            )
            if row.note:
                note_set.add(row.note)
            groups_map[key].rows.append(row)

        # Senior batches first: 2023 → 2026; within year CS → SE → AI → SH → EE_CE → A–Z
        def sort_key(label: str) -> tuple:
            g = groups_map[label]
            return (
                g.entry_year or 9999,
                *catalog_code_sort_key(g.program_code),
                label,
            )

        groups = [groups_map[label] for label in sorted(group_order, key=sort_key)]
        repeat_offerings.sort(
            key=lambda o: (int(getattr(o, "sort_order", 0) or 0), o.id)
        )
        repeat_rows: list[PreferenceBoardRow] = []
        for offering in repeat_offerings:
            row = _to_board_row(
                offering,
                label_to_assignee_id=label_to_assignee_id,
                load_status=load_by_offering.get(offering.id),
            )
            if row.note:
                note_set.add(row.note)
            repeat_rows.append(row)
        # Only show the repeats section once it has at least one offering.
        # Page-level / empty-state "Add repeat" creates the first row.
        if repeat_rows:
            groups.append(
                PreferenceBoardGroup(
                    batch_id=None,
                    batch_label=REPEAT_BOARD_GROUP_LABEL,
                    program_code=None,
                    entry_year=None,
                    offering_group=OfferingGroup.repeat,
                    rows=repeat_rows,
                )
            )

        def append_ms_group(
            *,
            offerings_list: list[CourseOffering],
            label: str,
            group: OfferingGroup,
        ) -> None:
            offerings_list.sort(
                key=lambda o: (int(getattr(o, "sort_order", 0) or 0), o.id)
            )
            rows: list[PreferenceBoardRow] = []
            for offering in offerings_list:
                row = _to_board_row(
                    offering,
                    label_to_assignee_id=label_to_assignee_id,
                    load_status=load_by_offering.get(offering.id),
                )
                if row.note:
                    note_set.add(row.note)
                rows.append(row)
            if rows:
                groups.append(
                    PreferenceBoardGroup(
                        batch_id=None,
                        batch_label=label,
                        program_code=None,
                        entry_year=None,
                        offering_group=group,
                        rows=rows,
                    )
                )

        append_ms_group(
            offerings_list=ms_cs_offerings,
            label=MS_CS_BOARD_GROUP_LABEL,
            group=OfferingGroup.ms_cs,
        )
        append_ms_group(
            offerings_list=ms_ds_offerings,
            label=MS_DS_BOARD_GROUP_LABEL,
            group=OfferingGroup.ms_ds,
        )
        note_options = sorted(note_set, key=lambda s: s.lower())

        return PreferenceBoardResponse(
            term_id=term.id,
            term_name=term.name,
            assignee_options=options,
            note_options=note_options,
            groups=groups,
        )

    def update_board_row(
        self,
        preference_id: int,
        payload: PreferenceBoardRowUpdate,
    ) -> PreferenceBoardRowPatchResponse:
        offering = self.repo.get_by_id(preference_id)
        if offering is None:
            raise NotFoundError("Preference not found", details={"id": preference_id})

        if payload.clear_expected_students:
            offering.expected_students = None
        elif payload.expected_students is not None:
            offering.expected_students = payload.expected_students

        next_course_id = offering.course_id
        if payload.course_id is not None and payload.course_id != offering.course_id:
            if self.repo.get_course(payload.course_id) is None:
                raise ValidationAppError(
                    "Course not found",
                    details={"course_id": payload.course_id},
                )
            next_course_id = payload.course_id

        next_section_id = offering.section_id
        if payload.section_id is not None and payload.section_id != offering.section_id:
            if self.repo.get_section(payload.section_id) is None:
                raise ValidationAppError(
                    "Section not found",
                    details={"section_id": payload.section_id},
                )
            next_section_id = payload.section_id

        if (
            next_course_id != offering.course_id
            or next_section_id != offering.section_id
        ):
            self._ensure_unique(
                term_id=offering.term_id,
                course_id=next_course_id,
                section_id=next_section_id,
                offering_group=offering.offering_group or OfferingGroup.regular,
                exclude_id=offering.id,
            )
            offering.course_id = next_course_id
            offering.section_id = next_section_id

        if payload.clear_batch:
            offering.batch_id = None
        elif payload.batch_id is not None and payload.batch_id != offering.batch_id:
            if self.repo.get_batch(payload.batch_id) is None:
                raise ValidationAppError(
                    "Batch not found",
                    details={"batch_id": payload.batch_id},
                )
            offering.batch_id = payload.batch_id

        current_note, _current_pref_v1 = _note_and_pref_v1(offering.notes)
        next_note = current_note
        if payload.clear_note:
            next_note = None
        elif payload.note is not None:
            next_note = payload.note.strip() or None

        # Pref V1 is legacy Excel baggage — not used by workload logic. Drop it
        # from notes whenever the row is saved so the Note field stays clean.
        offering.notes = next_note

        def apply_rank(rank: int, assignee_id: int | None, clear: bool) -> None:
            if clear:
                self.repo.upsert_rank_assignment(
                    offering_id=offering.id,
                    rank=rank,
                    assignee_id=None,
                )
                return
            if assignee_id is not None:
                if self.repo.get_assignee(assignee_id) is None:
                    raise ValidationAppError(
                        "Assignee not found",
                        details={"assignee_id": assignee_id},
                    )
                self.repo.upsert_rank_assignment(
                    offering_id=offering.id,
                    rank=rank,
                    assignee_id=assignee_id,
                )

        apply_rank(1, payload.pref1_assignee_id, payload.clear_pref1)
        apply_rank(2, payload.pref2_assignee_id, payload.clear_pref2)

        self.repo.commit()
        refreshed = self.repo.refresh(offering)

        # One term scan for load badges — do not rebuild/serialize the full board.
        offerings = self.repo.list_for_term(refreshed.term_id, board=True)
        load_by_offering = _compute_load_by_offering(offerings)
        label_map: dict[str, int] = {}
        row_source = refreshed
        for offering_item in offerings:
            if offering_item.id == refreshed.id:
                row_source = offering_item
            for assignment in offering_item.teaching_assignments:
                label = _assignee_label(assignment.assignee)
                if label:
                    label_map[label.casefold()] = assignment.assignee_id
        row = _to_board_row(
            row_source,
            label_to_assignee_id=label_map,
            load_status=load_by_offering.get(row_source.id),
        )
        load_statuses = [
            PreferenceBoardLoadStatusItem(
                offering_id=item.id,
                load_status=load_by_offering.get(item.id),
            )
            for item in offerings
        ]
        return PreferenceBoardRowPatchResponse(row=row, load_statuses=load_statuses)

    def reorder_board_rows(self, payload: PreferenceBoardReorder) -> PreferenceBoardResponse:
        term = self.repo.get_term(payload.term_id)
        if term is None:
            raise NotFoundError("Term not found", details={"term_id": payload.term_id})
        try:
            self.repo.reorder_batch(
                term_id=payload.term_id,
                batch_id=payload.batch_id,
                ordered_ids=payload.ordered_ids,
                offering_group=payload.offering_group,
            )
        except ValueError as exc:
            raise ValidationAppError(str(exc), details={"ordered_ids": payload.ordered_ids}) from exc
        self.repo.commit()
        return self.get_board(payload.term_id)

    def create_preference(self, payload: PreferenceCreate) -> PreferenceRead:
        self._ensure_refs(
            term_id=payload.term_id,
            course_id=payload.course_id,
            section_id=payload.section_id,
            batch_id=payload.batch_id,
            curriculum_slot_id=payload.curriculum_slot_id,
            assignee_id=payload.assignee_id,
        )
        self._ensure_unique(
            term_id=payload.term_id,
            course_id=payload.course_id,
            section_id=payload.section_id,
            offering_group=payload.offering_group,
        )
        offering = CourseOffering(
            term_id=payload.term_id,
            course_id=payload.course_id,
            section_id=payload.section_id,
            batch_id=payload.batch_id,
            curriculum_slot_id=payload.curriculum_slot_id,
            expected_students=payload.expected_students,
            offering_group=payload.offering_group,
            notes=payload.notes,
            sort_order=self.repo.next_sort_order(
                term_id=payload.term_id,
                batch_id=payload.batch_id,
                offering_group=payload.offering_group,
            ),
        )
        self.repo.create(offering)
        self.repo.upsert_primary_assignment(
            offering_id=offering.id,
            assignee_id=payload.assignee_id,
        )
        self.repo.commit()
        return _to_read(self.repo.refresh(offering))

    def update_preference(
        self,
        preference_id: int,
        payload: PreferenceUpdate,
    ) -> PreferenceRead:
        offering = self.repo.get_by_id(preference_id)
        if offering is None:
            raise NotFoundError("Preference not found", details={"id": preference_id})

        self._ensure_refs(
            term_id=payload.term_id,
            course_id=payload.course_id,
            section_id=payload.section_id,
            batch_id=payload.batch_id,
            curriculum_slot_id=payload.curriculum_slot_id,
            assignee_id=payload.assignee_id,
        )
        self._ensure_unique(
            term_id=payload.term_id,
            course_id=payload.course_id,
            section_id=payload.section_id,
            offering_group=payload.offering_group,
            exclude_id=preference_id,
        )

        offering.term_id = payload.term_id
        offering.course_id = payload.course_id
        offering.section_id = payload.section_id
        offering.batch_id = payload.batch_id
        offering.curriculum_slot_id = payload.curriculum_slot_id
        offering.expected_students = payload.expected_students
        offering.offering_group = payload.offering_group
        offering.notes = payload.notes

        self.repo.upsert_primary_assignment(
            offering_id=offering.id,
            assignee_id=payload.assignee_id,
        )
        self.repo.commit()
        return _to_read(self.repo.refresh(offering))

    def delete_preference(self, preference_id: int) -> None:
        offering = self.repo.get_by_id(preference_id)
        if offering is None:
            raise NotFoundError("Preference not found", details={"id": preference_id})
        self.repo.delete(offering)
        self.repo.commit()

    def _draft_row_count(self, payload: dict) -> int:
        if not isinstance(payload, dict):
            return 0
        rows = payload.get("offerings")
        if isinstance(rows, list):
            return len(rows)
        rows = payload.get("rows")
        return len(rows) if isinstance(rows, list) else 0

    def _to_draft_read(self, draft: PreferenceDraft) -> PreferenceDraftRead:
        return PreferenceDraftRead(
            id=draft.id,
            term_id=draft.term_id,
            name=draft.name,
            row_count=self._draft_row_count(draft.payload or {}),
            created_at=draft.created_at,
            updated_at=draft.updated_at,
        )

    def _next_draft_name(self, term_id: int) -> str:
        existing = {
            name
            for name in self.repo.db.scalars(
                select(PreferenceDraft.name).where(PreferenceDraft.term_id == term_id)
            ).all()
        }
        index = 1
        while f"Draft {index}" in existing:
            index += 1
        return f"Draft {index}"

    def _snapshot_board_payload(self, term_id: int) -> dict:
        """Portable snapshot (stable keys) so drafts can be exported cross-server."""
        return build_portable_board(self.repo.db, term_id=term_id)

    def export_board(self, term_id: int) -> dict:
        return build_portable_board(self.repo.db, term_id=term_id)

    def export_board_to_backup(self, term_id: int) -> PreferenceBackupExportResult:
        """Save a portable Preferences JSON snapshot into ``backup/preferences/``."""
        payload = self.export_board(term_id)
        term_name = str((payload.get("term") or {}).get("name") or f"term_{term_id}")
        stamp = download_filename_stamp()
        filename = safe_download_filename(
            f"preferences_{term_name}_{stamp}",
            fallback=f"preferences_{term_id}_{stamp}",
            extension=".json",
        )
        written = write_json_backup(PREFERENCES_BACKUP_DIR, filename, payload)
        exported_at = str(payload.get("exported_at") or "")
        record_audit(
            self.repo.db,
            action="preference_board.exported",
            message=f"Exported {written['filename']} to {written['path']}",
            entity_type="term",
            entity_id=term_id,
            details={
                "filename": written["filename"],
                "path": written["path"],
                "offerings": len(payload.get("offerings") or []),
            },
            commit=True,
        )
        return PreferenceBackupExportResult(
            success=True,
            message=f"Preferences saved to {written['path']}",
            path=written["path"],
            filename=written["filename"],
            term_id=term_id,
            exported_at=exported_at or None,
        )

    def export_board_excel(
        self,
        term_id: int,
        *,
        batch_id: int | None = None,
        department_code: str | None = None,
        offering_kind: str | None = None,
        program_code: str | None = None,
        entry_year: int | None = None,
        entry_years: list[int] | None = None,
        type_category: str | None = None,
        type_note: str | None = None,
        offering_group: str | None = None,
    ) -> tuple[bytes, str, dict[str, object]]:
        board = self.get_board(term_id)
        batch_label: str | None = None
        if batch_id is not None:
            batch = self.repo.get_batch(batch_id)
            if batch is None:
                raise NotFoundError("Batch not found", details={"batch_id": batch_id})
            batch_label = batch.label

        dept_code = _normalize_department_code(department_code)
        if department_code and dept_code is None:
            raise ValidationAppError(
                "department_code must be CS, SH, or EE_CE",
                details={
                    "department_code": department_code,
                    "allowed": sorted(EXPORT_DEPARTMENT_CODES),
                },
            )

        kind = _normalize_offering_kind(offering_kind)
        if offering_kind and not kind:
            raise ValidationAppError(
                "offering_kind must be courses, labs, or both",
                details={
                    "offering_kind": offering_kind,
                    "allowed": sorted(EXPORT_OFFERING_KINDS),
                },
            )
        if not kind:
            kind = "both"

        category = _normalize_type_category(type_category)
        if type_category and category == "":
            raise ValidationAppError(
                "type_category must be core, elective, supporting, thesis, fyp, nc, or other",
                details={
                    "type_category": type_category,
                    "allowed": sorted(EXPORT_TYPE_CATEGORIES),
                },
            )

        group = _normalize_offering_group(offering_group)
        if offering_group and group == "":
            raise ValidationAppError(
                "offering_group must be regular, repeat, ms_cs, or ms_ds",
                details={
                    "offering_group": offering_group,
                    "allowed": sorted(EXPORT_OFFERING_GROUPS),
                },
            )

        programs = sorted(
            {
                part.strip().upper()
                for part in (program_code or "").split(",")
                if part.strip()
            }
        )
        years: list[int] = []
        if entry_years:
            years.extend(int(year) for year in entry_years)
        if entry_year is not None:
            years.append(int(entry_year))
        years = sorted(set(years))
        note = (type_note or "").strip() or None

        content, matching = export_preference_board_excel(
            board,
            batch_id=batch_id,
            department_code=dept_code,
            offering_kind=kind,
            program_codes=programs or None,
            entry_years=years or None,
            type_category=category,
            type_note=note,
            offering_group=group,
        )
        filters: dict[str, object] = {
            "batch_id": batch_id,
            "batch_label": batch_label,
            "department_code": dept_code,
            "offering_kind": kind,
            "program_code": ",".join(programs) if programs else None,
            "entry_year": years[0] if len(years) == 1 else None,
            "entry_years": years or None,
            "type_category": category,
            "type_note": note,
            "offering_group": group,
        }
        if matching == 0:
            parts: list[str] = []
            if batch_label:
                parts.append(f"batch “{batch_label}”")
            if programs:
                parts.append(f"program {', '.join(programs)}")
            if years:
                parts.append(
                    f"year {years[0]}" if len(years) == 1 else f"years {', '.join(map(str, years))}"
                )
            if category:
                parts.append(category)
            if note:
                parts.append(f"type “{note}”")
            if group:
                parts.append(group)
            if dept_code:
                parts.append(f"Pref 1 department {dept_code}")
            if kind != "both":
                parts.append(kind)
            scope = " and ".join(parts) if parts else "this term"
            raise ValidationAppError(
                f"No offerings matched {scope}",
                details={"term_id": term_id, **filters},
            )
        return content, board.term_name, filters

    def export_board_excel_to_backup(
        self,
        term_id: int,
        *,
        batch_id: int | None = None,
        department_code: str | None = None,
        offering_kind: str | None = None,
        program_code: str | None = None,
        entry_year: int | None = None,
        entry_years: list[int] | None = None,
        type_category: str | None = None,
        type_note: str | None = None,
        offering_group: str | None = None,
    ) -> PreferenceBackupExportResult:
        """Save offerings Excel into ``backup/preferences/``."""
        content, term_name, filters = self.export_board_excel(
            term_id,
            batch_id=batch_id,
            department_code=department_code,
            offering_kind=offering_kind,
            program_code=program_code,
            entry_year=entry_year,
            entry_years=entry_years,
            type_category=type_category,
            type_note=type_note,
            offering_group=offering_group,
        )
        stamp = download_filename_stamp()
        bits = [f"offerings_{term_name}"]
        fallback_bits = [f"offerings_{term_id}"]
        dept_code = filters.get("department_code")
        kind = str(filters.get("offering_kind") or "both")
        batch_label = filters.get("batch_label")
        program = filters.get("program_code")
        category = filters.get("type_category")
        if isinstance(dept_code, str) and dept_code:
            bits.append(dept_code)
            fallback_bits.append(dept_code)
        if isinstance(program, str) and program:
            bits.append(program)
            fallback_bits.append(program)
        if isinstance(category, str) and category:
            bits.append(category)
            fallback_bits.append(category)
        if kind != "both":
            bits.append(kind)
            fallback_bits.append(kind)
        if isinstance(batch_label, str) and batch_label:
            bits.append(batch_label)
            fallback_bits.append(f"batch_{batch_id}")
        bits.append(stamp)
        fallback_bits.append(stamp)
        filename = safe_download_filename(
            "_".join(bits),
            fallback="_".join(fallback_bits),
            extension=".xlsx",
        )
        written = write_bytes_backup(PREFERENCES_BACKUP_DIR, filename, content)
        record_audit(
            self.repo.db,
            action="preference_board.exported_excel",
            message=f"Exported offerings Excel {written['filename']} to {written['path']}",
            entity_type="term",
            entity_id=term_id,
            details={
                "filename": written["filename"],
                "path": written["path"],
                **filters,
            },
            commit=True,
        )
        parts = [
            f"{key} {value}"
            for key, value in (
                ("dept", dept_code),
                ("program", program),
                ("type", category),
                ("kind", kind if kind != "both" else None),
                ("batch", batch_label),
            )
            if value
        ]
        suffix = f" ({', '.join(parts)})" if parts else ""
        return PreferenceBackupExportResult(
            success=True,
            message=f"Offerings Excel saved to {written['path']}{suffix}",
            path=written["path"],
            filename=written["filename"],
            term_id=term_id,
        )

    def unassign_preferences(
        self, payload: PreferenceUnassignRequest
    ) -> PreferenceUnassignResult:
        term = self.repo.get_term(payload.term_id)
        if term is None:
            raise NotFoundError("Term not found", details={"id": payload.term_id})

        ranks: list[int] = []
        if payload.clear_pref1:
            ranks.append(1)
        if payload.clear_pref2:
            ranks.append(2)
        if not ranks:
            raise ValidationAppError(
                "Select at least one preference rank to clear",
                details={"clear_pref1": False, "clear_pref2": False},
            )

        offering_ids = payload.offering_ids
        if offering_ids is not None and len(offering_ids) == 0:
            offering_ids = None

        counts = self.repo.clear_rank_assignments(
            term_id=payload.term_id,
            ranks=ranks,
            offering_ids=offering_ids,
        )
        record_audit(
            self.repo.db,
            action="preference_board.unassigned",
            message=(
                f"Cleared Pref ranks {ranks} on term {term.name} "
                f"({counts['offerings_touched']} offerings)"
            ),
            entity_type="term",
            entity_id=payload.term_id,
            details={
                "ranks": ranks,
                "offering_ids": offering_ids,
                **counts,
            },
        )
        self.repo.commit()
        return PreferenceUnassignResult(term_id=payload.term_id, **counts)

    def export_draft(self, draft_id: int) -> dict:
        draft = self.repo.db.get(PreferenceDraft, draft_id)
        if draft is None:
            raise NotFoundError("Preference draft not found", details={"id": draft_id})
        payload = draft.payload if isinstance(draft.payload, dict) else {}
        if str(payload.get("format") or "") == "fwms.preferences_export" or (
            isinstance(payload.get("offerings"), list)
        ):
            # Already portable (v2 snapshot or seed-shaped).
            export = dict(payload)
            export["format"] = payload.get("format") or "fwms.preferences_export"
            export["version"] = int(payload.get("version") or 2)
            export["source"] = {
                "term_id": draft.term_id,
                "draft_id": draft.id,
                "draft_name": draft.name,
            }
            export["mode"] = "replace_term_board"
            return export
        rows = payload.get("rows")
        if not isinstance(rows, list):
            raise ValidationAppError(
                "Draft payload is invalid",
                details={"id": draft_id},
            )
        return portable_from_legacy_draft_rows(
            self.repo.db,
            term_id=draft.term_id,
            draft_rows=rows,
            draft_id=draft.id,
            draft_name=draft.name,
        )

    def export_draft_to_backup(self, draft_id: int) -> PreferenceBackupExportResult:
        """Save a draft Preferences JSON snapshot into ``backup/preferences/``."""
        payload = self.export_draft(draft_id)
        draft_name = str((payload.get("source") or {}).get("draft_name") or f"draft_{draft_id}")
        term_name = str((payload.get("term") or {}).get("name") or "term")
        term_id = (payload.get("source") or {}).get("term_id")
        stamp = download_filename_stamp()
        filename = safe_download_filename(
            f"preferences_{term_name}_{draft_name}_{stamp}",
            fallback=f"preferences_draft_{draft_id}_{stamp}",
            extension=".json",
        )
        written = write_json_backup(PREFERENCES_BACKUP_DIR, filename, payload)
        exported_at = str(payload.get("exported_at") or "")
        record_audit(
            self.repo.db,
            action="preference_draft.exported",
            message=f"Exported draft {written['filename']} to {written['path']}",
            entity_type="preference_draft",
            entity_id=draft_id,
            details={"filename": written["filename"], "path": written["path"]},
            commit=True,
        )
        return PreferenceBackupExportResult(
            success=True,
            message=f"Draft saved to {written['path']}",
            path=written["path"],
            filename=written["filename"],
            term_id=int(term_id) if term_id is not None else None,
            draft_id=draft_id,
            exported_at=exported_at or None,
        )

    def import_board(self, term_id: int, raw: object) -> PreferenceImportReport:
        payload = parse_export_payload(raw)
        result = apply_portable_board(
            self.repo.db,
            term_id=term_id,
            payload=payload,
        )
        record_audit(
            self.repo.db,
            action="preference_board.imported",
            message=(
                f"Imported preferences into term {result.get('term_name')} "
                f"({result.get('created')} created, {result.get('removed')} removed)"
            ),
            entity_type="term",
            entity_id=term_id,
            details={
                "created": result.get("created"),
                "removed": result.get("removed"),
                "skipped": len(result.get("skipped") or []),
                "warnings": len(result.get("warnings") or []),
                "source_term_name": result.get("source_term_name"),
            },
        )
        self.repo.commit()

        def to_issue(item: dict) -> PreferenceImportIssue:
            return PreferenceImportIssue(
                row=item.get("row"),
                course_code=item.get("course_code"),
                section_code=item.get("section_code"),
                rank=item.get("rank"),
                reason=item.get("reason"),
                message=item.get("message"),
            )

        return PreferenceImportReport(
            term_id=int(result["term_id"]),
            term_name=str(result["term_name"]),
            mode=str(result.get("mode") or "replace_term_board"),
            source_term_name=result.get("source_term_name"),
            removed=int(result.get("removed") or 0),
            created=int(result.get("created") or 0),
            skipped=[to_issue(i) for i in (result.get("skipped") or []) if isinstance(i, dict)],
            warnings=[to_issue(i) for i in (result.get("warnings") or []) if isinstance(i, dict)],
        )

    def copy_board(
        self,
        source_term_id: int,
        target_term_id: int,
    ) -> PreferenceImportReport:
        result = copy_board(
            self.repo.db,
            source_term_id=source_term_id,
            target_term_id=target_term_id,
        )
        record_audit(
            self.repo.db,
            action="preference_board.copied",
            message=(
                f"Copied preferences from {result.get('source_term_name')} "
                f"into {result.get('term_name')} "
                f"({result.get('created')} created, {result.get('removed')} removed)"
            ),
            entity_type="term",
            entity_id=target_term_id,
            details={
                "source_term_id": source_term_id,
                "target_term_id": target_term_id,
                "created": result.get("created"),
                "removed": result.get("removed"),
                "source_term_name": result.get("source_term_name"),
            },
        )
        self.repo.commit()
        return PreferenceImportReport(
            term_id=int(result["term_id"]),
            term_name=str(result["term_name"]),
            mode=str(result.get("mode") or "replace_term_board"),
            source_term_name=result.get("source_term_name"),
            removed=int(result.get("removed") or 0),
            created=int(result.get("created") or 0),
            skipped=[],
            warnings=[],
        )

    def list_drafts(self, term_id: int) -> PreferenceDraftListResponse:
        term = self.repo.get_term(term_id)
        if term is None:
            raise NotFoundError("Term not found", details={"term_id": term_id})
        drafts = list(
            self.repo.db.scalars(
                select(PreferenceDraft)
                .where(PreferenceDraft.term_id == term_id)
                .order_by(PreferenceDraft.updated_at.desc(), PreferenceDraft.id.desc())
            ).all()
        )
        items = [self._to_draft_read(draft) for draft in drafts]
        return PreferenceDraftListResponse(items=items, total=len(items))

    def create_draft(self, payload: PreferenceDraftCreate) -> PreferenceDraftRead:
        term = self.repo.get_term(payload.term_id)
        if term is None:
            raise NotFoundError("Term not found", details={"term_id": payload.term_id})

        name = (payload.name or "").strip() or self._next_draft_name(payload.term_id)
        if len(name) > 120:
            raise ValidationAppError(
                "Draft name must be at most 120 characters",
                details={"name": name},
            )

        existing = self.repo.db.scalars(
            select(PreferenceDraft).where(
                PreferenceDraft.term_id == payload.term_id,
                PreferenceDraft.name == name,
            )
        ).first()
        if existing is not None:
            raise ConflictError(
                "A draft with this name already exists for the term",
                details={"term_id": payload.term_id, "name": name, "existing_id": existing.id},
            )

        snapshot = self._snapshot_board_payload(payload.term_id)
        draft = PreferenceDraft(
            term_id=payload.term_id,
            name=name,
            payload=snapshot,
        )
        self.repo.create(draft)
        record_audit(
            self.repo.db,
            action="preference_draft.created",
            message=f"Saved preference draft '{name}'",
            entity_type="preference_draft",
            entity_id=draft.id,
            details={
                "term_id": payload.term_id,
                "name": name,
                "row_count": self._draft_row_count(snapshot),
            },
        )
        self.repo.commit()
        self.repo.db.refresh(draft)
        return self._to_draft_read(draft)

    def load_draft(self, draft_id: int) -> PreferenceBoardResponse:
        draft = self.repo.db.get(PreferenceDraft, draft_id)
        if draft is None:
            raise NotFoundError("Preference draft not found", details={"id": draft_id})

        payload = draft.payload if isinstance(draft.payload, dict) else {}

        # Portable / seed-shaped drafts: full replace for exact restore.
        if isinstance(payload.get("offerings"), list):
            apply_portable_board(
                self.repo.db,
                term_id=draft.term_id,
                payload=payload,
            )
            record_audit(
                self.repo.db,
                action="preference_draft.loaded",
                message=f"Loaded preference draft '{draft.name}'",
                entity_type="preference_draft",
                entity_id=draft.id,
                details={"term_id": draft.term_id, "name": draft.name, "mode": "replace"},
            )
            self.repo.commit()
            return self.get_board(draft.term_id)

        rows = payload.get("rows")
        if not isinstance(rows, list):
            raise ValidationAppError(
                "Draft payload is invalid",
                details={"id": draft_id},
            )

        offerings = {o.id: o for o in self.repo.list_for_term(draft.term_id)}

        for entry in rows:
            if not isinstance(entry, dict):
                continue
            offering_id = entry.get("offering_id")
            if not isinstance(offering_id, int):
                continue
            offering = offerings.get(offering_id)
            if offering is None:
                continue

            section_id = entry.get("section_id")
            if isinstance(section_id, int) and section_id != offering.section_id:
                if self.repo.get_section(section_id) is None:
                    raise ValidationAppError(
                        "Section not found while loading draft",
                        details={"section_id": section_id, "offering_id": offering_id},
                    )
                try:
                    self._ensure_unique(
                        term_id=offering.term_id,
                        course_id=offering.course_id,
                        section_id=section_id,
                        offering_group=offering.offering_group or OfferingGroup.regular,
                        exclude_id=offering.id,
                    )
                    offering.section_id = section_id
                except ConflictError:
                    # Keep current section if the draft section collides.
                    pass

            if "expected_students" in entry:
                students = entry.get("expected_students")
                offering.expected_students = (
                    int(students) if isinstance(students, int) else None
                )

            note = entry.get("note")
            if note is None or (isinstance(note, str) and not note.strip()):
                offering.notes = None
            elif isinstance(note, str):
                offering.notes = note.strip()

            sort_order = entry.get("sort_order")
            if isinstance(sort_order, int):
                offering.sort_order = sort_order

            for rank, key in (
                (1, "pref1_assignee_id"),
                (2, "pref2_assignee_id"),
            ):
                raw = entry.get(key)
                assignee_id = int(raw) if isinstance(raw, int) else None
                if assignee_id is not None and self.repo.get_assignee(assignee_id) is None:
                    assignee_id = None
                self.repo.upsert_rank_assignment(
                    offering_id=offering.id,
                    rank=rank,
                    assignee_id=assignee_id,
                )

        record_audit(
            self.repo.db,
            action="preference_draft.loaded",
            message=f"Loaded preference draft '{draft.name}'",
            entity_type="preference_draft",
            entity_id=draft.id,
            details={"term_id": draft.term_id, "name": draft.name, "mode": "patch"},
        )
        self.repo.commit()
        return self.get_board(draft.term_id)

    def delete_draft(self, draft_id: int) -> None:
        draft = self.repo.db.get(PreferenceDraft, draft_id)
        if draft is None:
            raise NotFoundError("Preference draft not found", details={"id": draft_id})
        name = draft.name
        term_id = draft.term_id
        self.repo.delete(draft)
        record_audit(
            self.repo.db,
            action="preference_draft.deleted",
            message=f"Deleted preference draft '{name}'",
            entity_type="preference_draft",
            entity_id=draft_id,
            details={"term_id": term_id, "name": name},
        )
        self.repo.commit()
