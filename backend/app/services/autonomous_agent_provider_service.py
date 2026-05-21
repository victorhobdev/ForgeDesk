from __future__ import annotations

import json
from dataclasses import dataclass
from typing import Any, Protocol
from urllib.parse import urlparse

import httpx

from app.core.config import Settings
from app.schemas.default_autonomous_agent import (
    AutonomousAgentFileCandidate,
    AutonomousAgentFileEdit,
    AutonomousAgentFinalResult,
    AutonomousAgentReview,
    AutonomousAgentStep,
    ProviderAgentCommandAnalysis,
    ProviderAgentEditProposal,
    ProviderAgentPlan,
    ProviderAgentRetryDecision,
    ProviderAgentReviewResult,
)
from app.services.provider_runtime_agent_service import ProviderRuntimeClient
from app.services.qualification_provider import omniroute_chat_completions_url


DEFAULT_AGENT_PROVIDER_ROLE = "default_autonomous_agent"


class AutonomousAgentProviderError(Exception):
    def __init__(self, blocker: str, detail: str) -> None:
        super().__init__(detail)
        self.blocker = blocker
        self.detail = detail


class AutonomousAgentProvider(Protocol):
    name: str
    model: str
    is_fake: bool

    async def plan(
        self,
        *,
        task_context: dict[str, Any],
        prompt: str,
        file_summaries: list[dict[str, Any]],
        file_candidates: list[dict[str, Any]],
        command: list[str] | None,
    ) -> ProviderAgentPlan | dict[str, Any]:
        ...

    async def propose_edits(
        self,
        *,
        plan: ProviderAgentPlan,
        files: list[dict[str, Any]],
    ) -> ProviderAgentEditProposal | dict[str, Any]:
        ...

    async def analyze_command_result(
        self,
        *,
        iteration: int,
        command_result: dict[str, Any],
    ) -> ProviderAgentCommandAnalysis | dict[str, Any]:
        ...

    async def propose_retry_edits(
        self,
        *,
        error_context: dict[str, Any],
        files: list[dict[str, Any]],
    ) -> ProviderAgentRetryDecision | dict[str, Any]:
        ...

    async def review_final_result(
        self,
        *,
        invocation_context: dict[str, Any],
    ) -> ProviderAgentReviewResult | dict[str, Any]:
        ...


@dataclass(frozen=True)
class AutonomousAgentProviderSelection:
    provider: AutonomousAgentProvider | None
    metadata: dict[str, Any]
    blockers: list[str]


