import pytest

from recommend.contract import ContractError, RunInput
from .conftest import ALL_FIXTURES


@pytest.mark.parametrize("name", ALL_FIXTURES)
def test_fixtures_load(load, name):
    run = load(name)
    assert [t.id for t in run.triggers] == ["T1", "T2", "T3", "T4", "T5", "T6"]
    assert abs(sum(run.targets.weights.values()) - 1) < 1e-6


def test_missing_trigger_becomes_skipped_never_guessed(raw):
    d = raw("quarterly_no_signal")
    d["triggers"] = [t for t in d["triggers"] if t["trigger"] != "T4"]
    run = RunInput.from_dict(d)
    t4 = run.trigger("T4")
    assert t4.status == "skipped" and "no result" in t4.skip_reason


def test_skipped_needs_reason(raw):
    d = raw("quarterly_no_signal")
    d["triggers"][0] = {"id": "T1", "status": "skipped"}
    with pytest.raises(ContractError, match="skip_reason"):
        RunInput.from_dict(d)


def test_weights_must_sum_to_one(raw):
    d = raw("quarterly_no_signal")
    d["targets"]["weights"]["QUAL"] += 0.05
    with pytest.raises(ContractError, match="sum"):
        RunInput.from_dict(d)


def test_sleeve_name_cap(raw):
    d = raw("quarterly_no_signal")
    d["targets"]["weights"]["MSFT"] = 0.04
    d["targets"]["weights"]["QUAL"] -= 0.01
    with pytest.raises(ContractError, match="3% sleeve-name cap"):
        RunInput.from_dict(d)


def test_no_section_a_or_new_names(raw):
    d = raw("quarterly_no_signal")
    d["targets"]["weights"]["KO"] = 0.01
    d["targets"]["weights"]["QUAL"] -= 0.01
    with pytest.raises(ContractError, match="not a Section B name"):
        RunInput.from_dict(d)


def test_no_shorting_or_leverage(raw):
    d = raw("quarterly_no_signal")
    d["holdings"]["cash"] = -100
    d["holdings"]["positions"]["SPMO"]["shares"] = -5
    with pytest.raises(ContractError) as e:
        RunInput.from_dict(d)
    assert "leverage" in str(e.value) and "shorting" in str(e.value)


def test_no_transfer_before_2033(raw):
    d = raw("jan2033_t5_transfer")
    d["run_date"] = "2032-01-05"
    with pytest.raises(ContractError, match="January 2033"):
        RunInput.from_dict(d)


def test_transfer_requires_t5(raw):
    d = raw("jan2033_t5_transfer")
    for t in d["triggers"]:
        if t["trigger"] == "T5":
            t["status"], t["active"] = "not_fired", False
    with pytest.raises(ContractError, match="T5"):
        RunInput.from_dict(d)


def test_accepts_objects_with_attributes(raw):
    """Phase 2/3 can hand over their own dataclasses instead of dicts."""
    from types import SimpleNamespace as NS
    d = raw("quarterly_no_signal")
    d["triggers"] = [NS(**t) for t in d["triggers"]]
    d["targets"] = NS(**d["targets"])
    assert RunInput.from_dict(d).trigger("T1").status == "not_fired"
