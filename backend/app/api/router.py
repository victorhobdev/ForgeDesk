from fastapi import APIRouter

from app.api.routes.chats import router as chats_router
from app.api.routes.executions import router as executions_router
from app.api.routes.messages import router as messages_router
from app.api.routes.projects import router as projects_router


api_router = APIRouter()
api_router.include_router(projects_router)
api_router.include_router(chats_router)
api_router.include_router(messages_router)
api_router.include_router(executions_router)
