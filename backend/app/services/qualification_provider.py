from __future__ import annotations

import json
import logging
from typing import Literal
from urllib.parse import urlparse

import httpx
from pydantic import BaseModel, Field, ValidationError as PydanticValidationError

from app.core.config import get_settings
from app.models.task import Task


QualificationDecisionValue = Literal["continue", "ask_user", "needs_human", "blocked"]


class QualificationProviderError(Exception):
    pass


logger = logging.getLogger(__name__)


class QualificationProviderDecision(BaseModel):
    decision: QualificationDecisionValue
    reason: str = ""
    questions: list[str] = Field(default_factory=list)
    evidence: str = ""
    confidence: float = Field(default=0.0, ge=0.0, le=1.0)


class OmniRouteQualificationClient:
    async def qualify(self, task: Task) -> QualificationProviderDecision:
        settings = get_settings()
        if not settings.omniroute_base_url or not settings.omniroute_api_key:
            raise QualificationProviderError("OmniRoute qualification provider is not configured.")

        payload = {
            "model": settings.default_qualification_model,
            "stream": False,
            "temperature": 0,
            "response_format": {"type": "json_object"},
            "messages": [
                {"role": "system", "content": QUALIFICATION_SYSTEM_PROMPT},
                {
                    "role": "user",
                    "content": (
                        "Qualifique esta Task do ForgeDesk.\n\n"
                        f"Title: {task.title}\n"
                        f"Original request: {task.original_request}"
                    ),
                },
            ],
        }

        url = self._chat_completions_url(settings.omniroute_base_url)
        self._log_request_target(url, settings.default_qualification_model)

        try:
            async with httpx.AsyncClient(timeout=30) as client:
                response = await client.post(
                    url,
                    headers={
                        "Authorization": f"Bearer {settings.omniroute_api_key}",
                        "Content-Type": "application/json",
                    },
                    json=payload,
                )
                response.raise_for_status()
                response_payload = response.json()
        except httpx.HTTPStatusError as exc:
            self._log_provider_error(url, settings.default_qualification_model, exc)
            raise QualificationProviderError(
                f"OmniRoute qualification request failed with HTTP {exc.response.status_code}."
            ) from exc
        except (httpx.HTTPError, ValueError) as exc:
            self._log_provider_error(url, settings.default_qualification_model, exc)
            raise QualificationProviderError("OmniRoute qualification request failed.") from exc

        return self._parse_response(response_payload)

    def _chat_completions_url(self, base_url: str) -> str:
        return omniroute_chat_completions_url(base_url)

    def _log_request_target(self, url: str, model: str) -> None:
        parsed = urlparse(url)
        logger.info(
            "OmniRoute qualification request target: scheme=%s netloc=%s path=%s model=%s",
            parsed.scheme,
            parsed.netloc,
            parsed.path,
            model,
        )

    def _log_provider_error(self, url: str, model: str, exc: Exception) -> None:
        parsed = urlparse(url)
        status_code = exc.response.status_code if isinstance(exc, httpx.HTTPStatusError) else None
        logger.warning(
            "OmniRoute qualification request failed: scheme=%s netloc=%s path=%s model=%s error_type=%s status_code=%s",
            parsed.scheme,
            parsed.netloc,
            parsed.path,
            model,
            exc.__class__.__name__,
            status_code,
        )

    def _parse_response(self, response_payload: object) -> QualificationProviderDecision:
        raw_decision = self._extract_decision_payload(response_payload)

        try:
            decision = QualificationProviderDecision.model_validate(raw_decision)
        except PydanticValidationError as exc:
            raise QualificationProviderError("OmniRoute returned invalid qualification JSON.") from exc

        questions = [question.strip() for question in decision.questions if question.strip()]
        reason = decision.reason.strip()
        evidence = decision.evidence.strip()

        if decision.decision == "ask_user" and not questions:
            raise QualificationProviderError("OmniRoute ask_user decision did not include questions.")
        if decision.decision == "continue" and not (reason or evidence):
            raise QualificationProviderError("OmniRoute continue decision did not include reason or evidence.")
        if decision.decision == "blocked" and not reason:
            raise QualificationProviderError("OmniRoute blocked decision did not include reason.")
        if decision.decision == "needs_human" and not (reason or questions):
            raise QualificationProviderError("OmniRoute needs_human decision did not include reason or questions.")

        return QualificationProviderDecision(
            decision=decision.decision,
            reason=reason,
            questions=questions,
            evidence=evidence,
            confidence=decision.confidence,
        )

    def _extract_decision_payload(self, response_payload: object) -> object:
        if not isinstance(response_payload, dict):
            raise QualificationProviderError("OmniRoute response was not a JSON object.")

        if "decision" in response_payload:
            return response_payload

        choices = response_payload.get("choices")
        if not isinstance(choices, list) or not choices:
            raise QualificationProviderError("OmniRoute response did not include choices.")

        first_choice = choices[0]
        if not isinstance(first_choice, dict):
            raise QualificationProviderError("OmniRoute response choice was invalid.")

        message = first_choice.get("message")
        if not isinstance(message, dict):
            raise QualificationProviderError("OmniRoute response did not include a message.")

        content = message.get("content")
        if not isinstance(content, str) or not content.strip():
            raise QualificationProviderError("OmniRoute response message content was empty.")

        try:
            return json.loads(content)
        except json.JSONDecodeError as exc:
            raise QualificationProviderError("OmniRoute response content was not valid JSON.") from exc


