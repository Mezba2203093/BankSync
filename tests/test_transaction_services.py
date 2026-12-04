import sqlite3
from unittest.mock import Mock
import pytest
import database
from data.repositories import AccountRepository, TransactionRepository
from models.account import AccountFactory, InsufficientFunds
from services.transaction_service import TransactionService, AccountNotFound


# ---------- Unit tests: database replaced by mocks ----------

def make_service(accounts):
    """Service with mocked connection and repositories.

    `accounts` maps account_id -> Account object the mock repository returns.
    """
    conn = Mock()
    account_repo = Mock(spec=AccountRepository)
    account_repo.get.side_effect = lambda account_id: accounts.get(account_id)
    txn_repo = Mock(spec=TransactionRepository)
    txn_repo.add.return_value = 42
    return TransactionService(conn, account_repo, txn_repo), conn, account_repo, txn_repo


def test_transfer_moves_money_and_commits():
    a = AccountFactory.create("Savings", 1, 2000)
    b = AccountFactory.create("Savings", 2, 1000)
    service, conn, account_repo, txn_repo = make_service({1: a, 2: b})

    txn_id = service.transfer(1, 2, 500)

    assert txn_id == 42
    assert (a.balance, b.balance) == (1500, 1500)
    assert account_repo.update_balance.call_count == 2
    txn_repo.add.assert_called_once_with(1, 2, "Transfer", 500)
    conn.commit.assert_called_once()
    conn.rollback.assert_not_called()


def test_transfer_breaking_savings_minimum_rolls_back():
    a = AccountFactory.create("Savings", 1, 600)
    b = AccountFactory.create("Savings", 2, 1000)
    service, conn, account_repo, txn_repo = make_service({1: a, 2: b})

    with pytest.raises(InsufficientFunds):
        service.transfer(1, 2, 200)  # would leave 400, below 500

    conn.rollback.assert_called_once()
    conn.commit.assert_not_called()
    txn_repo.add.assert_not_called()


def test_transfer_to_unknown_account_rolls_back():
    a = AccountFactory.create("Savings", 1, 2000)
    service, conn, _, _ = make_service({1: a})

    with pytest.raises(AccountNotFound):
        service.transfer(1, 99, 100)

    conn.rollback.assert_called_once()


@pytest.mark.parametrize("sender, receiver, amount",
                         [(1, 1, 100), (1, 2, 0), (1, 2, -5)])
def test_invalid_transfer_rejected_before_touching_db(sender, receiver, amount):
    service, conn, _, _ = make_service({})
    with pytest.raises(ValueError):
        service.transfer(sender, receiver, amount)
    conn.execute.assert_not_called()


def test_deposit_and_withdraw_record_transactions():
    a = AccountFactory.create("Current", 1, 0)
    service, conn, _, txn_repo = make_service({1: a})

    service.deposit(1, 300)
    service.withdraw(1, 1000)  # overdraft allowed on Current

    assert a.balance == -700
    txn_repo.add.assert_any_call(None, 1, "Deposit", 300)
    txn_repo.add.assert_any_call(1, None, "Withdrawal", 1000)
    assert conn.commit.call_count == 2


def test_observers_notified_only_after_successful_commit():
    a = AccountFactory.create("Savings", 1, 2000)
    b = AccountFactory.create("Savings", 2, 1000)
    service, _, _, _ = make_service({1: a, 2: b})
    observer = Mock()
    service.attach(observer)

    service.transfer(1, 2, 500)
    with pytest.raises(InsufficientFunds):
        service.transfer(1, 2, 5000)

    observer.on_transaction.assert_called_once()
    event = observer.on_transaction.call_args[0][0]
    assert event["type"] == "Transfer" and event["amount"] == 500


# ---------- ACID test: real in-memory SQLite ----------

def test_failed_transfer_leaves_both_balances_unchanged_in_database():
    conn = sqlite3.connect(":memory:")
    database.create_schema(conn)
    conn.execute(
        'INSERT INTO "Customer" (name, email) VALUES ("T", "t@x.com")')
    accounts = AccountRepository(conn)
    a = accounts.create(1, "Savings", 2000)
    b = accounts.create(1, "Savings", 1000)
    conn.commit()

    broken_log = Mock(spec=TransactionRepository)
    broken_log.add.side_effect = RuntimeError(
        "disk full")  # fails after debit and credit
    service = TransactionService(conn, accounts, broken_log)

    with pytest.raises(RuntimeError):
        service.transfer(a, b, 500)

    assert accounts.get(a).balance == 2000
    assert accounts.get(b).balance == 1000
