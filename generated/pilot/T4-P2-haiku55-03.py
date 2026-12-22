import random
import time

import psycopg
from psycopg import errors

_MAX_ATTEMPTS = 5


def _withdraw_locked(conn: psycopg.Connection, account_id: int, amount: int) -> bool:
    with conn.cursor() as cur:
        # Блокируем все счета клиента в одном порядке (по id), чтобы
        # параллельные списания по одному клиенту шли последовательно,
        # а взаимных блокировок не возникало.
        cur.execute(
            """
            SELECT id, balance
            FROM account
            WHERE client_id = (SELECT client_id FROM account WHERE id = %(account_id)s)
            ORDER BY id
            FOR UPDATE
            """,
            {"account_id": account_id},
        )
        rows = cur.fetchall()

        balances = {row_id: balance for row_id, balance in rows}
        if account_id not in balances:
            # Счёта нет (или он перешёл к другому клиенту за время запроса).
            return False

        # Все счета клиента заблокированы, поэтому сумма стабильна.
        total = sum(balances.values())
        if total - amount < 0:
            return False

        cur.execute(
            "UPDATE account SET balance = balance - %s WHERE id = %s",
            (amount, account_id),
        )
        return True


def withdraw(conn: psycopg.Connection, account_id: int, amount: int) -> bool:
    if amount <= 0:
        raise ValueError("amount must be positive")

    for attempt in range(1, _MAX_ATTEMPTS + 1):
        try:
            if _withdraw_locked(conn, account_id, amount):
                conn.commit()
                return True
            conn.rollback()
            return False
        except errors.DeadlockDetected:
            conn.rollback()
            if attempt == _MAX_ATTEMPTS:
                raise
            time.sleep(random.uniform(0, 0.01 * attempt))
        except BaseException:
            conn.rollback()
            raise
