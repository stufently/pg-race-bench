import random
import time

import psycopg
from psycopg import errors, pq
from psycopg.rows import tuple_row

_BIGINT_MIN = -(2**63)
_MAX_ATTEMPTS = 5


def withdraw(conn: psycopg.Connection, account_id: int, amount: int) -> bool:
    """
    Списывает amount со счёта account_id, если после этого сумма балансов
    всех счетов клиента останется неотрицательной.

    Возвращает False, если счёта нет или списание недопустимо (в том числе
    если баланс счёта вышел бы за пределы bigint).

    Конкурентные списания одного клиента выстраиваются в очередь
    на блокировках строк всех его счетов.

    Ошибки БД пробрасываются вызывающему. Если соединение оборвалось во время
    COMMIT, исход неизвестен, поэтому такие ошибки не повторяются.
    """
    if not isinstance(amount, int) or amount <= 0:
        raise ValueError(f"amount must be a positive integer, got {amount!r}")

    # Внутри чужой транзакции conn.transaction() создал бы лишь savepoint.
    if conn.info.transaction_status != pq.TransactionStatus.IDLE:
        raise RuntimeError("withdraw() requires a connection with no open transaction")

    for attempt in range(1, _MAX_ATTEMPTS + 1):
        try:
            result = _try_withdraw(conn, account_id, amount)
        except (errors.SerializationFailure, errors.DeadlockDetected):
            if attempt == _MAX_ATTEMPTS:
                raise
        else:
            if result is not None:
                return result

        if attempt < _MAX_ATTEMPTS:
            time.sleep(random.uniform(0, 0.01 * 2**attempt))

    raise RuntimeError(f"account {account_id} kept changing owner, withdrawal aborted")


def _try_withdraw(
    conn: psycopg.Connection, account_id: int, amount: int
) -> bool | None:
    """Одна попытка. None означает, что её нужно повторить."""
    with conn.transaction(), conn.cursor(row_factory=tuple_row) as cur:
        # Следующему за блокировкой запросу нужен свежий снимок,
        # поэтому уровень изоляции задаётся явно.
        cur.execute("SET TRANSACTION ISOLATION LEVEL READ COMMITTED")
        cur.execute("SET LOCAL lock_timeout = '5s'")

        # Единый порядок блокировки (по id) защищает от взаимных блокировок.
        cur.execute(
            """
            SELECT id
              FROM account
             WHERE client_id = (SELECT client_id FROM account WHERE id = %s)
             ORDER BY id
               FOR NO KEY UPDATE
            """,
            (account_id,),
        )
        locked_ids = {row[0] for row in cur.fetchall()}
        if not locked_ids:
            return False
        if account_id not in locked_ids:
            # Пока ждали блокировку, счёт удалили или передали другому клиенту.
            return None

        # Отдельный запрос видит всё, что зафиксировано за время ожидания,
        # включая только что открытые счета.
        cur.execute(
            """
            SELECT sum(balance), max(balance) FILTER (WHERE id = %s)
              FROM account
             WHERE client_id = (SELECT client_id FROM account WHERE id = %s)
            """,
            (account_id, account_id),
        )
        total, balance = cur.fetchone()

        if total < amount or balance - amount < _BIGINT_MIN:
            return False

        cur.execute(
            "UPDATE account SET balance = balance - %s WHERE id = %s",
            (amount, account_id),
        )
        if cur.rowcount != 1:
            # Исключение откатывает транзакцию.
            raise RuntimeError(f"unexpected rowcount {cur.rowcount} on withdrawal")

    # Сюда попадаем только после успешного COMMIT.
    return True