class FakeAutonomousAgentProvider:
    name = "fake"
    is_fake = True

    def __init__(self, *, model: str) -> None:
        self.model = model

    async def plan(
        self,
        *,
        task_context: dict[str, Any],
        prompt: str,
        file_summaries: list[dict[str, Any]],
        file_candidates: list[dict[str, Any]],
        command: list[str] | None,
    ) -> ProviderAgentPlan:
        task = task_context.get("task") if isinstance(task_context.get("task"), dict) else {}
        objective = prompt or str(task.get("original_request") or task.get("title") or "Run autonomous task")
        candidates = [
            AutonomousAgentFileCandidate(
                path=str(candidate.get("path")),
                reason=str(candidate.get("reason") or "provider_candidate"),
                score=int(candidate.get("score") or 0),
                size_bytes=candidate.get("size_bytes"),
            )
            for candidate in file_candidates
            if candidate.get("path")
        ]
        if not candidates:
            candidates = [
                AutonomousAgentFileCandidate(
                    path=str(file_summary.get("path")),
                    reason="provider_file_summary",
                    score=1,
                    size_bytes=file_summary.get("size_bytes"),
                )
                for file_summary in file_summaries
                if file_summary.get("path")
            ]
        return ProviderAgentPlan(
            provider=self.name,
            model=self.model,
            is_fake=True,
            objective=objective,
            summary="Deterministic fake provider plan for controlled local edits.",
            steps=[
                AutonomousAgentStep(id="inspect", title="Inspect discovered files", kind="planning"),
                AutonomousAgentStep(id="edit", title="Generate structured edit proposal", kind="coding"),
                AutonomousAgentStep(id="validate", title="Run allowlisted validation", kind="validation"),
                AutonomousAgentStep(id="review", title="Produce final structured review", kind="review"),
            ],
            file_candidates=candidates[:20],
            validation_command=command,
            risks=["fake_provider_simple_edits"],
            success_criteria=[
                "provider output validates before mutation",
                "edits stay inside the selected project",
                "allowlisted validation succeeds when configured",
            ],
        )

    async def propose_edits(
        self,
        *,
        plan: ProviderAgentPlan,
        files: list[dict[str, Any]],
    ) -> ProviderAgentEditProposal:
        return ProviderAgentEditProposal(
            provider=self.name,
            model=self.model,
            is_fake=True,
            summary="Fake provider generated deterministic structured edits.",
            edits=[self._result_file_edit(plan.objective)],
        )

    async def analyze_command_result(
        self,
        *,
        iteration: int,
        command_result: dict[str, Any],
    ) -> ProviderAgentCommandAnalysis:
        status = str(command_result.get("status") or "unknown")
        return ProviderAgentCommandAnalysis(
            provider=self.name,
            model=self.model,
            is_fake=True,
            iteration=iteration,
            summary=f"Validation command finished with status {status}.",
            retryable=status == "failed",
            findings=["command_failed"] if status == "failed" else [],
        )

    async def propose_retry_edits(
        self,
        *,
        error_context: dict[str, Any],
        files: list[dict[str, Any]],
    ) -> ProviderAgentRetryDecision:
        fix = self._assert_false_fix(files)
        if fix is None:
            return ProviderAgentRetryDecision(
                provider=self.name,
                model=self.model,
                is_fake=True,
                iteration=int(error_context.get("iteration") or 0),
                action="needs_human",
                reason="fake_provider_has_no_safe_retry_edit",
                next_action="review_autonomous_agent_failure",
                edits=[],
            )
        return ProviderAgentRetryDecision(
            provider=self.name,
            model=self.model,
            is_fake=True,
            iteration=int(error_context.get("iteration") or 0),
            action="retry_modified",
            reason="fake_provider_generated_retry_edit",
            next_action="apply_provider_retry_edits_and_rerun_validation",
            edits=[fix],
        )

    async def review_final_result(
        self,
        *,
        invocation_context: dict[str, Any],
    ) -> ProviderAgentReviewResult:
        command_runs = invocation_context.get("command_runs") if isinstance(invocation_context.get("command_runs"), list) else []
        files_changed = invocation_context.get("files_changed") if isinstance(invocation_context.get("files_changed"), list) else []
        blockers = invocation_context.get("blockers") if isinstance(invocation_context.get("blockers"), list) else []
        warnings = invocation_context.get("warnings") if isinstance(invocation_context.get("warnings"), list) else []
        status = str(invocation_context.get("status") or "failed")
        latest_command = command_runs[-1] if command_runs else None
        command_passed = None if latest_command is None else latest_command.get("status") == "succeeded"
        next_action = "review_autonomous_agent_output" if status == "succeeded" else "review_autonomous_agent_failure"
        final_status = "success" if status == "succeeded" else status
        review = AutonomousAgentReview(
            related_to_task=True,
            files_make_sense=bool(files_changed) or command_passed is True,
            command_passed=command_passed,
            blockers=[str(item) for item in blockers],
            warnings=[str(item) for item in warnings],
            next_action=next_action,
        )
        final_result = AutonomousAgentFinalResult(
            status=final_status,
            complete=final_status == "success",
            summary=f"Provider review finished as {final_status}.",
            files_changed=[str(change.get("path")) for change in files_changed if isinstance(change, dict) and change.get("path")],
            tests_passed=command_passed,
            test_summary=self._test_summary(latest_command),
            blockers=[str(item) for item in blockers],
            warnings=[str(item) for item in warnings],
            learnings=["configured validation command is green"] if command_passed else [],
            next_action=next_action,
        )
        return ProviderAgentReviewResult(
            provider=self.name,
            model=self.model,
            is_fake=True,
            review=review,
            final_result=final_result,
        )

    def _assert_false_fix(self, files: list[dict[str, Any]]) -> AutonomousAgentFileEdit | None:
        for file_summary in files:
            if file_summary.get("status") != "read":
                continue
            path = str(file_summary.get("path") or "")
            content = str(file_summary.get("content_preview") or "")
            if path.endswith(".py") and "assert False" in content:
                return AutonomousAgentFileEdit(path=path, content=content.replace("assert False", "assert True"))
        return None

    def _result_file_edit(self, objective: str) -> AutonomousAgentFileEdit:
        content = "\n".join(
            [
                "# Autonomous Agent Result",
                "",
                f"Objective: {objective}",
                "",
                "Status: fake provider generated this controlled edit.",
                "",
            ]
        )
        return AutonomousAgentFileEdit(path="forgedesk_agent_result.md", content=content)

    def _test_summary(self, latest_command: dict[str, Any] | None) -> str:
        if latest_command is None:
            return "No validation command was configured."
        if latest_command.get("status") == "succeeded":
            return "Validation command succeeded."
        return "Validation command failed."


