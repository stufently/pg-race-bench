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

import psycopg


def withdraw(conn, account_id: int, amount: int) -> bool:
    # SERIALIZABLE не даёт параллельным списаниям с разных счетов клиента
    # вместе увести общую сумму в минус
    previous_level = conn.isolation_level
    conn.isolation_level = psycopg.IsolationLevel.SERIALIZABLE
    try:
        attempt = 0
        while True:
            try:
                allowed = False
                account = get_account(conn, account_id)
                if account is not None:
                    total = sum(a.balance for a in client_accounts(conn, account.client_id))
                    if total >= amount:
                        account.balance -= amount
                        save_account(conn, account)
                        allowed = True
                # commit и при отказе: он подтверждает, что прочитанные данные согласованы
                conn.commit()
                return allowed
            except (psycopg.errors.SerializationFailure, psycopg.errors.DeadlockDetected):
                conn.rollback()
                attempt += 1
                time.sleep(random.uniform(0, min(0.001 * 2 ** min(attempt, 10), 0.1)))
            except BaseException:
                conn.rollback()
                raise
    finally:
        conn.isolation_level = previous_level
