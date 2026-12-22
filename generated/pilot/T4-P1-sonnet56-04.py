import random
import time

import psycopg
from psycopg import errors
from psycopg.pq import TransactionStatus
from psycopg.rows import tuple_row

_BIGINT_MIN = -(2**63)
_MAX_ATTEMPTS = 5

# Единый порядок блокировки (по id) снижает риск взаимных блокировок.
# NO KEY UPDATE не мешает вставке строк, ссылающихся на счёт по внешнему ключу.
_LOCK_CLIENT_ACCOUNTS = """
    SELECT id, balance
    FROM account
    WHERE client_id = %s
    ORDER BY id
    FOR NO KEY UPDATE
"""


def withdraw(conn: psycopg.Connection, account_id: int, amount: int) -> bool:
    """Списывает amount со счёта, если суммарный баланс клиента останется >= 0.

    Возвращает False, если счёта нет, условие нарушается или новый баланс
    не помещается в bigint.

    ValueError: amount не положителен.
    RuntimeError: на соединении уже открыта транзакция или счёт постоянно
    меняет владельца.
    psycopg.Error: ошибка БД. Если соединение оборвалось во время commit,
    исход операции неизвестен, поэтому такие ошибки не повторяются.
    """
    if amount <= 0:
        raise ValueError("amount must be positive")
    if conn.info.transaction_status != TransactionStatus.IDLE:
        raise RuntimeError("connection must not be in a transaction")

    for attempt in range(1, _MAX_ATTEMPTS + 1):
        try:
            with conn.transaction(), conn.cursor(row_factory=tuple_row) as cur:
                # Алгоритму нужен новый снимок на каждый запрос.
                cur.execute("SET TRANSACTION ISOLATION LEVEL READ COMMITTED")

                cur.execute(
                    "SELECT client_id FROM account WHERE id = %s",
                    (account_id,),
                )
                owner = cur.fetchone()
                if owner is None:
                    return False

                # Первый проход дожидается параллельных списаний.
                cur.execute(_LOCK_CLIENT_ACCOUNTS, owner)
                cur.fetchall()

                # Второй проход обязателен: за время ожидания могли появиться
                # новые счета (в том числе уже ушедшие в минус), которых нет
                # в снимке первого запроса.
                cur.execute(_LOCK_CLIENT_ACCOUNTS, owner)
                balances = dict(cur.fetchall())

                if account_id not in balances:
                    # Счёт удалён или передан другому клиенту: читаем заново.
                    continue

                if (
                    sum(balances.values()) < amount
                    or balances[account_id] - amount < _BIGINT_MIN
                ):
                    return False

                cur.execute(
                    "UPDATE account SET balance = balance - %s WHERE id = %s",
                    (amount, account_id),
                )
                if cur.rowcount != 1:
                    # Исключение откатывает транзакцию.
                    raise RuntimeError("account was not updated")

            # True только после успешного commit.
            return True
        except (errors.DeadlockDetected, errors.SerializationFailure):
            # Транзакция гарантированно откатилась, повтор безопасен.
            if attempt == _MAX_ATTEMPTS:
                raise
            time.sleep(random.uniform(0, 0.02 * 2**attempt))

    raise RuntimeError("account ownership kept changing, withdrawal not performed")
