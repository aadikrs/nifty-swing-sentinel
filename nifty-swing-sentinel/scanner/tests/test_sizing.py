from sentinel.sizing import estimate_costs, size_position


def test_basic_sizing_formula():
    p = size_position(10_000, 0.02, entry=100, stop=95, multiple=2.0)
    assert p.risk_per_share == 5
    assert p.shares == 40            # floor(200/5)
    assert p.target == 110           # 100 + 2*5
    assert p.capital == 4000 and p.flag is None


def test_floor_not_round():
    p = size_position(10_000, 0.02, entry=100, stop=93, multiple=2.5)  # 200/7 = 28.57
    assert p.shares == 28 and p.target == 117.5


def test_capital_cap():
    p = size_position(10_000, 0.02, entry=500, stop=499, multiple=2.0)  # risk says 200, cap says 20
    assert p.shares == 20 and p.capital <= 10_000


def test_wide_stop_flag():
    p = size_position(10_000, 0.02, entry=2000, stop=1700, multiple=2.0)  # R=300 > 200 risk budget
    assert p.shares == 0 and p.flag == "SKIP — Wide Stop"


def test_price_exceeds_pool_flag():
    p = size_position(10_000, 0.02, entry=15_000, stop=14_999, multiple=2.0)
    assert p.shares == 0 and p.flag.startswith("SKIP")


def test_invalid_stop():
    assert size_position(10_000, 0.02, 100, 100).flag.startswith("SKIP")
    assert size_position(10_000, 0.02, 100, 105).shares == 0


def test_costs_are_estimates_and_reduce_profit():
    c = estimate_costs(100, 110, 40)
    assert c["is_estimate"] and c["costs"] > 0
    assert c["net_pnl"] < c["gross_pnl"]
    loss = estimate_costs(100, 95, 40)
    assert loss["stcg_tax_20pct"] == 0
