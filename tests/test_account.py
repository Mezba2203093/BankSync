import pytest
from models.account import (AccountFactory, SavingsAccount,
                            CurrentAccount, InsufficientFunds)


def test_factory_creates_savings_account():
    acc = AccountFactory.create("Savings", account_id=1, balance=1000)
    assert isinstance(acc, SavingsAccount)


def test_factory_creates_current_account():
    acc = AccountFactory.create("Current", account_id=2, balance=0)
    assert isinstance(acc, CurrentAccount)


def test_factory_rejects_unknown_type():
    with pytest.raises(ValueError):
        AccountFactory.create("Gold", account_id=3, balance=0)


def test_deposit_adds_to_balance():
    acc = AccountFactory.create("Savings", account_id=1, balance=1000)
    acc.deposit(250)
    assert acc.balance == 1250


def test_deposit_must_be_positive():
    acc = AccountFactory.create("Savings", account_id=1, balance=1000)
    with pytest.raises(ValueError):
        acc.deposit(0)


def test_savings_withdraw_within_minimum_succeeds():
    acc = AccountFactory.create("Savings", account_id=1, balance=1000)
    acc.withdraw(500)  # leaves exactly the 500 minimum
    assert acc.balance == 500


def test_savings_withdraw_below_minimum_is_refused():
    acc = AccountFactory.create("Savings", account_id=1, balance=1000)
    with pytest.raises(InsufficientFunds):
        acc.withdraw(600)  # would leave 400, below the 500 minimum
    assert acc.balance == 1000  # balance unchanged


def test_current_can_use_overdraft():
    acc = AccountFactory.create("Current", account_id=2, balance=0)
    acc.withdraw(10000)
    assert acc.balance == -10000


def test_current_beyond_overdraft_is_refused():
    acc = AccountFactory.create("Current", account_id=2, balance=0)
    with pytest.raises(InsufficientFunds):
        acc.withdraw(10001)


def test_withdraw_must_be_positive():
    acc = AccountFactory.create("Savings", account_id=1, balance=1000)
    with pytest.raises(ValueError):
        acc.withdraw(-50)