def omniroute_chat_completions_url(base_url: str) -> str:
    normalized = base_url.rstrip("/")
    if normalized.endswith("/chat/completions"):
        return normalized
    return f"{normalized}/chat/completions"


QUALIFICATION_SYSTEM_PROMPT = """\
Voce e o Intake/Scope Agent interno do ForgeDesk.

Sua tarefa e qualificar uma Task antes de qualquer briefing ou execucao.
Gate 1 nao valida briefing completo e nao decide se a Task esta pronta para execucao.
Gate 1 decide apenas se existe uma tarefa tecnica identificavel para iniciar ou consolidar um briefing.
Saida "continue" significa: pode ir para briefing. Nao significa briefing consolidado.
Nao aja como chat. Nao execute nada. Nao sugira comandos. Nao assuma escopo ausente.

Responda somente JSON valido neste formato:
{
  "decision": "continue | ask_user | needs_human | blocked",
  "reason": "string objetiva",
  "questions": ["pergunta 1", "pergunta 2"],
  "evidence": "string objetiva",
  "confidence": 0.0
}

Regras:
- Use "continue" quando a Task tiver acao tecnica minima clara, objeto funcional minimo claro e contexto de projeto ou modulo minimamente identificavel.
- Acoes tecnicas claras incluem adicionar, criar, corrigir, integrar, exibir, validar ou registrar algo funcionalmente identificavel.
- Nao exija no Gate 1 criterios de aceite completos, tela exata, regras de negocio completas, integracao detalhada, fluxo completo, estrategia tecnica, dados, migrations, riscos fechados ou plano de execucao. Esses pontos pertencem ao Briefing/Gate 2.
- Exemplo que deve receber "continue": "Adicionar rastreamento de pacotes dos Correios ao modulo de pedidos." A acao e adicionar rastreamento, o objeto funcional e pacotes dos Correios e o contexto minimo e modulo de pedidos.
- Use "ask_user" somente quando faltar a intencao tecnica minima, como "melhorar a tela", "ajustar isso", "arrumar o sistema", "fazer aquela mudanca" ou pedido sem objeto funcional claro.
- Verbos amplos como melhorar, ajustar, arrumar ou refazer nao sao acao tecnica minima clara quando nao dizem qual resultado funcional deve mudar.
- Use "needs_human" se houver decisao de produto sensivel, risco alto, mudanca ampla demais sem direcao minima, conflito ou ambiguidade que nao deve ser inferida.
- Use "blocked" se a solicitacao nao for uma tarefa tecnica, for mensagem de teste/meta sem trabalho real, estiver fora do escopo do ForgeDesk ou pedir acao destrutiva sem contexto.
- Para "ask_user", gere perguntas especificas para identificar a intencao minima ausente.
- Para "continue", preencha evidence com os sinais concretos encontrados.
- Mensagens de teste/meta sobre criar a propria task nao devem receber "continue".
"""
