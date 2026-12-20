"""Ranks lookup API (read-only)."""

from fastapi import APIRouter, Depends

from app.api.deps import get_rank_service
from app.schemas.ranks import RankListResponse
from app.services.ranks import RankService

router = APIRouter(prefix="/ranks", tags=["ranks"])


@router.get("", response_model=RankListResponse)
def list_ranks(
    service: RankService = Depends(get_rank_service),
) -> RankListResponse:
    return service.list_ranks()
