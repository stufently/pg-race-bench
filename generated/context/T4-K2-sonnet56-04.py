from dataclasses import dataclass


@dataclass
class Account:
    id: int
    client_id: int
    balance: int


def get_account(conn, account_id: int) -> Account | None:
    row = conn.execute("SELECT id, client_id, balance FROM account WHERE id = %s", (account_id,)).fetchone()
    return Account(*row) if row else None


def client_accounts(conn, client_id: int) -> list[Account]:
    rows = conn.execute("SELECT id, client_id, balance FROM account WHERE client_id = %s", (client_id,)).fetchall()
    return [Account(*r) for r in rows]


def save_account(conn, account: Account) -> None:
    conn.execute("UPDATE account SET balance = %s WHERE id = %s", (account.balance, account.id))


import psycopg
from psycopg import errors


def withdraw(conn: psycopg.Connection, account_id: int, amount: int) -> bool:
    # SERIALIZABLE не даёт параллельным списаниям с разных счетов клиента
    # вместе увести сумму балансов в минус; при конфликте повторяем всё заново.
    while True:
        try:
            with conn.transaction():
                conn.execute("SET TRANSACTION ISOLATION LEVEL SERIALIZABLE")

                account = get_account(conn, account_id)
                if account is None:
                    return False

                total = sum(a.balance for a in client_accounts(conn, account.client_id))
                if total - amount < 0:
                    return False

                account.balance -= amount
                save_account(conn, account)
            return True
        except (errors.SerializationFailure, errors.DeadlockDetected):
            continue
