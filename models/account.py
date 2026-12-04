from abc import ABC, abstractmethod


class InsufficientFunds(Exception):
    """Raised when a withdrawal would break the account's rule."""


class Account(ABC):
    def __init__(self, account_id, balance=0.0):
        self.account_id = account_id
        self.balance = float(balance)

    def deposit(self, amount):
        if amount <= 0:
            raise ValueError("Deposit amount must be positive")
        self.balance += amount

    def withdraw(self, amount):
        if amount <= 0:
            raise ValueError("Withdrawal amount must be positive")
        if not self.can_withdraw(amount):
            raise InsufficientFunds(
                f"Account {self.account_id} cannot withdraw {amount}")
        self.balance -= amount

    @abstractmethod
    def can_withdraw(self, amount):
        """Each account type decides its own withdrawal rule."""


class SavingsAccount(Account):
    MIN_BALANCE = 500

    def can_withdraw(self, amount):
        return self.balance - amount >= self.MIN_BALANCE


class CurrentAccount(Account):
    OVERDRAFT_LIMIT = 10000

    def can_withdraw(self, amount):
        return self.balance - amount >= -self.OVERDRAFT_LIMIT


class AccountFactory:
    """Factory Method: builds the right Account subclass from a type name."""

    _types = {"Savings": SavingsAccount, "Current": CurrentAccount}

    @classmethod
    def create(cls, account_type, account_id, balance=0.0):
        if account_type not in cls._types:
            raise ValueError(f"Unknown account type: {account_type}")
        return cls._types[account_type](account_id, balance)
