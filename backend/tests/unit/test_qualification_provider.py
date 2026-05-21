import pytest

from app.services.qualification_provider import OmniRouteQualificationClient, QualificationProviderError


def test_omniroute_provider_parses_structured_qualification_json() -> None:
    client = OmniRouteQualificationClient()

    decision = client._parse_response(
        {
            "choices": [
                {
                    "message": {
                        "content": (
                            '{"decision":"ask_user","reason":"Falta escopo.",'
                            '"questions":["Qual tela deve mudar?"],"evidence":"","confidence":0.7}'
                        )
                    }
                }
            ]
        }
    )

    assert decision.decision == "ask_user"
    assert decision.questions == ["Qual tela deve mudar?"]
    assert decision.confidence == 0.7


def test_omniroute_provider_rejects_invalid_decision_json() -> None:
    client = OmniRouteQualificationClient()

    with pytest.raises(QualificationProviderError):
        client._parse_response(
            {
                "choices": [
                    {
                        "message": {
                            "content": '{"decision":"execute","reason":"Nope","questions":[],"evidence":"","confidence":0.9}'
                        }
                    }
                ]
            }
        )


def test_omniroute_provider_rejects_ask_user_without_questions() -> None:
    client = OmniRouteQualificationClient()

    with pytest.raises(QualificationProviderError):
        client._parse_response(
            {
                "decision": "ask_user",
                "reason": "Falta escopo.",
                "questions": [],
                "evidence": "",
                "confidence": 0.6,
            }
        )


def test_omniroute_provider_builds_chat_completions_url() -> None:
    client = OmniRouteQualificationClient()

    assert client._chat_completions_url("https://omniroute.example/v1") == (
        "https://omniroute.example/v1/chat/completions"
    )
    assert client._chat_completions_url("https://omniroute.example/v1/chat/completions") == (
        "https://omniroute.example/v1/chat/completions"
    )
