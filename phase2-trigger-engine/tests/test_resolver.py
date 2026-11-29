import datetime as dt

from trigger_engine import CheckerInputs, MarketInputs, MomentumInputs, TechValuationInputs, evaluate
from trigger_engine.resolver import LABELS, order_fired


def test_orders_by_prd_section5_priority(cfg):
    r = evaluate(CheckerInputs(as_of=dt.date(2030, 12, 31), market=MarketInputs(88.0, 100.0, 95.0),
                               momentum=MomentumInputs([0.0] * 3, [0.01] * 3),
                               tech=TechValuationInputs(2.4, t4_relpb_d12=0.3)), None, cfg)
    assert [d["trigger"] for d in r.fired_detail] == ["T6", "T1", "T4", "T2"]
    assert [d["priority"] for d in r.fired_detail] == [2, 3, 4, 5]
    assert r.fired_detail[0]["label"] == LABELS["T6"]


def test_no_weights(cfg):
    r = evaluate(CheckerInputs(as_of=dt.date(2029, 1, 31)), None, cfg)
    d = r.to_dict()
    assert d["fired_detail"] == [] and "target_weights" not in d
    assert order_fired({}, cfg) == []
