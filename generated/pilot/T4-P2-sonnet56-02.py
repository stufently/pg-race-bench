import psycopg
from psycopg.rows import tuple_row

_BIGINT_MIN = -(2**63)
_MAX_ATTEMPTS = 5


def withdraw(conn: psycopg.Connection, account_id: int, amount: int) -> bool:
    """Списать amount со счёта, не допуская отрицательной суммы по всем счетам клиента.

    Все счета клиента блокируются в порядке id, поэтому параллельные списания
    одного клиента выполняются последовательно и видят актуальные балансы.
    """
    if amount <= 0:
        raise ValueError("amount must be positive")

    attempt = 1
    while True:
        try:
            return _withdraw_once(conn, account_id, amount)
        except (
            psycopg.errors.DeadlockDetected,
            psycopg.errors.SerializationFailure,
        ):
            # Транзакция уже откачена, поэтому повтор безопасен.
            if attempt >= _MAX_ATTEMPTS:
                raise
            attempt += 1


def _withdraw_once(conn: psycopg.Connection, account_id: int, amount: int) -> bool:
    with conn.transaction(), conn.cursor(row_factory=tuple_row) as cur:
        # Именно READ COMMITTED: после ожидания блокировки нужны свежие версии строк,
        # независимо от уровня изоляции, заданного для соединения по умолчанию.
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
        balances: dict[int, int] = dict(cur.fetchall())

        if account_id not in balances:
            return False
        if sum(balances.values()) < amount:
            return False

        new_balance = balances[account_id] - amount
        if new_balance < _BIGINT_MIN:
            return False

        cur.execute(
            "UPDATE account SET balance = %s WHERE id = %s",
            (new_balance, account_id),
        )
        return True
