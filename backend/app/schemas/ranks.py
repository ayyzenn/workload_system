"""Pydantic schemas for the read-only Ranks lookup API."""

from pydantic import BaseModel, ConfigDict


class RankRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    code: str
    name: str
    sort_order: int


class RankListResponse(BaseModel):
    items: list[RankRead]
