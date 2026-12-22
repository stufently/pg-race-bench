import random
import time

import psycopg
from psycopg import errors, pq
from psycopg.rows import tuple_row

_MAX_ATTEMPTS = 5

# Блокируем все счета клиента в едином порядке (по id), чтобы параллельные
# списания не могли совместно увести общий баланс в минус и не ловили deadlock.
_LOCK_CLIENT_ACCOUNTS = """
    SELECT id, client_id
    FROM account
    WHERE client_id = (SELECT client_id FROM account WHERE id = %s)
    ORDER BY id
    FOR NO KEY UPDATE
"""

# Отдельный запрос после получения блокировок: в READ COMMITTED у него свежий
# снимок, в котором видны и счета, добавленные, пока мы ждали блокировку.
_CLIENT_TOTAL = "SELECT sum(balance) FROM account WHERE client_id = %s"

_DEBIT = "UPDATE account SET balance = balance - %s WHERE id = %s"


def withdraw(conn: psycopg.Connection, account_id: int, amount: int) -> bool:
    if amount < 0:
        raise ValueError("amount must be non-negative")
    if conn.info.transaction_status != pq.TransactionStatus.IDLE:
        raise RuntimeError("connection must not be in a transaction")

    attempt = 1
    while True:
        try:
            return _withdraw_once(conn, account_id, amount)
        except (errors.DeadlockDetected, errors.SerializationFailure):
            if attempt >= _MAX_ATTEMPTS:
                raise
            time.sleep(random.uniform(0, 0.01 * 2**attempt))
            attempt += 1


def _withdraw_once(conn: psycopg.Connection, account_id: int, amount: int) -> bool:
    with conn.transaction(), conn.cursor(row_factory=tuple_row) as cur:
        cur.execute("SET TRANSACTION ISOLATION LEVEL READ COMMITTED")

        cur.execute(_LOCK_CLIENT_ACCOUNTS, (account_id,))
        client_id = next(
            (client for acc, client in cur.fetchall() if acc == account_id),
            None,
        )
        if client_id is None:
            return False

        cur.execute(_CLIENT_TOTAL, (client_id,))
        (total,) = cur.fetchone()
        if total < amount:
            return False

        cur.execute(_DEBIT, (amount, account_id))
        if cur.rowcount != 1:
            raise RuntimeError(f"failed to debit account {account_id}")

    return True
