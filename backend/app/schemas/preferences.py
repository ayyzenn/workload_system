"""Pydantic schemas for Preferences API (course offerings + primary assignee)."""

from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field

from app.models.enums import OfferingGroup
from app.schemas.common import PaginatedResponse


class PreferenceBase(BaseModel):
    term_id: int = Field(..., gt=0)
    course_id: int = Field(..., gt=0)
    section_id: int = Field(..., gt=0)
    batch_id: int | None = Field(None, gt=0)
    curriculum_slot_id: int | None = Field(None, gt=0)
    expected_students: int | None = Field(None, ge=0)
    offering_group: OfferingGroup = OfferingGroup.regular
    notes: str | None = None
    assignee_id: int | None = Field(
        None,
        gt=0,
        description="Primary preference assignee (teaching_assignments rank=1)",
    )


class PreferenceCreate(PreferenceBase):
    pass


class PreferenceUpdate(PreferenceBase):
    """Full replace (PUT). offering_group is required (no create default)."""

    offering_group: OfferingGroup


class PreferenceRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    term_id: int
    course_id: int
    section_id: int
    batch_id: int | None
    curriculum_slot_id: int | None
    expected_students: int | None
    offering_group: OfferingGroup
    notes: str | None
    assignee_id: int | None = None
    preference_rank: int | None = None
    term_name: str | None = None
    course_code: str | None = None
    course_name: str | None = None
    section_code: str | None = None
    batch_label: str | None = None
    curriculum_slot_label: str | None = None
    assignee_label: str | None = None
    created_at: datetime
    updated_at: datetime


class PreferenceListResponse(PaginatedResponse[PreferenceRead]):
    pass


class PreferenceAssigneeOption(BaseModel):
    id: int
    label: str
    kind: str
    rank_code: str | None = None
    department_code: str | None = None
    faculty_id: int | None = None


class PreferenceLoadStatus(BaseModel):
    """Teaching-load flag for the load-counting assignee on this row."""

    level: str  # ok | visiting | error
    message: str | None = None
    count: int = 0
    rank_code: str | None = None
    assignee_id: int | None = None
    max_courses: int | None = None


class PreferenceBoardRow(BaseModel):
    id: int
    course_id: int
    section_id: int
    course_code: str
    course_name: str
    section_code: str
    note: str | None = None
    credit_hours: float | None = None
    expected_students: int | None = None
    offering_group: OfferingGroup = OfferingGroup.regular
    batch_id: int | None = None
    batch_label: str | None = None
    batch_entry_year: int | None = None
    batch_program_code: str | None = None
    pref_v1_assignee_id: int | None = None
    pref_v1_label: str | None = None
    pref1_assignee_id: int | None = None
    pref1_label: str | None = None
    pref2_assignee_id: int | None = None
    pref2_label: str | None = None
    load_status: PreferenceLoadStatus | None = None


class PreferenceBoardLoadStatusItem(BaseModel):
    """Per-offering load badge after a row patch (keeps sibling rows accurate)."""

    offering_id: int
    load_status: PreferenceLoadStatus | None = None


class PreferenceBoardRowPatchResponse(BaseModel):
    """Row save result: updated row + load badges for the whole term board."""

    row: PreferenceBoardRow
    load_statuses: list[PreferenceBoardLoadStatusItem] = Field(default_factory=list)


class PreferenceBoardGroup(BaseModel):
    batch_id: int | None
    batch_label: str
    program_code: str | None = None
    entry_year: int | None = None
    offering_group: OfferingGroup = OfferingGroup.regular
    rows: list[PreferenceBoardRow]


class PreferenceBoardResponse(BaseModel):
    term_id: int
    term_name: str
    assignee_options: list[PreferenceAssigneeOption]
    note_options: list[str]
    groups: list[PreferenceBoardGroup]


class PreferenceBoardRowUpdate(BaseModel):
    course_id: int | None = Field(None, gt=0)
    expected_students: int | None = Field(None, ge=0)
    clear_expected_students: bool = False
    section_id: int | None = Field(None, gt=0)
    batch_id: int | None = Field(None, gt=0)
    clear_batch: bool = False
    note: str | None = None
    clear_note: bool = False
    pref_v1_assignee_id: int | None = Field(None, gt=0)
    clear_pref_v1: bool = False
    pref1_assignee_id: int | None = Field(None, gt=0)
    pref2_assignee_id: int | None = Field(None, gt=0)
    clear_pref1: bool = False
    clear_pref2: bool = False


class PreferenceBoardReorder(BaseModel):
    term_id: int = Field(..., gt=0)
    batch_id: int | None = Field(None, gt=0)
    offering_group: OfferingGroup | None = None
    ordered_ids: list[int] = Field(..., min_length=1)


class PreferenceDraftCreate(BaseModel):
    term_id: int = Field(..., gt=0)
    name: str | None = Field(
        None,
        max_length=120,
        description="Optional label. Leave empty to auto-name as Draft 1, Draft 2, …",
    )


class PreferenceDraftRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    term_id: int
    name: str
    row_count: int = 0
    created_at: datetime
    updated_at: datetime


class PreferenceDraftListResponse(BaseModel):
    items: list[PreferenceDraftRead]
    total: int


class PreferenceImportIssue(BaseModel):
    row: int | None = None
    course_code: str | None = None
    section_code: str | None = None
    rank: int | None = None
    reason: str | None = None
    message: str | None = None


class PreferenceImportReport(BaseModel):
    """Result of importing a portable Preferences export into a term board."""

    term_id: int
    term_name: str
    mode: str = "replace_term_board"
    source_term_name: str | None = None
    removed: int = 0
    created: int = 0
    skipped: list[PreferenceImportIssue] = Field(default_factory=list)
    warnings: list[PreferenceImportIssue] = Field(default_factory=list)


class PreferenceCopyRequest(BaseModel):
    """Same-server copy of one term's Preferences board onto another term."""

    source_term_id: int = Field(..., gt=0)
    target_term_id: int = Field(..., gt=0)


class PreferenceUnassignRequest(BaseModel):
    """Clear Pref 1 / Pref 2 on offerings."""

    term_id: int = Field(..., gt=0)
    offering_ids: list[int] | None = Field(
        None,
        description="When omitted or empty, clear assignments for every offering in the term.",
    )
    clear_pref1: bool = True
    clear_pref2: bool = True


class PreferenceUnassignResult(BaseModel):
    term_id: int
    offerings_touched: int
    cleared_pref1: int
    cleared_pref2: int


class PreferenceBackupExportResult(BaseModel):
    """Result of saving a Preferences export into ``backup/preferences/``."""

    success: bool = True
    message: str
    path: str
    filename: str
    term_id: int | None = None
    draft_id: int | None = None
    exported_at: str | None = None