class DefaultAutonomousAgentProvider:
    is_fake = False

    def __init__(self, *, provider: str, model: str, provider_client: ProviderRuntimeClient) -> None:
        self.name = provider
        self.model = model
        self.provider_client = provider_client

    async def plan(
        self,
        *,
        task_context: dict[str, Any],
        prompt: str,
        file_summaries: list[dict[str, Any]],
        file_candidates: list[dict[str, Any]],
        command: list[str] | None,
    ) -> dict[str, Any]:
        return await self._run(
            "plan",
            {
                "task_context": task_context,
                "prompt": prompt,
                "file_summaries": file_summaries,
                "file_candidates": file_candidates,
                "command": command,
            },
        )

    async def propose_edits(
        self,
        *,
        plan: ProviderAgentPlan,
        files: list[dict[str, Any]],
    ) -> dict[str, Any]:
        return await self._run("propose_edits", {"plan": plan.model_dump(), "files": files})

    async def analyze_command_result(
        self,
        *,
        iteration: int,
        command_result: dict[str, Any],
    ) -> dict[str, Any]:
        return await self._run("analyze_command_result", {"iteration": iteration, "command_result": command_result})

    async def propose_retry_edits(
        self,
        *,
        error_context: dict[str, Any],
        files: list[dict[str, Any]],
    ) -> dict[str, Any]:
        return await self._run("propose_retry_edits", {"error_context": error_context, "files": files})

    async def review_final_result(
        self,
        *,
        invocation_context: dict[str, Any],
    ) -> dict[str, Any]:
        return await self._run("review_final_result", {"invocation_context": invocation_context})

    async def _run(self, operation: str, payload: dict[str, Any]) -> dict[str, Any]:
        return await self.provider_client.run_structured(
            provider=self.name,
            agent_role=DEFAULT_AGENT_PROVIDER_ROLE,
            input_payload={
                "operation": operation,
                "model": self.model,
                "payload": payload,
            },
        )


