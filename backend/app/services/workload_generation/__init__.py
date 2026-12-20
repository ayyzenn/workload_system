"""Workload generation package."""

from app.services.workload_generation.generator import WorkloadGenerationService
from app.services.workload_generation.models import GeneratedWorkload

__all__ = ["WorkloadGenerationService", "GeneratedWorkload"]
