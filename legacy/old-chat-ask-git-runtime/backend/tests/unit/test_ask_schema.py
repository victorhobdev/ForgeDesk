from datetime import datetime, timezone
from uuid import uuid4

from app.schemas.ask import AskResponse
from app.schemas.common import MessageRole
from app.schemas.message import MessageResponse


def build_message(*, role: MessageRole, content: str) -> MessageResponse:
    return MessageResponse(
        id=uuid4(),
        chat_id=uuid4(),
        role=role,
        content=content,
        metadata_json={"mode": "ask"},
        created_at=datetime(2026, 5, 13, tzinfo=timezone.utc),
    )


def test_ask_response_serializes_configured_provider_shape() -> None:
    response = AskResponse(
        user_message=build_message(role=MessageRole.USER, content="What does this repo do?"),
        assistant_message=build_message(role=MessageRole.ASSISTANT, content="It provides a local operator console."),
        provider="omniroute",
        used_context_files=["README.md"],
    )

    payload = response.model_dump(mode="json")

    assert payload["provider"] == "omniroute"
    assert payload["used_context_files"] == ["README.md"]
    assert payload["user_message"]["role"] == "user"
    assert payload["assistant_message"]["role"] == "assistant"
    assert "model" not in payload
    assert "file_paths" not in payload


def test_ask_response_serializes_provider_null_prompt_only_shape() -> None:
    response = AskResponse(
        user_message=build_message(role=MessageRole.USER, content="Can you answer without context files?"),
        assistant_message=build_message(role=MessageRole.ASSISTANT, content="Ask provider is not configured."),
        provider=None,
        used_context_files=[],
    )

    payload = response.model_dump(mode="json")

    assert payload["provider"] is None
    assert payload["used_context_files"] == []
    assert payload["assistant_message"]["content"] == "Ask provider is not configured."
    assert set(payload) == {"user_message", "assistant_message", "provider", "used_context_files"}
