import random
import time

import psycopg
from psycopg import errors

_MAX_ATTEMPTS = 5
_BIGINT_MIN = -(2**63)


def withdraw(conn: psycopg.Connection, account_id: int, amount: int) -> bool:
    """
    Списывает amount со счёта account_id, если после этого сумма балансов
    всех счетов клиента останется неотрицательной.

    Защита от write skew: до проверки блокируются все счета клиента, а не
    только изменяемый. Параллельные списания одного клиента выполняются по
    очереди, а в READ COMMITTED запрос с блокировкой после ожидания получает
    актуальные версии строк. Единый порядок блокировки (по id) исключает
    взаимные блокировки между вызовами этой функции.

    Другой код, уменьшающий балансы или переносящий счета между клиентами,
    должен соблюдать тот же порядок блокировки.
    """
    if amount <= 0:
        raise ValueError("amount must be positive")

    for attempt in range(1, _MAX_ATTEMPTS + 1):
        try:
            with conn.transaction(), conn.cursor() as cur:
                # Не зависим от уровня изоляции, заданного по умолчанию
                cur.execute("SET TRANSACTION ISOLATION LEVEL READ COMMITTED")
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
                balances = dict(cur.fetchall())

                if account_id not in balances:
                    return False
                # Сумма считается в Python, переполнение здесь невозможно
                if sum(balances.values()) < amount:
                    return False
                # Новый баланс счёта должен помещаться в bigint
                if balances[account_id] - amount < _BIGINT_MIN:
                    return False

                cur.execute(
                    "UPDATE account SET balance = balance - %s WHERE id = %s",
                    (amount, account_id),
                )
            # True возвращается только после успешного COMMIT
            return True
        except (errors.DeadlockDetected, errors.SerializationFailure):
            # Транзакция уже откачена, повтор безопасен
            if attempt == _MAX_ATTEMPTS:
                raise
            time.sleep(random.uniform(0, 0.01 * 2**attempt))

    raise AssertionError("unreachable")