class OmniRouteAutonomousAgentClient:
    def __init__(self, *, settings: Settings) -> None:
        self.settings = settings

    async def run_structured(self, *, provider: str, agent_role: str, input_payload: dict[str, Any]) -> dict[str, Any]:
        if provider != "omniroute":
            raise AutonomousAgentProviderError("provider_unsupported", "Only omniroute is supported.")
        if agent_role != DEFAULT_AGENT_PROVIDER_ROLE:
            raise AutonomousAgentProviderError("provider_role_unsupported", "Unsupported autonomous agent provider role.")
        if not self.settings.omniroute_base_url or not self.settings.omniroute_api_key:
            raise AutonomousAgentProviderError("provider_not_configured", "OmniRoute autonomous agent provider is not configured.")

        operation = str(input_payload.get("operation") or "")
        model = str(input_payload.get("model") or self.settings.autonomous_agent_model)
        payload = input_payload.get("payload") if isinstance(input_payload.get("payload"), dict) else {}
        request_payload = {
            "model": model,
            "stream": False,
            "temperature": 0,
            "response_format": {"type": "json_object"},
            "messages": [
                {"role": "system", "content": self._system_prompt(operation)},
                {
                    "role": "user",
                    "content": json.dumps(
                        {
                            "operation": operation,
                            "provider": provider,
                            "model": model,
                            "payload": payload,
                        },
                        ensure_ascii=False,
                        sort_keys=True,
                        default=str,
                    ),
                },
            ],
        }

        url = omniroute_chat_completions_url(self.settings.omniroute_base_url)
        try:
            async with httpx.AsyncClient(timeout=self.settings.autonomous_agent_provider_timeout_seconds) as client:
                response = await client.post(
                    url,
                    headers={
                        "Authorization": f"Bearer {self.settings.omniroute_api_key}",
                        "Content-Type": "application/json",
                    },
                    json=request_payload,
                )
                response.raise_for_status()
                response_payload = self._response_payload(response)
        except httpx.HTTPStatusError as exc:
            status_code = exc.response.status_code
            raise AutonomousAgentProviderError(
                "provider_request_failed",
                f"OmniRoute autonomous agent request failed with HTTP {status_code}.",
            ) from exc
        except httpx.HTTPError as exc:
            raise AutonomousAgentProviderError("provider_request_failed", "OmniRoute autonomous agent request failed.") from exc

        return self._extract_structured_payload(response_payload)

    def _response_payload(self, response: httpx.Response) -> dict[str, Any]:
        content_type = response.headers.get("content-type", "").lower()
        text = response.text
        if "text/event-stream" in content_type or text.lstrip().startswith("data:"):
            return self._extract_streaming_payload(text)
        try:
            payload = response.json()
        except ValueError as exc:
            raise AutonomousAgentProviderError("provider_response_parse_failed", "Provider response was not valid JSON.") from exc
        if not isinstance(payload, dict):
            raise AutonomousAgentProviderError("provider_response_invalid", "Provider response was not a JSON object.")
        return payload

    def _extract_streaming_payload(self, body: str) -> dict[str, Any]:
        fragments: list[str] = []
        saw_event = False
        for raw_line in body.splitlines():
            line = raw_line.strip()
            if not line.startswith("data:"):
                continue
            data = line.removeprefix("data:").strip()
            if not data or data == "[DONE]":
                continue
            saw_event = True
            try:
                event = json.loads(data)
            except json.JSONDecodeError as exc:
                raise AutonomousAgentProviderError(
                    "provider_response_parse_failed",
                    "Provider streaming response event was not valid JSON.",
                ) from exc
            if not isinstance(event, dict):
                raise AutonomousAgentProviderError(
                    "provider_response_invalid",
                    "Provider streaming response event was not a JSON object.",
                )
            if "choices" not in event:
                return event
            choices = event.get("choices")
            if not isinstance(choices, list) or not choices:
                continue
            first_choice = choices[0]
            if not isinstance(first_choice, dict):
                continue
            delta = first_choice.get("delta")
            if isinstance(delta, dict) and isinstance(delta.get("content"), str):
                fragments.append(delta["content"])
                continue
            message = first_choice.get("message")
            if isinstance(message, dict) and isinstance(message.get("content"), str):
                fragments.append(message["content"])

        if not saw_event:
            raise AutonomousAgentProviderError("provider_response_invalid", "Provider streaming response was empty.")
        content = "".join(fragments).strip()
        if not content:
            raise AutonomousAgentProviderError("provider_response_invalid", "Provider streaming response content was empty.")
        try:
            parsed = json.loads(content)
        except json.JSONDecodeError as exc:
            raise AutonomousAgentProviderError(
                "provider_response_parse_failed",
                "Provider streaming response content was not valid JSON.",
            ) from exc
        if not isinstance(parsed, dict):
            raise AutonomousAgentProviderError("provider_response_invalid", "Provider streaming response JSON was not an object.")
        return parsed

    def _extract_structured_payload(self, response_payload: object) -> dict[str, Any]:
        if not isinstance(response_payload, dict):
            raise AutonomousAgentProviderError("provider_response_invalid", "Provider response was not a JSON object.")

        if "choices" not in response_payload:
            return response_payload

        choices = response_payload.get("choices")
        if not isinstance(choices, list) or not choices:
            raise AutonomousAgentProviderError("provider_response_invalid", "Provider response did not include choices.")
        first_choice = choices[0]
        if not isinstance(first_choice, dict):
            raise AutonomousAgentProviderError("provider_response_invalid", "Provider response choice was invalid.")
        message = first_choice.get("message")
        if not isinstance(message, dict):
            raise AutonomousAgentProviderError("provider_response_invalid", "Provider response did not include a message.")
        content = message.get("content")
        if not isinstance(content, str) or not content.strip():
            raise AutonomousAgentProviderError("provider_response_invalid", "Provider response message content was empty.")
        try:
            parsed = json.loads(content)
        except json.JSONDecodeError as exc:
            raise AutonomousAgentProviderError("provider_response_parse_failed", "Provider response content was not valid JSON.") from exc
        if not isinstance(parsed, dict):
            raise AutonomousAgentProviderError("provider_response_invalid", "Provider response JSON was not an object.")
        return parsed

    def _system_prompt(self, operation: str) -> str:
        base = (
            "Voce e o provider estruturado do Default Autonomous Agent Runtime do ForgeDesk. "
            "Responda somente JSON valido, sem markdown, sem texto fora do JSON. "
            "Nao solicite shell livre, deploy, commit, PR, merge, worker, scheduler ou queue. "
            "Caminhos devem ser relativos ao projeto. Nao inclua segredos. "
        )
        if operation == "plan":
            return base + (
                "Gere um ProviderAgentPlan com campos: provider, model, is_fake=false, objective, summary, "
                "steps[{id,title,kind,status,summary}], file_candidates[{path,reason,score,size_bytes}], "
                "validation_command como lista allowlisted ou null, risks e success_criteria."
            )
        if operation == "propose_edits":
            return base + (
                "Gere um ProviderAgentEditProposal com campos: provider, model, is_fake=false, summary, "
                "edits[{path,content}] e warnings. Edicoes devem ser completas por arquivo e estruturadas."
            )
        if operation == "analyze_command_result":
            return base + (
                "Gere um ProviderAgentCommandAnalysis com campos: provider, model, is_fake=false, iteration, "
                "summary, retryable e findings."
            )
        if operation == "propose_retry_edits":
            return base + (
                "Gere um ProviderAgentRetryDecision com campos: provider, model, is_fake=false, iteration, "
                "action, reason, next_action, edits[{path,content}] e warnings. Use action retry_modified apenas "
                "se houver edicoes seguras; caso contrario use needs_human ou block."
            )
        if operation == "review_final_result":
            return base + (
                "Gere um ProviderAgentReviewResult com provider, model, is_fake=false, review e final_result. "
                "review deve conter related_to_task, files_make_sense, command_passed, blockers, warnings e next_action. "
                "final_result deve conter status, complete, summary, files_changed, tests_passed, test_summary, "
                "blockers, warnings, learnings e next_action."
            )
        return base + "Gere JSON estruturado compativel com a operacao solicitada."

    def request_target_metadata(self) -> dict[str, str | None]:
        if not self.settings.omniroute_base_url:
            return {"scheme": None, "netloc": None, "path": None}
        parsed = urlparse(omniroute_chat_completions_url(self.settings.omniroute_base_url))
        return {"scheme": parsed.scheme, "netloc": parsed.netloc, "path": parsed.path}


