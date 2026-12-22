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
            # Транзакция гарантированно откатилась, повтор безопасен.
            if attempt >= _MAX_ATTEMPTS:
                raise
            time.sleep(random.uniform(0, 0.01 * 2**attempt))
            attempt += 1


def _withdraw_once(conn: psycopg.Connection, account_id: int, amount: int) -> bool:
    with conn.transaction(), conn.cursor(row_factory=tuple_row) as cur:
        # Алгоритму нужен новый снимок на каждый запрос.
        cur.execute("SET TRANSACTION ISOLATION LEVEL READ COMMITTED")

        # Блокируем все счета клиента в едином порядке: это сериализует
        # параллельные списания с разных его счетов.
        cur.execute(
            """
            SELECT id, client_id
              FROM account
             WHERE client_id = (SELECT client_id FROM account WHERE id = %s)
             ORDER BY id
               FOR NO KEY UPDATE
            """,
            (account_id,),
        )
        client_id = next(
            (client for acc_id, client in cur.fetchall() if acc_id == account_id),
            None,
        )
        if client_id is None:
            return False

        # Сумму считаем отдельным запросом уже после получения блокировок,
        # чтобы учесть и счета, созданные во время их ожидания.
        cur.execute(
            "SELECT sum(balance) FROM account WHERE client_id = %s",
            (client_id,),
        )
        (total,) = cur.fetchone()
        if total < amount:
            return False

        cur.execute(
            "UPDATE account SET balance = balance - %s WHERE id = %s",
            (amount, account_id),
        )
        return True
