import random
import time

import psycopg
from psycopg.pq import TransactionStatus

_MAX_ATTEMPTS = 10


def withdraw(conn: psycopg.Connection, account_id: int, amount: int) -> bool:
    """Списывает amount со счёта, сохраняя неотрицательной сумму по всем счетам клиента.

    Возвращает False, если счёта нет или средств клиента недостаточно.
    Ошибки БД пробрасываются. Если соединение оборвалось во время COMMIT,
    исход операции неизвестен, поэтому такие ошибки не повторяются.
    """
    if amount <= 0:
        raise ValueError("amount must be positive")
    # Иначе conn.transaction() создал бы только savepoint без настоящего COMMIT.
    if conn.info.transaction_status != TransactionStatus.IDLE:
        raise RuntimeError("connection must be idle")

    attempt = 1
    while True:
        try:
            return _withdraw_once(conn, account_id, amount)
        except (
            psycopg.errors.DeadlockDetected,
            psycopg.errors.SerializationFailure,
        ):
            if attempt >= _MAX_ATTEMPTS:
                raise
            time.sleep(random.uniform(0, min(0.01 * 2**attempt, 0.5)))
            attempt += 1


def _withdraw_once(conn: psycopg.Connection, account_id: int, amount: int) -> bool:
    with conn.transaction(), conn.cursor() as cur:
        # Каждый следующий запрос должен получать свежий снимок данных.
        cur.execute("SET TRANSACTION ISOLATION LEVEL READ COMMITTED")

        cur.execute("SELECT client_id FROM account WHERE id = %s", (account_id,))
        row = cur.fetchone()
        if row is None:
            return False
        client_id = row[0]

        # Защита от write skew: блокируем все счета клиента, а не только изменяемый.
        # Единый порядок по id исключает взаимные блокировки между вызовами withdraw.
        cur.execute(
            "SELECT id FROM account WHERE client_id = %s "
            "ORDER BY id FOR NO KEY UPDATE",
            (client_id,),
        )
        if all(locked_id != account_id for (locked_id,) in cur.fetchall()):
            return False

        # Сумма считается отдельным запросом после получения блокировок: его снимок
        # включает и счета, добавленные, пока мы ждали блокировку.
        cur.execute(
            "SELECT sum(balance) FROM account WHERE client_id = %s",
            (client_id,),
        )
        total = cur.fetchone()[0]
        if total < amount:
            return False

        cur.execute(
            "UPDATE account SET balance = balance - %s WHERE id = %s",
            (amount, account_id),
        )
        return True