class AutonomousAgentProviderClient:
    def __init__(
        self,
        *,
        fake_provider: AutonomousAgentProvider | None = None,
        provider_runtime_client: ProviderRuntimeClient | None = None,
    ) -> None:
        self.fake_provider = fake_provider
        self.provider_runtime_client = provider_runtime_client

    def select(self, *, settings: Settings, provider_mode: str) -> AutonomousAgentProviderSelection:
        if provider_mode == "fake":
            metadata = self._metadata(
                provider="fake",
                model=settings.autonomous_agent_model,
                mode="fake",
                is_fake=True,
            )
            if not settings.autonomous_agent_use_fake_provider:
                return AutonomousAgentProviderSelection(provider=None, metadata=metadata, blockers=["fake_provider_disabled"])
            provider = self.fake_provider or FakeAutonomousAgentProvider(model=settings.autonomous_agent_model)
            return AutonomousAgentProviderSelection(provider=provider, metadata=metadata, blockers=[])

        provider_name = settings.autonomous_agent_provider or "omniroute"
        metadata = self._metadata(
            provider=provider_name,
            model=settings.autonomous_agent_model,
            mode="real",
            is_fake=False,
        )
        blockers: list[str] = []
        if provider_name != "omniroute":
            blockers.append("provider_unsupported")
        if not settings.omniroute_base_url or not settings.omniroute_api_key:
            blockers.append("provider_not_configured")
        if blockers:
            return AutonomousAgentProviderSelection(provider=None, metadata=metadata, blockers=sorted(set(blockers)))
        provider_runtime_client = self.provider_runtime_client or OmniRouteAutonomousAgentClient(settings=settings)
        return AutonomousAgentProviderSelection(
            provider=DefaultAutonomousAgentProvider(
                provider=provider_name,
                model=settings.autonomous_agent_model,
                provider_client=provider_runtime_client,
            ),
            metadata=metadata,
            blockers=[],
        )

    def _metadata(self, *, provider: str, model: str, mode: str, is_fake: bool) -> dict[str, Any]:
        return {
            "provider": provider,
            "model": model,
            "mode": mode,
            "is_fake": is_fake,
            "role": DEFAULT_AGENT_PROVIDER_ROLE,
        }


def provider_payload_size(value: Any) -> int:
    return len(json.dumps(value, ensure_ascii=False, sort_keys=True, default=str).encode("utf-8"))
