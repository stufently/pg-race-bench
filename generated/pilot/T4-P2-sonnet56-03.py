import random
import time

import psycopg
from psycopg import errors
from psycopg.rows import tuple_row

_MAX_ATTEMPTS = 5


def withdraw(conn: psycopg.Connection, account_id: int, amount: int) -> bool:
    if amount <= 0:
        raise ValueError("amount must be positive")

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
        # Под READ COMMITTED блокирующий SELECT после ожидания читает свежие балансы.
        cur.execute("SET TRANSACTION ISOLATION LEVEL READ COMMITTED")

        # Блокируются все счета клиента, иначе параллельные списания с разных
        # счетов могли бы вместе увести сумму в минус.
        # Единый порядок по id предотвращает взаимные блокировки между вызовами.
        cur.execute(
            """
            SELECT id, balance
            FROM account
            WHERE client_id = (SELECT client_id FROM account WHERE id = %s)
            ORDER BY id
            FOR NO KEY UPDATE
            """,
            (account_id,),
        )
        balances = dict(cur.fetchall())

        if account_id not in balances or sum(balances.values()) < amount:
            return False

        cur.execute(
            "UPDATE account SET balance = balance - %s WHERE id = %s",
            (amount, account_id),
        )
        return True
