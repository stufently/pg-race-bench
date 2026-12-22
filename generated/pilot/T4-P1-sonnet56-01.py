import random
import time

import psycopg
from psycopg import errors
from psycopg.rows import tuple_row

_BIGINT_MIN = -(2**63)
_MAX_ATTEMPTS = 5


def withdraw(conn: psycopg.Connection, account_id: int, amount: int) -> bool:
    if amount <= 0:
        raise ValueError("amount must be positive")

    for attempt in range(1, _MAX_ATTEMPTS + 1):
        try:
            return _withdraw_once(conn, account_id, amount)
        except (errors.DeadlockDetected, errors.SerializationFailure):
            if attempt == _MAX_ATTEMPTS:
                raise
            time.sleep(random.uniform(0, 0.05 * 2 ** (attempt - 1)))

    raise AssertionError("unreachable")


def _withdraw_once(conn: psycopg.Connection, account_id: int, amount: int) -> bool:
    with conn.transaction(), conn.cursor(row_factory=tuple_row) as cur:
        # Под READ COMMITTED блокирующий SELECT после ожидания
        # получает актуальные версии строк.
        cur.execute("SET TRANSACTION ISOLATION LEVEL READ COMMITTED")

        # Все списания клиента сериализуются на блокировках его счетов.
        # Единый порядок блокировки (по id) защищает от взаимоблокировок.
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

        if account_id not in balances:
            return False
        if sum(balances.values()) - amount < 0:
            return False
        # Новый баланс счёта должен помещаться в bigint.
        if balances[account_id] - amount < _BIGINT_MIN:
            return False

        cur.execute(
            "UPDATE account SET balance = balance - %s WHERE id = %s",
            (amount, account_id),
        )

    return True
