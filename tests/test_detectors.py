from unittest.mock import Mock, patch
import pytest
from detection.detectors import (AnomalyDetector, RuleBasedDetector,
                                 IsolationForestDetector, AnomalyChecker)


# ----- Strategy 1: fixed rules -----

@pytest.mark.parametrize("amount, expected_risk", [
    (0.50, "Medium"),      # micro-transaction, often a card test
    (500, "Normal"),
    (60000, "High"),       # above the large-amount limit
])
def test_rule_based_detector(amount, expected_risk):
    score, risk, reason = RuleBasedDetector().score(amount, sender_account=1)
    assert risk == expected_risk


# ----- Strategy 2: Isolation Forest (trained model mocked out) -----

def test_isolation_forest_detector_delegates_to_model():
    with patch("detection.detectors.ai_model.score_transaction",
               return_value=(0.9, "High", "Abnormal behaviour")) as model:
        result = IsolationForestDetector().score(80000, sender_account=3)
    model.assert_called_once_with(80000, 3, None)
    assert result == (0.9, "High", "Abnormal behaviour")


def test_both_strategies_share_one_interface():
    assert issubclass(RuleBasedDetector, AnomalyDetector)
    assert issubclass(IsolationForestDetector, AnomalyDetector)


# ----- AnomalyChecker: an observer that uses any strategy -----

def transfer_event(amount):
    return {"transaction_id": 7, "type": "Transfer", "sender": 1,
            "receiver": 2, "amount": amount}


def test_checker_reports_flagged_transaction():
    detector = Mock(spec=AnomalyDetector)
    detector.score.return_value = (0.95, "High", "test reason")
    on_flag = Mock()

    AnomalyChecker(detector, on_flag).on_transaction(transfer_event(90000))

    on_flag.assert_called_once_with(transfer_event(90000), 0.95, "High",
                                    "test reason")


def test_checker_ignores_normal_transaction():
    detector = Mock(spec=AnomalyDetector)
    detector.score.return_value = (0.0, "Normal", "ok")
    on_flag = Mock()

    AnomalyChecker(detector, on_flag).on_transaction(transfer_event(100))

    on_flag.assert_not_called()


def test_swapping_strategy_needs_no_change_to_checker():
    on_flag = Mock()
    checker = AnomalyChecker(RuleBasedDetector(), on_flag)
    checker.on_transaction(transfer_event(60000))
    assert on_flag.call_count == 1
