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


import random
import time

from psycopg import errors


def withdraw(conn, account_id: int, amount: int) -> bool:
    attempt = 0
    while True:
        try:
            # SERIALIZABLE не даёт параллельным списаниям с разных счетов клиента вместе увести сумму в минус
            conn.execute("SET TRANSACTION ISOLATION LEVEL SERIALIZABLE")
            account = get_account(conn, account_id)
            allowed = (
                account is not None
                and sum(a.balance for a in client_accounts(conn, account.client_id)) >= amount
            )
            if allowed:
                account.balance -= amount
                save_account(conn, account)
            # commit нужен и при отказе: прочитанное в SERIALIZABLE достоверно только после успешной фиксации
            conn.commit()
            return allowed
        except (errors.SerializationFailure, errors.DeadlockDetected):
            conn.rollback()
            attempt += 1
            time.sleep(random.uniform(0, min(0.001 * 2 ** min(attempt, 10), 0.1)))
        except BaseException:
            conn.rollback()
            raise
