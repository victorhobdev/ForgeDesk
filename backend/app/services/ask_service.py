from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from uuid import UUID

import httpx
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import Settings, get_settings
from app.core.errors import ConflictError, ExternalServiceError, NotFoundError, ValidationError
from app.models.chat import Chat
from app.models.message import Message
from app.models.project import Project
from app.schemas.ask import AskRequest
from app.schemas.common import MessageRole


SAFE_TEXT_EXTENSIONS = {".md", ".txt", ".py", ".ts", ".tsx", ".json", ".yml", ".yaml"}


@dataclass(frozen=True)
class AskProviderResult:
    answer: str
    provider: str | None


@dataclass(frozen=True)
class AskResult:
    user_message: Message
    assistant_message: Message
    provider: str | None
    used_context_files: list[str]


@dataclass(frozen=True)
class ReadFileContext:
    relative_path: str
    content: str


class AskService:
    def __init__(self, settings: Settings | None = None) -> None:
        self.settings = settings or get_settings()

    async def ask(self, session: AsyncSession, chat_id: UUID, data: AskRequest) -> AskResult:
        chat = await self._get_chat(session, chat_id)
        project = await self._get_project(session, data.project_id)
        if chat.project_id != project.id:
            raise ConflictError("chat does not belong to project.")

        file_contexts = self._read_project_files(project, data.file_paths)
        used_context_files = [item.relative_path for item in file_contexts]
        model = data.model or self.settings.default_ask_model

        user_message = Message(
            chat_id=chat.id,
            role=MessageRole.USER.value,
            content=data.prompt,
            metadata_json={"mode": "ask", "used_context_files": used_context_files},
        )
        provider_result = await self._resolve_ask_provider(model=model, prompt=data.prompt, file_contexts=file_contexts)
        assistant_message = Message(
            chat_id=chat.id,
            role=MessageRole.ASSISTANT.value,
            content=provider_result.answer,
            metadata_json={
                "mode": "ask",
                "provider": provider_result.provider,
                "used_context_files": used_context_files,
                "ask_status": "answered" if provider_result.provider is not None else "provider_not_configured",
            },
        )
        session.add(user_message)
        session.add(assistant_message)
        await session.commit()
        await session.refresh(user_message)
        await session.refresh(assistant_message)

        return AskResult(
            user_message=user_message,
            assistant_message=assistant_message,
            provider=provider_result.provider,
            used_context_files=used_context_files,
        )

    async def _get_chat(self, session: AsyncSession, chat_id: UUID) -> Chat:
        chat = await session.get(Chat, chat_id)
        if chat is None:
            raise NotFoundError(f"chat not found: {chat_id}")
        return chat

    async def _get_project(self, session: AsyncSession, project_id: UUID) -> Project:
        project = await session.get(Project, project_id)
        if project is None:
            raise NotFoundError(f"project not found: {project_id}")
        return project

    def _read_project_files(self, project: Project, file_paths: list[str] | None) -> list[ReadFileContext]:
        requested_paths = file_paths or []
        if not requested_paths:
            return []

        project_root = Path(project.host_path).expanduser().resolve()
        total_bytes = 0
        contexts: list[ReadFileContext] = []

        for raw_path in requested_paths:
            relative_path = raw_path.strip()
            if not relative_path:
                raise ValidationError("file_paths must not include blank paths.")

            candidate_input = Path(relative_path)
            if candidate_input.is_absolute():
                raise ValidationError("file_paths must be relative to the project root.")
            if candidate_input.suffix.lower() not in SAFE_TEXT_EXTENSIONS:
                raise ValidationError(f"file extension is not allowed for Ask: {relative_path}")

            candidate = (project_root / candidate_input).resolve()
            try:
                candidate.relative_to(project_root)
            except ValueError as exc:
                raise ValidationError(f"file_path is outside project root: {relative_path}") from exc

            if not candidate.is_file():
                raise ValidationError(f"file_path does not exist: {relative_path}")

            raw_bytes = candidate.read_bytes()
            remaining_bytes = self.settings.ask_context_max_bytes - total_bytes
            if remaining_bytes <= 0:
                break

            if len(raw_bytes) > remaining_bytes:
                raw_bytes = raw_bytes[:remaining_bytes]

            total_bytes += len(raw_bytes)
            contexts.append(ReadFileContext(relative_path=relative_path, content=raw_bytes.decode("utf-8", errors="replace")))

        if not contexts:
            raise ValidationError("Ask context is empty after applying size limits.")

        return contexts

    async def _resolve_ask_provider(
        self,
        *,
        model: str,
        prompt: str,
        file_contexts: list[ReadFileContext],
    ) -> AskProviderResult:
        base_url = (self.settings.omniroute_base_url or "").strip()
        api_key = (self.settings.omniroute_api_key or "").strip()
        if not base_url or not api_key:
            return AskProviderResult(answer="Ask provider is not configured.", provider=None)

        answer = await self._call_ask_provider(model=model, prompt=prompt, file_contexts=file_contexts)
        return AskProviderResult(answer=answer, provider="omniroute")

    async def _call_ask_provider(self, *, model: str, prompt: str, file_contexts: list[ReadFileContext]) -> str:
        base_url = (self.settings.omniroute_base_url or "").rstrip("/")
        api_key = self.settings.omniroute_api_key or ""

        context = "\n\n".join(f"--- {item.relative_path} ---\n{item.content}" for item in file_contexts)
        user_content = f"User request:\n{prompt}"
        if context:
            user_content = f"{user_content}\n\nProject context:\n{context}"

        payload = {
            "model": model,
            "messages": [
                {
                    "role": "system",
                    "content": (
                        "You are ForgeDesk Ask / Read-only. Answer using only the provided project context. "
                        "Do not execute commands, edit files, create commits, push branches, or claim that files were changed."
                    ),
                },
                {
                    "role": "user",
                    "content": user_content,
                },
            ],
            "temperature": 0.2,
        }

        try:
            async with httpx.AsyncClient(timeout=60) as client:
                response = await client.post(
                    f"{base_url}/chat/completions",
                    headers={"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"},
                    json=payload,
                )
                response.raise_for_status()
        except httpx.HTTPError as exc:
            raise ExternalServiceError(f"Ask provider request failed: {exc}") from exc

        try:
            response_payload = response.json()
            first_choice = response_payload.get("choices", [])[0]
            content = first_choice.get("message", {}).get("content")
        except (IndexError, ValueError, AttributeError) as exc:
            raise ExternalServiceError("Ask provider returned an invalid response.") from exc

        if not isinstance(content, str) or not content.strip():
            raise ExternalServiceError("Ask provider returned an empty response.")
        return content
