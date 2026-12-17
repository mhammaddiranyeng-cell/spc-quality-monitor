from types import SimpleNamespace

from spcmon import analyze
from spcmon.advisor import MODEL, briefing, diagnose
from spcmon.simulate import simulate


def _analysis(scenario="drift", seed=5):
    sim = simulate(scenario, seed=seed)
    return analyze(sim.samples, lsl=sim.spec.lsl, usl=sim.spec.usl)


def test_offline_briefing_without_key(monkeypatch):
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    text, source = briefing(_analysis(), "Filler 2")
    assert source == "offline"
    assert "Filler 2" in text and "Likely causes" in text and "Cpk" in text


def test_drift_is_diagnosed_as_shift_or_trend():
    titles = {f.pattern.key for f in diagnose(_analysis("drift"))}
    assert titles & {"trend", "sustained", "shift"}


def test_variance_fault_is_diagnosed_as_variation():
    keys = [f.pattern.key for f in diagnose(_analysis("variance", seed=4))]
    assert "variation_up" in keys


def test_quiet_process_message():
    sim = simulate("stable", seed=3)
    an = analyze(sim.samples, rules=[1])
    an.alarms.clear()
    text, _ = briefing(an, use_llm=False)
    assert "No special-cause signals" in text


class FakeMessages:
    def __init__(self, response=None, exc=None):
        self.response, self.exc, self.calls = response, exc, []

    def create(self, **kw):
        self.calls.append(kw)
        if self.exc:
            raise self.exc
        return self.response


def _client(messages):
    return SimpleNamespace(beta=SimpleNamespace(messages=messages))


def test_claude_path_uses_sdk_and_model():
    resp = SimpleNamespace(stop_reason="end_turn",
                           content=[SimpleNamespace(type="text", text="Check valve V-12 first.")])
    msgs = FakeMessages(resp)
    text, source = briefing(_analysis(), "Filler", client=_client(msgs))
    assert source == "claude" and text == "Check valve V-12 first."
    call = msgs.calls[0]
    assert call["model"] == MODEL == "claude-opus-5-5"
    assert "Filler" in call["messages"][0]["content"]


def test_claude_failure_and_refusal_fall_back():
    text, source = briefing(_analysis(), client=_client(FakeMessages(exc=RuntimeError("down"))))
    assert source == "offline" and "Claude unavailable" in text
    refusal = SimpleNamespace(stop_reason="refusal", content=[])
    _, source = briefing(_analysis(), client=_client(FakeMessages(refusal)))
    assert source == "offline"
