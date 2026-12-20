"""API v1 router aggregate."""

from fastapi import APIRouter

from app.api.v1.routers import (
    audit,
    auth,
    batch_advisors,
    batches,
    course_type_tags,
    courses,
    departments,
    electives,
    faculty_constraints,
    imports,
    live,
    preferences,
    programs,
    ranks,
    sections,
    system,
    teachers,
    terms,
    workload,
    workload_rules,
)

api_router = APIRouter()
api_router.include_router(auth.router)
api_router.include_router(departments.router)
api_router.include_router(teachers.router)
api_router.include_router(batch_advisors.router)
api_router.include_router(ranks.router)
api_router.include_router(terms.router)
api_router.include_router(programs.router)
api_router.include_router(batches.router)
api_router.include_router(sections.router)
api_router.include_router(course_type_tags.router)
api_router.include_router(courses.router)
api_router.include_router(preferences.router)
api_router.include_router(workload.router)
api_router.include_router(electives.router)
api_router.include_router(workload_rules.router)
api_router.include_router(faculty_constraints.router)
api_router.include_router(imports.router)
api_router.include_router(system.router)
api_router.include_router(audit.router)
api_router.include_router(live.router)
