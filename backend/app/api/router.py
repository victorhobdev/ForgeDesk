from fastapi import APIRouter

from app.api.routes.agent_coordination import router as agent_coordination_router
from app.api.routes.audit_retention import router as audit_retention_router
from app.api.routes.default_autonomous_agent import router as default_autonomous_agent_router
from app.api.routes.execution_attempts import router as execution_attempts_router
from app.api.routes.execution_requests import router as execution_requests_router
from app.api.routes.git_delivery import router as git_delivery_router
from app.api.routes.governed_delivery import router as governed_delivery_router
from app.api.routes.health import router as health_router
from app.api.routes.local_checks import router as local_checks_router
from app.api.routes.patch_applications import router as patch_applications_router
from app.api.routes.patch_proposals import router as patch_proposals_router
from app.api.routes.patch_reviews import router as patch_reviews_router
from app.api.routes.provider_runtime_agent import router as provider_runtime_agent_router
from app.api.routes.projects import router as projects_router
from app.api.routes.registry import router as registry_router
from app.api.routes.tasks import router as tasks_router


api_router = APIRouter()
api_router.include_router(agent_coordination_router)
api_router.include_router(audit_retention_router)
api_router.include_router(default_autonomous_agent_router)
api_router.include_router(execution_attempts_router)
api_router.include_router(execution_requests_router)
api_router.include_router(git_delivery_router)
api_router.include_router(governed_delivery_router)
api_router.include_router(health_router)
api_router.include_router(local_checks_router)
api_router.include_router(patch_applications_router)
api_router.include_router(patch_proposals_router)
api_router.include_router(patch_reviews_router)
api_router.include_router(provider_runtime_agent_router)
api_router.include_router(projects_router)
api_router.include_router(registry_router)
api_router.include_router(tasks_router)
