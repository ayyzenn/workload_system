"""Shared pagination query parameters."""

from typing import Annotated

from fastapi import Query

from app.core.constants import DEFAULT_PAGE_LIMIT, MAX_PAGE_LIMIT


def pagination_params(
    skip: Annotated[int, Query(ge=0)] = 0,
    limit: Annotated[int, Query(ge=1, le=MAX_PAGE_LIMIT)] = DEFAULT_PAGE_LIMIT,
) -> tuple[int, int]:
    return skip, limit
