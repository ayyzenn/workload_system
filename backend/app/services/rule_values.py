"""Typed value helpers for workload rules and faculty constraint overrides."""

from __future__ import annotations

from decimal import Decimal, InvalidOperation
from typing import Any

from app.core.exceptions import ValidationAppError

VALUE_TYPES = frozenset({"integer", "boolean", "decimal", "text", "json"})
SCOPE_TYPES = frozenset({"global", "department", "rank", "term", "program"})
CATEGORIES = frozenset(
    {"capacity", "priority", "assignment", "eligibility", "expertise", "faculty"}
)

FACULTY_CONSTRAINT_CODES = frozenset(
    {
        "max_credit_hours",
        "max_courses",
        "available_for_labs",
        "available_for_lectures",
        "can_supervise_projects",
        "teaching_status",
        "faculty_active",
    }
)


def read_typed_value(row: Any) -> Any:
    if getattr(row, "value_integer", None) is not None:
        return int(row.value_integer)
    if getattr(row, "value_boolean", None) is not None:
        return bool(row.value_boolean)
    if getattr(row, "value_decimal", None) is not None:
        return Decimal(str(row.value_decimal))
    if getattr(row, "value_text", None) is not None:
        return str(row.value_text)
    if getattr(row, "value_json", None) is not None:
        return row.value_json
    return None


def coerce_and_validate_value(
    *,
    value_type: str,
    value: Any,
    validation: dict[str, Any] | None,
) -> Any:
    """Coerce raw JSON value to the definition type and apply validation metadata."""
    rules = validation or {}
    if value is None:
        if rules.get("required"):
            raise ValidationAppError("Value is required")
        return None

    if value_type == "integer":
        if isinstance(value, bool) or not isinstance(value, (int, float, str)):
            raise ValidationAppError("Expected an integer value")
        try:
            coerced: Any = int(value)
        except (TypeError, ValueError) as exc:
            raise ValidationAppError("Expected an integer value") from exc
        if isinstance(value, float) and value != coerced:
            raise ValidationAppError("Expected an integer value")
    elif value_type == "boolean":
        if not isinstance(value, bool):
            raise ValidationAppError("Expected a boolean value")
        coerced = value
    elif value_type == "decimal":
        try:
            coerced = Decimal(str(value))
        except (InvalidOperation, TypeError, ValueError) as exc:
            raise ValidationAppError("Expected a decimal value") from exc
    elif value_type == "text":
        if not isinstance(value, str):
            raise ValidationAppError("Expected a text value")
        coerced = value.strip()
        if not coerced and rules.get("required"):
            raise ValidationAppError("Value is required")
    elif value_type == "json":
        coerced = value
    else:
        raise ValidationAppError(
            "Unsupported value type",
            details={"value_type": value_type},
        )

    if "enum" in rules and coerced not in rules["enum"]:
        raise ValidationAppError(
            "Value is not in the allowed enum",
            details={"allowed": rules["enum"], "value": coerced},
        )
    if "min" in rules and coerced < rules["min"]:
        raise ValidationAppError(
            "Value is below the minimum",
            details={"min": rules["min"], "value": coerced},
        )
    if "max" in rules and coerced > rules["max"]:
        raise ValidationAppError(
            "Value is above the maximum",
            details={"max": rules["max"], "value": coerced},
        )
    return coerced


TYPED_VALUE_COLUMNS = (
    "value_integer",
    "value_boolean",
    "value_decimal",
    "value_text",
    "value_json",
)


def typed_columns_for_value(*, value_type: str, value: Any) -> dict[str, Any]:
    """Return only the one active typed column.

    Inactive columns must be omitted (not set to Python None). psycopg binds
    None for JSONB as Jsonb(None) (JSON null), which is NOT SQL NULL and
    violates ck_*_one_typed_value when another typed column is also set.
    """
    if value_type == "integer":
        return {"value_integer": int(value)}
    if value_type == "boolean":
        return {"value_boolean": bool(value)}
    if value_type == "decimal":
        return {"value_decimal": Decimal(str(value))}
    if value_type == "text":
        return {"value_text": str(value)}
    if value_type == "json":
        return {"value_json": value}
    raise ValidationAppError(
        "Unsupported value type",
        details={"value_type": value_type},
    )


def apply_typed_columns(row: Any, *, value_type: str, value: Any) -> None:
    """Set the active typed column and clear siblings to ORM NULL.

    Use on UPDATE/UPSERT of existing rows so CHECK one-typed-value stays valid
    when value_type changes. Prefer ``typed_columns_for_value`` alone on INSERT
    via ``**kwargs`` so inactive JSONB columns are omitted entirely.
    """
    active = typed_columns_for_value(value_type=value_type, value=value)
    for column in TYPED_VALUE_COLUMNS:
        setattr(row, column, active.get(column))


def serialize_value(value: Any) -> Any:
    if isinstance(value, Decimal):
        # Prefer int when integral for clean JSON.
        if value == value.to_integral_value():
            return int(value)
        return float(value)
    return value
