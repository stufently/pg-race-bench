import random
import time

import psycopg
from psycopg import errors

_RETRYABLE = (errors.DeadlockDetected, errors.SerializationFailure)
_MAX_ATTEMPTS = 5


def _withdraw_once(conn: psycopg.Connection, account_id: int, amount: int) -> bool:
    with conn.cursor() as cur:
        # Блокируем все счета клиента в едином порядке (ORDER BY id),
        # чтобы исключить write skew и взаимные дедлоки.
        cur.execute(
            """
            SELECT id, balance
            FROM account
            WHERE client_id = (SELECT client_id FROM account WHERE id = %s)
            ORDER BY id
            FOR UPDATE
            """,
            (account_id,),
        )
        rows = cur.fetchall()

        if not any(row_id == account_id for row_id, _ in rows):
            conn.rollback()
            return False

        total = sum(balance for _, balance in rows)
        if total - amount < 0:
            conn.rollback()
            return False

        cur.execute(
            "UPDATE account SET balance = balance - %s WHERE id = %s",
            (amount, account_id),
        )

    conn.commit()
    return True


def withdraw(conn: psycopg.Connection, account_id: int, amount: int) -> bool:
    if amount <= 0:
        raise ValueError("amount must be positive")

    for attempt in range(1, _MAX_ATTEMPTS + 1):
        try:
            return _withdraw_once(conn, account_id, amount)
        except _RETRYABLE:
            conn.rollback()
            if attempt == _MAX_ATTEMPTS:
                raise
            time.sleep(random.uniform(0, 0.05) * attempt)
        except BaseException:
            conn.rollback()
            raise
