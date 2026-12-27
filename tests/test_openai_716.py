from unittest.mock import Mock

from src.ml.openai_provider import OpenAIProvider
from src.ml.openrouter_provider import OpenRouterProvider


def test_sdk_parameter():
    p = object.__new__(OpenAIProvider)
    p._client = Mock()
    p._get_model_id = lambda: "gpt-6.2-sol"
    p._create_chat_completion(model=p._get_model_id(), max_tokens=2000, temperature=0.3)
    p._client.chat.completions.create.assert_called_once_with(model="gpt-6.2-sol", max_completion_tokens=2000)


def test_anbieter_getrennt():
    body = dict(model="gpt-6.2-sol", max_tokens=64)
    assert OpenAIProvider._werkzeug_body_anpassen(body) == dict(model=body["model"], max_completion_tokens=64)
    assert OpenRouterProvider._werkzeug_body_anpassen(body) == body
