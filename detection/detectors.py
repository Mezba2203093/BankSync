"""Strategy pattern for anomaly detection.

Every detector has the same method, score(amount, sender_account, timestamp)
-> (score, risk_level, reason). Code that needs a detector (AnomalyChecker)
works with any of them, so methods can be swapped or compared freely.
"""
from abc import ABC, abstractmethod

import ai_model


class AnomalyDetector(ABC):
    @abstractmethod
    def score(self, amount, sender_account, timestamp=None):
        """Return (score 0-1, 'Normal' | 'Medium' | 'High', reason)."""


class RuleBasedDetector(AnomalyDetector):
    """Simple fixed rules: works with no training data at all."""

    MICRO_LIMIT = 1.00
    LARGE_LIMIT = 50000

    def score(self, amount, sender_account, timestamp=None):
        if amount < self.MICRO_LIMIT:
            return 0.75, "Medium", f"Micro-transaction ({amount:.2f})"
        if amount >= self.LARGE_LIMIT:
            return 0.85, "High", f"Amount {amount:,.0f} above large limit"
        return 0.0, "Normal", "Within rule limits"


class IsolationForestDetector(AnomalyDetector):
    """Uses the trained scikit-learn model and behaviour rules in ai_model."""

    def score(self, amount, sender_account, timestamp=None):
        return ai_model.score_transaction(amount, sender_account, timestamp)


class AnomalyChecker:
    """Observer: attached to TransactionService, checks every transaction."""

    def __init__(self, detector, on_flag):
        self.detector = detector
        self.on_flag = on_flag

    def on_transaction(self, event):
        score, risk, reason = self.detector.score(event["amount"],
                                                  event["sender"])
        if risk != "Normal":
            self.on_flag(event, score, risk, reason)
