import pytest

pytest.importorskip("sklearn")

from scam.models.early_warning import (
    TACTICS,
    alert_metrics,
    alert_threshold,
    budget_threshold,
    risk_metrics,
    score_run,
    tactic_metrics,
)

RISK = {
    0: [1.0, 0.0, 0.0, 0.0],
    1: [0.0, 1.0, 0.0, 0.0],
    2: [0.0, 0.0, 1.0, 0.0],
    3: [0.0, 0.0, 0.0, 1.0],
}


def turn(risk, predicted, tactics=(), guessed=()):
    return {
        "tactics": tactics if tactics is None else list(tactics),
        "risk": risk,
        "p_tactics": [float(t in guessed) for t in TACTICS],
        "p_risk": RISK[predicted],
    }


def conversation(is_scam, *turns, lang="vi"):
    return {"is_scam": is_scam, "lang": lang, "origin": "synthetic", "turns": list(turns)}


MONEY = ("yeu_cau_tien",)


def test_early_warning_by_hand():
    early = conversation(1, turn(0, 0), turn(2, 2), turn(3, 3, MONEY))
    on_time = conversation(1, turn(0, 0), turn(3, 3, MONEY))
    late = conversation(1, turn(3, 1, MONEY), turn(3, 3))
    missed = conversation(1, turn(3, 0, MONEY))
    no_request = conversation(1, turn(2, 2))
    normal, false_alarm = conversation(0, turn(0, 0)), conversation(0, turn(0, 0), turn(0, 2))
    m = alert_metrics([early, on_time, late, missed, no_request, normal, false_alarm], 0.5)
    assert m["recall"] == 4 / 5
    assert m["false_alarm_rate"] == 1 / 2
    assert m["scams_with_request"] == 4
    assert m["before_request"] == 1 / 4
    assert m["by_request"] == 2 / 4
    assert m["median_first_alert"] == 2  # lượt 2, 2, 2, 1


def test_forecast_warns_before_the_request():
    coming = turn(0, 0) | {"p_forecast": 0.9}
    m = alert_metrics([conversation(1, turn(0, 0), coming, turn(0, 0), turn(3, 3, MONEY))], 0.5)
    assert m["before_request"] == 1.0
    assert m["median_lead"] == 2


def test_budget_threshold_limits_false_alarms():
    def normal(p):
        return conversation(0, turn(0, 0) | {"p_forecast": p})

    rows = [normal(i / 100) for i in range(20)]  # được phép nhầm 2 trên 20
    threshold = budget_threshold(rows)
    scored = [*rows, conversation(1, turn(3, 3))]
    assert alert_metrics(scored, threshold)["false_alarm_rate"] == 2 / 20
    assert budget_threshold([normal(0.3)] * 5) > 0.3  # bằng điểm nhau thì không được nhầm cả loạt
    with pytest.raises(ValueError):
        budget_threshold([conversation(1, turn(3, 3))])


def test_unlabeled_turns_are_not_scored():
    rows = [conversation(1, turn(None, 3, None, MONEY), turn(3, 3, MONEY, MONEY))]
    assert risk_metrics(rows)["macro_f1"] == 1.0
    assert tactic_metrics(rows)["f1"]["yeu_cau_tien"] == 1.0


def test_absent_tactic_is_reported_not_averaged():
    m = tactic_metrics([conversation(1, turn(3, 3, MONEY, (*MONEY, "co_lap")))])
    assert m["support"]["co_lap"] == 0 and m["f1"]["co_lap"] == 0
    assert m["macro_f1"] == 1.0


def test_threshold_needs_both_classes():
    with pytest.raises(ValueError):
        alert_threshold([conversation(1, turn(3, 3))])


def test_languages_are_reported_separately():
    rows = [
        conversation(1, turn(3, 3, MONEY)),
        conversation(0, turn(0, 0)),
        conversation(1, turn(3, 0, MONEY), lang="en"),
        conversation(0, turn(0, 0), lang="en"),
    ]
    test = score_run(rows, rows)["test"]
    assert test["vi"]["alert"]["recall"] == 1.0
    assert set(test) == {"all", "vi", "en"}
