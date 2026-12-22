import random
import time

import psycopg
from psycopg import errors
from psycopg.pq import TransactionStatus

_MAX_ATTEMPTS = 5
_BIGINT_MIN = -(2**63)


def withdraw(conn: psycopg.Connection, account_id: int, amount: int) -> bool:
    """
    Списывает amount со счёта account_id, если после этого сумма балансов
    всех счетов клиента останется неотрицательной.

    Возвращает False, если счёта нет или списание недопустимо.
    Ошибки БД пробрасываются вызывающему. Если соединение оборвалось во время
    COMMIT, результат операции неизвестен, поэтому вслепую повторять вызов нельзя.
    """
    if amount <= 0:
        raise ValueError("amount must be positive")

    # Внутри чужой транзакции conn.transaction() создал бы лишь savepoint.
    if conn.info.transaction_status != TransactionStatus.IDLE:
        raise RuntimeError("connection must not be in a transaction")

    attempt = 1
    while True:
        try:
            return _withdraw_once(conn, account_id, amount)
        except (errors.DeadlockDetected, errors.SerializationFailure):
            # Транзакция уже откачена, поэтому повтор безопасен.
            if attempt >= _MAX_ATTEMPTS:
                raise
            time.sleep(random.uniform(0, 0.01 * 2**attempt))
            attempt += 1


def _withdraw_once(conn: psycopg.Connection, account_id: int, amount: int) -> bool:
    with conn.transaction(), conn.cursor(row_factory=psycopg.rows.tuple_row) as cur:
        # Каждый следующий запрос должен видеть свежие зафиксированные данные,
        # независимо от настроек соединения и сервера.
        cur.execute("SET TRANSACTION ISOLATION LEVEL READ COMMITTED")

        # Блокируем все счета клиента: параллельные списания с разных счетов
        # не должны одновременно пройти проверку общей суммы.
        # Единый порядок блокировки (по id) предотвращает взаимные блокировки.
        cur.execute(
            """
            SELECT id, client_id, balance
              FROM account
             WHERE client_id = (SELECT client_id FROM account WHERE id = %s)
             ORDER BY id
               FOR NO KEY UPDATE
            """,
            (account_id,),
        )
        target = next((row for row in cur.fetchall() if row[0] == account_id), None)
        if target is None:
            return False

        _, client_id, balance = target

        # Баланс самого счёта не должен выйти за пределы bigint.
        if balance - amount < _BIGINT_MIN:
            return False

        # Сумму считаем отдельным запросом: его снимок включает счета,
        # созданные, пока мы ждали блокировки.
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
