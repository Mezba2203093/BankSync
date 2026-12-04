"""All SQL for accounts and transactions lives here.

Repositories receive an open connection and never commit. The caller
(later the TransactionService) decides when to COMMIT or ROLLBACK, so
several repository calls can be part of one ACID transaction.
"""
from models.account import AccountFactory


class AccountRepository:
    def __init__(self, conn):
        self.conn = conn

    def create(self, customer_id, account_type, balance=0.0):
        cur = self.conn.execute(
            'INSERT INTO "Account" (customer_id, account_type, balance) '
            'VALUES (?, ?, ?)', (customer_id, account_type, balance))
        return cur.lastrowid

    def get(self, account_id):
        row = self.conn.execute(
            'SELECT account_type, balance FROM "Account" WHERE account_id = ?',
            (account_id,)).fetchone()
        if row is None:
            return None
        account_type, balance = row
        return AccountFactory.create(account_type, account_id, balance)

    def update_balance(self, account):
        self.conn.execute(
            'UPDATE "Account" SET balance = ? WHERE account_id = ?',
            (account.balance, account.account_id))

    def get_risk(self, account_id):
        row = self.conn.execute(
            'SELECT cumulative_risk FROM "Account" WHERE account_id = ?',
            (account_id,)).fetchone()
        return row[0] if row else None

    def set_risk(self, account_id, risk):
        self.conn.execute(
            'UPDATE "Account" SET cumulative_risk = ? WHERE account_id = ?',
            (risk, account_id))


class TransactionRepository:
    def __init__(self, conn):
        self.conn = conn

    def add(self, sender, receiver, txn_type, amount, status="Completed",
            anomaly_score=None, risk_level="Normal"):
        cur = self.conn.execute(
            'INSERT INTO "Transaction" (sender_account, receiver_account, '
            'transaction_type, amount, status, anomaly_score, risk_level) '
            'VALUES (?, ?, ?, ?, ?, ?, ?)',
            (sender, receiver, txn_type, amount, status, anomaly_score,
             risk_level))
        return cur.lastrowid

    def history(self, account_id):
        cur = self.conn.execute(
            'SELECT transaction_id, sender_account, receiver_account, '
            'transaction_type, amount, timestamp, status, anomaly_score, '
            'risk_level FROM "Transaction" '
            'WHERE sender_account = ? OR receiver_account = ? '
            'ORDER BY timestamp DESC, transaction_id DESC',
            (account_id, account_id))
        cols = [d[0] for d in cur.description]
        return [dict(zip(cols, row)) for row in cur.fetchall()]
