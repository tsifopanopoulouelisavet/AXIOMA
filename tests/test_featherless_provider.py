"""Additional Featherless adapter checks; all requests are mocked, no credits used."""
import json
from src.live_provider import create_model_call

class FakeHTTP:
    def __enter__(self): return self
    def __exit__(self, *args): return False
    def read(self, size=-1):
        return json.dumps({"choices": [{"message": {"content": '{"ok": true}'}}]}).encode()


def test_featherless_request_endpoint_and_payload():
    sent = {}
    def fake_open(req, timeout):
        sent["url"] = req.full_url
        sent["authorization"] = req.headers["Authorization"]
        sent["payload"] = json.loads(req.data)
        return FakeHTTP()
    call = create_model_call(api_key="fake", model="Qwen/Qwen2.5-7B-Instruct",
                             base_url="https://api.featherless.ai/v1", opener=fake_open)
    assert call({"journey": "breach_notice"}) == '{"ok": true}'
    assert sent["url"] == "https://api.featherless.ai/v1/chat/completions"
    assert sent["authorization"] == "Bearer fake"
    assert sent["payload"]["model"] == "Qwen/Qwen2.5-7B-Instruct"
    assert sent["payload"]["temperature"] == 0
    assert sent["payload"]["max_tokens"] == 700
    assert "response_format" not in sent["payload"]


def test_featherless_prompt_requires_json():
    recorded = {}
    def fake_open(req, timeout):
        recorded["payload"] = json.loads(req.data)
        return FakeHTTP()
    call = create_model_call(api_key="fake", model="example", base_url="https://api.featherless.ai/v1",
                             opener=fake_open)
    call({"journey": "breach_notice"})
    assert "JSON" in recorded["payload"]["messages"][0]["content"]
