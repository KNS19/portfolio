from types import SimpleNamespace

from app.ratelimit import RateLimiter, client_ip


def test_per_ip_limit():
    t = [0.0]
    rl = RateLimiter(2, 100, clock=lambda: t[0])
    assert rl.check("a") is None and rl.check("a") is None
    assert rl.check("a") == "ip"
    assert rl.check("b") is None
    t[0] = 3601
    assert rl.check("a") is None


def test_global_limit():
    rl = RateLimiter(10, 2, clock=lambda: 0.0)
    rl.check("a")
    rl.check("b")
    assert rl.check("c") == "global"


def test_client_ip_proxy():
    req = SimpleNamespace(headers={"x-forwarded-for": "1.2.3.4, 10.0.0.1"}, client=SimpleNamespace(host="10.0.0.1"))
    assert client_ip(req, True) == "10.0.0.1"  # right-most = added by our proxy; left-most is client-controlled
    assert client_ip(req, False) == "10.0.0.1"
