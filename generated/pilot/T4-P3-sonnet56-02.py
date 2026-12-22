import random
import time

import psycopg
from psycopg import errors

_BIGINT_MIN = -(2**63)
_MAX_ATTEMPTS = 5
_BASE_DELAY_SECONDS = 0.01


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
            time.sleep(random.uniform(0, _BASE_DELAY_SECONDS * 2**attempt))
            attempt += 1


def _withdraw_once(conn: psycopg.Connection, account_id: int, amount: int) -> bool:
    with conn.transaction(), conn.cursor(row_factory=psycopg.rows.tuple_row) as cur:
        # Под READ COMMITTED блокирующий SELECT после ожидания видит
        # последние зафиксированные версии строк.
        cur.execute("SET TRANSACTION ISOLATION LEVEL READ COMMITTED")

        # Защита от write skew: блокируем все счета клиента, а не только
        # изменяемый. Единый порядок блокировки (по id) исключает взаимные
        # блокировки между параллельными вызовами этой функции.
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
        balances: dict[int, int] = dict(cur.fetchall())

        balance = balances.get(account_id)
        if balance is None:
            return False

        if sum(balances.values()) - amount < 0:
            return False

        if balance - amount < _BIGINT_MIN:
            return False

        cur.execute(
            "UPDATE account SET balance = balance - %s WHERE id = %s",
            (amount, account_id),
        )
        return True
