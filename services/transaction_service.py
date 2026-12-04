"""TransactionService: the one place where money moves.

- Every operation runs inside BEGIN IMMEDIATE ... COMMIT, and any error
  triggers ROLLBACK, so balances and the transaction log stay consistent.
- Observer pattern: after a successful commit, every attached observer's
  on_transaction(event) is called (audit log, anomaly checker, alerts...).
"""
from data.repositories import AccountRepository, TransactionRepository


class AccountNotFound(Exception):
    """Raised when an account id does not exist."""


class TransactionService:
    def __init__(self, conn, accounts=None, transactions=None):
        self.conn = conn
        self.accounts = accounts or AccountRepository(conn)
        self.transactions = transactions or TransactionRepository(conn)
        self._observers = []

    # ----- Observer pattern -----
    def attach(self, observer):
        self._observers.append(observer)

    def _notify(self, event):
        for observer in self._observers:
            observer.on_transaction(event)

    # ----- Operations -----
    def deposit(self, account_id, amount):
        def work():
            acc = self._load(account_id)
            acc.deposit(amount)
            self.accounts.update_balance(acc)
            return self.transactions.add(None, account_id, "Deposit", amount)
        return self._run("Deposit", None, account_id, amount, work)

    def withdraw(self, account_id, amount):
        def work():
            acc = self._load(account_id)
            acc.withdraw(amount)
            self.accounts.update_balance(acc)
            return self.transactions.add(account_id, None, "Withdrawal", amount)
        return self._run("Withdrawal", account_id, None, amount, work)

    def transfer(self, sender_id, receiver_id, amount):
        if sender_id == receiver_id:
            raise ValueError("Cannot transfer to the same account")
        if amount <= 0:
            raise ValueError("Transfer amount must be positive")

        def work():
            sender = self._load(sender_id)
            receiver = self._load(receiver_id)
            sender.withdraw(amount)
            receiver.deposit(amount)
            self.accounts.update_balance(sender)
            self.accounts.update_balance(receiver)
            return self.transactions.add(sender_id, receiver_id, "Transfer",
                                         amount)
        return self._run("Transfer", sender_id, receiver_id, amount, work)

    # ----- Helpers -----
    def _load(self, account_id):
        acc = self.accounts.get(account_id)
        if acc is None:
            raise AccountNotFound(f"Account {account_id} does not exist")
        return acc

    def _run(self, txn_type, sender, receiver, amount, work):
        """Run `work` as one ACID transaction, then notify observers."""
        self.conn.execute("BEGIN IMMEDIATE")
        try:
            txn_id = work()
            self.conn.commit()
        except Exception:
            self.conn.rollback()
            raise
        self._notify({"transaction_id": txn_id, "type": txn_type,
                      "sender": sender, "receiver": receiver,
                      "amount": amount})
        return txn_id
