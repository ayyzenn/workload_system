"""Workload Rules CRUD API."""

from typing import Annotated

from fastapi import APIRouter, Depends, Query, Response, status

from app.api.deps import get_workload_rule_service, pagination_params
from app.schemas.workload_rules import (
    WorkloadRuleDefinitionCreate,
    WorkloadRuleDefinitionListResponse,
    WorkloadRuleDefinitionRead,
    WorkloadRuleDefinitionUpdate,
    WorkloadRuleValueCreate,
    WorkloadRuleValueListResponse,
    WorkloadRuleValueRead,
    WorkloadRuleValueUpdate,
)
from app.services.workload_rules import WorkloadRuleService

router = APIRouter(prefix="/workload-rules", tags=["workload-rules"])


@router.get("/definitions", response_model=WorkloadRuleDefinitionListResponse)
def list_definitions(
    pagination: Annotated[tuple[int, int], Depends(pagination_params)],
    q: str | None = Query(None, max_length=120),
    category: str | None = Query(None, max_length=32),
    is_active: bool | None = Query(None),
    service: WorkloadRuleService = Depends(get_workload_rule_service),
) -> WorkloadRuleDefinitionListResponse:
    skip, limit = pagination
    return service.list_definitions(
        skip=skip,
        limit=limit,
        q=q,
        category=category,
        is_active=is_active,
    )


@router.post(
    "/definitions",
    response_model=WorkloadRuleDefinitionRead,
    status_code=status.HTTP_201_CREATED,
)
def create_definition(
    payload: WorkloadRuleDefinitionCreate,
    service: WorkloadRuleService = Depends(get_workload_rule_service),
) -> WorkloadRuleDefinitionRead:
    return service.create_definition(payload)


@router.get("/definitions/{definition_id}", response_model=WorkloadRuleDefinitionRead)
def get_definition(
    definition_id: int,
    service: WorkloadRuleService = Depends(get_workload_rule_service),
) -> WorkloadRuleDefinitionRead:
    return service.get_definition(definition_id)


@router.put("/definitions/{definition_id}", response_model=WorkloadRuleDefinitionRead)
def update_definition(
    definition_id: int,
    payload: WorkloadRuleDefinitionUpdate,
    service: WorkloadRuleService = Depends(get_workload_rule_service),
) -> WorkloadRuleDefinitionRead:
    return service.update_definition(definition_id, payload)


@router.delete("/definitions/{definition_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_definition(
    definition_id: int,
    service: WorkloadRuleService = Depends(get_workload_rule_service),
) -> Response:
    service.delete_definition(definition_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.get("/values", response_model=WorkloadRuleValueListResponse)
def list_values(
    pagination: Annotated[tuple[int, int], Depends(pagination_params)],
    rule_code: str | None = Query(None, max_length=64),
    scope_type: str | None = Query(None, max_length=32),
    service: WorkloadRuleService = Depends(get_workload_rule_service),
) -> WorkloadRuleValueListResponse:
    skip, limit = pagination
    return service.list_values(
        skip=skip,
        limit=limit,
        rule_code=rule_code,
        scope_type=scope_type,
    )


@router.post(
    "/values",
    response_model=WorkloadRuleValueRead,
    status_code=status.HTTP_201_CREATED,
)
def create_value(
    payload: WorkloadRuleValueCreate,
    service: WorkloadRuleService = Depends(get_workload_rule_service),
) -> WorkloadRuleValueRead:
    return service.create_value(payload)


@router.get("/values/{value_id}", response_model=WorkloadRuleValueRead)
def get_value(
    value_id: int,
    service: WorkloadRuleService = Depends(get_workload_rule_service),
) -> WorkloadRuleValueRead:
    return service.get_value(value_id)


@router.put("/values/{value_id}", response_model=WorkloadRuleValueRead)
def update_value(
    value_id: int,
    payload: WorkloadRuleValueUpdate,
    service: WorkloadRuleService = Depends(get_workload_rule_service),
) -> WorkloadRuleValueRead:
    return service.update_value(value_id, payload)


@router.delete("/values/{value_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_value(
    value_id: int,
    service: WorkloadRuleService = Depends(get_workload_rule_service),
) -> Response:
    service.delete_value(value_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)
