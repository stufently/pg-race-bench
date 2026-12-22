import random
import time

import psycopg
from psycopg import errors

_MAX_ATTEMPTS = 10


def withdraw(conn: psycopg.Connection, account_id: int, amount: int) -> bool:
    if amount <= 0:
        raise ValueError("amount must be positive")

    for attempt in range(1, _MAX_ATTEMPTS + 1):
        try:
            return _withdraw_once(conn, account_id, amount)
        except (errors.DeadlockDetected, errors.SerializationFailure):
            # Транзакция уже откачена, её можно безопасно повторить целиком.
            if attempt == _MAX_ATTEMPTS:
                raise
            time.sleep(random.uniform(0, min(0.01 * 2**attempt, 0.5)))

    raise AssertionError("unreachable")


def _withdraw_once(conn: psycopg.Connection, account_id: int, amount: int) -> bool:
    # conn.transaction() делает commit при выходе и rollback при исключении.
    with conn.transaction(), conn.cursor(row_factory=psycopg.rows.tuple_row) as cur:
        # Уровень задаётся явно: после ожидания блокировки нужны свежие версии строк.
        cur.execute("SET TRANSACTION ISOLATION LEVEL READ COMMITTED")

        # Защита от write skew: блокируются все счета клиента, а не только изменяемый.
        # Единый порядок по id исключает взаимные блокировки между вызовами withdraw.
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

        if account_id not in balances or sum(balances.values()) < amount:
            return False

        cur.execute(
            "UPDATE account SET balance = balance - %s WHERE id = %s",
            (amount, account_id),
        )
        return True
