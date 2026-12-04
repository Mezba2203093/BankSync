import sqlite3
import pytest
import database
from data.repositories import AccountRepository, TransactionRepository
from models.account import SavingsAccount, CurrentAccount


@pytest.fixture
def conn():
    """A fresh in-memory database for each test; bank.db is never touched."""
    c = sqlite3.connect(":memory:")
    database.create_schema(c)
    c.execute('INSERT INTO "Customer" (name, email) VALUES (?, ?)',
              ("Test User", "test@example.com"))
    yield c
    c.close()


def test_create_and_get_savings_account(conn):
    repo = AccountRepository(conn)
    account_id = repo.create(
        customer_id=1, account_type="Savings", balance=1000)
    acc = repo.get(account_id)
    assert isinstance(acc, SavingsAccount)
    assert acc.balance == 1000


def test_get_returns_current_account_type(conn):
    repo = AccountRepository(conn)
    account_id = repo.create(customer_id=1, account_type="Current", balance=0)
    assert isinstance(repo.get(account_id), CurrentAccount)


def test_get_missing_account_returns_none(conn):
    assert AccountRepository(conn).get(999) is None


def test_update_balance_saves_new_balance(conn):
    repo = AccountRepository(conn)
    acc = repo.get(repo.create(
        customer_id=1, account_type="Savings", balance=1000))
    acc.deposit(500)
    repo.update_balance(acc)
    assert repo.get(acc.account_id).balance == 1500


def test_risk_score_read_and_write(conn):
    repo = AccountRepository(conn)
    account_id = repo.create(
        customer_id=1, account_type="Savings", balance=1000)
    assert repo.get_risk(account_id) == 0.0
    repo.set_risk(account_id, 1.5)
    assert repo.get_risk(account_id) == 1.5


def test_add_transaction_and_read_history(conn):
    accounts = AccountRepository(conn)
    a = accounts.create(customer_id=1, account_type="Savings", balance=1000)
    b = accounts.create(customer_id=1, account_type="Savings", balance=1000)
    txns = TransactionRepository(conn)
    txn_id = txns.add(sender=a, receiver=b, txn_type="Transfer", amount=200)
    history = txns.history(a)
    assert len(history) == 1
    assert history[0]["transaction_id"] == txn_id
    assert history[0]["amount"] == 200
    # receiver sees it too
    assert txns.history(b)[0]["transaction_id"] == txn_id
