import pytest

from app.llm import KeyRotator, QuotaExhausted


class Quota(Exception):
    code = 429


class DailyQuota(Exception):
    code = 429

    def __str__(self):
        return "429 RESOURCE_EXHAUSTED quotaId: GenerateRequestsPerDayPerProjectPerModel-FreeTier"


def make(keys=("k1", "k2"), models=("m1", "m2", "m3"), now=None):
    clock = {"t": 0.0}
    rot = KeyRotator(list(keys), list(models), client_factory=lambda key: key, clock=lambda: clock["t"])
    return rot, clock


def test_uses_first_key_first_model():
    rot, _ = make()
    assert rot.call(lambda client, model: (client, model)) == ("k1", "m1")


def test_goes_through_all_models_of_key1_before_key2():
    rot, _ = make()
    tried = []

    def fn(client, model):
        tried.append((client, model))
        if client == "k1":
            raise Quota()
        return "ok"

    assert rot.call(fn) == "ok"
    assert tried == [("k1", "m1"), ("k1", "m2"), ("k1", "m3"), ("k2", "m1")]


def test_exhausted_slots_are_skipped_until_cooldown():
    rot, clock = make()
    seen = []

    def fn(client, model):
        seen.append((client, model))
        if (client, model) == ("k1", "m1"):
            raise Quota()
        return model

    rot.call(fn)
    seen.clear()
    assert rot.call(fn) == "m2" and seen == [("k1", "m2")]
    clock["t"] += 61  # per-minute limit is over
    seen.clear()
    rot.call(fn)
    assert seen[0] == ("k1", "m1")


def test_daily_quota_blocks_for_hours():
    rot, clock = make(keys=("k1",), models=("m1", "m2"))
    calls = []

    def fn(client, model):
        calls.append(model)
        if model == "m1":
            raise DailyQuota()
        return model

    rot.call(fn)
    clock["t"] += 3600
    calls.clear()
    rot.call(fn)
    assert calls == ["m2"]


def test_all_exhausted_raises():
    rot, _ = make(keys=("k1",), models=("m1",))

    def fn(client, model):
        raise Quota()

    with pytest.raises(QuotaExhausted):
        rot.call(fn)
    with pytest.raises(QuotaExhausted):
        rot.call(fn)


def test_other_errors_are_not_swallowed():
    rot, _ = make()

    def fn(client, model):
        raise ValueError("bad request")

    with pytest.raises(ValueError):
        rot.call(fn)




class NotFound(Exception):
    code = 404


def test_unknown_model_is_skipped():
    rot, _ = make(keys=("k1",), models=("bad", "good"))
    calls = []

    def fn(client, model):
        calls.append(model)
        if model == "bad":
            raise NotFound()
        return model

    assert rot.call(fn) == "good"
    calls.clear()
    rot.call(fn)
    assert calls == ["good"]
