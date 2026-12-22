import random
import time

import psycopg
from psycopg import errors
from psycopg.pq import TransactionStatus

_MAX_ATTEMPTS = 5
_BIGINT_MIN = -(2**63)


def withdraw(conn: psycopg.Connection, account_id: int, amount: int) -> bool:
    if type(amount) is not int or amount <= 0:
        raise ValueError("amount must be a positive integer")
    # Иначе conn.transaction() создаст savepoint и ничего не закоммитит
    if conn.info.transaction_status != TransactionStatus.IDLE:
        raise RuntimeError("connection must not be in a transaction")

    attempt = 1
    while True:
        try:
            return _withdraw_once(conn, account_id, amount)
        except (errors.DeadlockDetected, errors.SerializationFailure):
            # Транзакция уже откачена, повтор безопасен
            if attempt >= _MAX_ATTEMPTS:
                raise
            time.sleep(random.uniform(0, 0.01 * 2**attempt))
            attempt += 1


def _withdraw_once(conn: psycopg.Connection, account_id: int, amount: int) -> bool:
    with conn.transaction(), conn.cursor(row_factory=psycopg.rows.tuple_row) as cur:
        # Второй запрос должен видеть изменения, закоммиченные во время ожидания
        # блокировки, независимо от настроек соединения по умолчанию
        cur.execute("SET TRANSACTION ISOLATION LEVEL READ COMMITTED")

        # Блокируем все счета клиента в едином порядке: параллельные списания
        # выстраиваются в очередь и не образуют взаимных блокировок между собой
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

        if (
            account_id not in balances
            or sum(balances.values()) < amount
            or balances[account_id] - amount < _BIGINT_MIN
        ):
            return False

        cur.execute(
            "UPDATE account SET balance = balance - %s WHERE id = %s",
            (amount, account_id),
        )
        if cur.rowcount != 1:
            raise RuntimeError(f"unexpected rowcount: {cur.rowcount}")

    return True
