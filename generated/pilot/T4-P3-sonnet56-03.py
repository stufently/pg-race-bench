import random
import time

import psycopg
from psycopg import errors
from psycopg.rows import tuple_row

_MAX_ATTEMPTS = 5

# Блокируем все счета клиента, а не только изменяемый: это исключает write skew.
# Единый порядок блокировки (по id) исключает взаимные блокировки между вызовами withdraw.
_LOCK_CLIENT_ACCOUNTS = """
    SELECT id, balance
    FROM account
    WHERE client_id = (SELECT client_id FROM account WHERE id = %s)
    ORDER BY id
    FOR NO KEY UPDATE
"""

_DEBIT = "UPDATE account SET balance = balance - %s WHERE id = %s"


def withdraw(conn: psycopg.Connection, account_id: int, amount: int) -> bool:
    if amount <= 0:
        raise ValueError("amount must be positive")

    attempt = 1
    while True:
        try:
            with conn.transaction(), conn.cursor(row_factory=tuple_row) as cur:
                # В READ COMMITTED после ожидания блокировки читаются
                # актуальные версии строк, независимо от настроек по умолчанию.
                cur.execute("SET TRANSACTION ISOLATION LEVEL READ COMMITTED")
                cur.execute(_LOCK_CLIENT_ACCOUNTS, (account_id,))
                balances = dict(cur.fetchall())

                if account_id not in balances or sum(balances.values()) < amount:
                    return False

                cur.execute(_DEBIT, (amount, account_id))
                if cur.rowcount != 1:
                    raise RuntimeError(f"unexpected rowcount: {cur.rowcount}")

            return True
        except (errors.DeadlockDetected, errors.SerializationFailure):
            # Транзакция гарантированно откачена, повтор безопасен.
            if attempt >= _MAX_ATTEMPTS:
                raise
            time.sleep(random.uniform(0, 0.01 * 2**attempt))
            attempt += 1
