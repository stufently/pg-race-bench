import psycopg
from psycopg.rows import tuple_row

_MAX_ATTEMPTS = 3


def withdraw(conn: psycopg.Connection, account_id: int, amount: int) -> bool:
    if amount <= 0:
        raise ValueError(f"amount must be positive, got {amount}")

    for attempt in range(1, _MAX_ATTEMPTS + 1):
        try:
            return _withdraw_once(conn, account_id, amount)
        except psycopg.errors.DeadlockDetected:
            # Возможен только при пересечении с посторонними транзакциями,
            # блокирующими счета в другом порядке.
            if attempt == _MAX_ATTEMPTS:
                raise

    raise AssertionError("unreachable")


def _withdraw_once(conn: psycopg.Connection, account_id: int, amount: int) -> bool:
    # conn.transaction() делает commit при выходе и rollback при исключении.
    with conn.transaction(), conn.cursor(row_factory=tuple_row) as cur:
        # При READ COMMITTED после ожидания блокировки читаются
        # актуальные версии строк, независимо от настроек соединения.
        cur.execute("SET TRANSACTION ISOLATION LEVEL READ COMMITTED")

        # Блокируем все счета клиента в едином порядке: параллельные списания
        # одного клиента выполняются по очереди и не образуют взаимоблокировок.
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

        if account_id not in balances or sum(balances.values()) < amount:
            return False

        cur.execute(
            "UPDATE account SET balance = balance - %s WHERE id = %s",
            (amount, account_id),
        )
        if cur.rowcount != 1:
            raise RuntimeError(f"failed to update account {account_id}")

    return True
