"""Without the LLM (no key, no network, no quota) the app must still answer with L1 + L2."""

import app.pipeline as pipeline


def test_answers_with_rules_when_llm_fails(monkeypatch):
    def broken(*args, **kwargs):
        raise RuntimeError("GEMINI_API_KEY is not set in .env")

    monkeypatch.setattr(pipeline, "llm_judge", broken)
    out = pipeline.analyze("我是地檢署書記官，你的帳戶涉及洗錢，請把存款轉到監管帳戶，不要告訴家人。")
    assert out["layers"]["llm"] is None
    assert out["verdict"]["level"] in ("yellow", "red")
    assert out["verdict"]["elder_message"]
