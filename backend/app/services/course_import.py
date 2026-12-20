"""Import only the Courses sheet from an FWMS / academics workbook (insert-only)."""

from __future__ import annotations

import re
from pathlib import Path

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.catalog import Course
from app.models.planning import CoursePrerequisite
from app.services.audit import record_audit
from app.services.excel_import.normalize import clean_str, normalize_name, parse_credit_hours
from app.services.excel_import.reader import read_workbook
from app.services.excel_import.report import (
    ImportIssue,
    ImportReport,
    IssueSeverity,
    StepStats,
    new_report,
)

_PREREQ_SPLIT_RE = re.compile(r"[,;/]|(?:\s+and\s+)", re.IGNORECASE)


def split_prerequisite_tokens(value: object | None) -> list[str]:
    text = clean_str(value)
    if text is None:
        return []
    tokens: list[str] = []
    for part in _PREREQ_SPLIT_RE.split(text):
        item = clean_str(part)
        if item:
            tokens.append(item)
    return tokens


class CourseCatalogImportService:
    def __init__(self, db: Session) -> None:
        self.db = db

    def import_courses(
        self,
        *,
        file_path: str | Path,
        dry_run: bool = False,
    ) -> ImportReport:
        report = new_report(
            source_file=str(file_path),
            term_name="(course catalog)",
            dry_run=dry_run,
            mode="best_effort",
        )
        try:
            workbook = read_workbook(file_path)
        except Exception as exc:  # noqa: BLE001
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

        if not workbook.courses:
            report.add_issue(
                ImportIssue(
                    severity=IssueSeverity.error,
                    sheet="Courses",
                    code="courses_sheet_missing",
                    message=(
                        'No usable course rows found. Expected columns '
                        '"Code", "Course", "Cr. Hrs.", and optional "Pre Req." '
                        '(or a legacy FWMS Courses sheet).'
                    ),
                )
            )
            report.finalize()
            return report

        stats = StepStats(step="courses")
        existing = list(self.db.scalars(select(Course)).all())
        codes = {c.code.upper(): c for c in existing if c.code}

        for row in workbook.courses:
            if not row.code or not row.name:
                stats.skipped_invalid += 1
                report.add_issue(
                    ImportIssue(
                        severity=IssueSeverity.warning,
                        sheet="Courses",
                        row=row.row,
                        code="incomplete_course_row",
                        message="Skipped row missing code or name",
                        raw_value=row.code or row.name,
                    )
                )
                continue

            credits = parse_credit_hours(row.credit_hours)
            if credits is None:
                stats.skipped_invalid += 1
                report.add_issue(
                    ImportIssue(
                        severity=IssueSeverity.error,
                        sheet="Courses",
                        row=row.row,
                        code="invalid_credit_hours",
                        message=f"Invalid credit hours for {row.code}",
                        raw_value=row.credit_hours,
                    )
                )
                continue

            code_key = row.code.strip().upper()
            if code_key in codes:
                stats.skipped_existing += 1
                existing_course = codes[code_key]
                report.add_issue(
                    ImportIssue(
                        severity=IssueSeverity.info,
                        sheet="Courses",
                        row=row.row,
                        code="course_already_entered",
                        message=(
                            f"This course is already entered: {existing_course.code} — "
                            f"{existing_course.name}"
                        ),
                        raw_value=row.code,
                    )
                )
                continue

            if dry_run:
                stats.inserted += 1
                # Placeholder so Pre Req. resolution can validate in dry run.
                codes[code_key] = Course(
                    code=row.code.strip(),
                    name=row.name.strip(),
                    credit_hours=credits,
                    is_active=True,
                )
                continue

            course = Course(
                code=row.code.strip(),
                name=row.name.strip(),
                credit_hours=credits,
                is_active=True,
            )
            self.db.add(course)
            self.db.flush()
            codes[code_key] = course
            stats.inserted += 1

        report.stats.append(stats)

        prereq_stats = self._import_inline_prerequisites(
            workbook.courses,
            codes=codes,
            report=report,
            dry_run=dry_run,
        )
        if prereq_stats.inserted or prereq_stats.skipped_existing or prereq_stats.skipped_invalid:
            report.stats.append(prereq_stats)

        if dry_run:
            self.db.rollback()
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
            record_audit(
                self.db,
                action="courses.imported",
                message=(
                    f"Imported course catalog ({stats.inserted} new"
                    + (
                        f", {prereq_stats.inserted} prerequisites"
                        if prereq_stats.inserted
                        else ""
                    )
                    + ")"
                ),
                entity_type="course",
                details={
                    "inserted": stats.inserted,
                    "skipped_existing": stats.skipped_existing,
                    "skipped_invalid": stats.skipped_invalid,
                    "prerequisites_inserted": prereq_stats.inserted,
                    "prerequisites_skipped_existing": prereq_stats.skipped_existing,
                    "prerequisites_skipped_invalid": prereq_stats.skipped_invalid,
                    "source_file": Path(report.source_file).name,
                },
                commit=True,
            )

        report.finalize()
        return report

    def _import_inline_prerequisites(
        self,
        rows,
        *,
        codes: dict[str, Course],
        report: ImportReport,
        dry_run: bool,
    ) -> StepStats:
        stats = StepStats(step="prerequisites")
        by_name: dict[str, Course] = {}
        for course in codes.values():
            if course.name:
                by_name.setdefault(normalize_name(course.name).lower(), course)

        def resolve(token: str) -> Course | None:
            by_code = codes.get(token.strip().upper())
            if by_code is not None:
                return by_code
            return by_name.get(normalize_name(token).lower())

        for row in rows:
            if not row.code or not row.prerequisites:
                continue
            course = codes.get(row.code.strip().upper())
            if course is None:
                continue

            for token in split_prerequisite_tokens(row.prerequisites):
                prereq = resolve(token)
                if prereq is None:
                    stats.skipped_invalid += 1
                    report.add_issue(
                        ImportIssue(
                            severity=IssueSeverity.warning,
                            sheet="Courses",
                            row=row.row,
                            column="Pre Req.",
                            code="unresolved_prerequisite",
                            message=(
                                f"Could not resolve prerequisite “{token}” for {row.code}"
                            ),
                            raw_value=token,
                        )
                    )
                    continue
                if course.id is None or prereq.id is None:
                    # Dry-run placeholders have no ids — count as would-insert.
                    if course.code.upper() == prereq.code.upper():
                        stats.skipped_invalid += 1
                        report.add_issue(
                            ImportIssue(
                                severity=IssueSeverity.error,
                                sheet="Courses",
                                row=row.row,
                                code="self_prerequisite",
                                message=f"Course {row.code} cannot require itself",
                            )
                        )
                        continue
                    stats.inserted += 1
                    continue
                if course.id == prereq.id:
                    stats.skipped_invalid += 1
                    report.add_issue(
                        ImportIssue(
                            severity=IssueSeverity.error,
                            sheet="Courses",
                            row=row.row,
                            code="self_prerequisite",
                            message=f"Course {row.code} cannot require itself",
                        )
                    )
                    continue

                existing = self.db.scalars(
                    select(CoursePrerequisite).where(
                        CoursePrerequisite.course_id == course.id,
                        CoursePrerequisite.prerequisite_course_id == prereq.id,
                    )
                ).first()
                if existing:
                    stats.skipped_existing += 1
                    continue
                if dry_run:
                    stats.inserted += 1
                    continue
                self.db.add(
                    CoursePrerequisite(
                        course_id=course.id,
                        prerequisite_course_id=prereq.id,
                    )
                )
                stats.inserted += 1

        if not dry_run and stats.inserted:
            self.db.flush()
        return stats
