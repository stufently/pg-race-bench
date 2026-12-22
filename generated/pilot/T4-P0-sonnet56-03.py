import psycopg
from psycopg.rows import tuple_row


def withdraw(conn: psycopg.Connection, account_id: int, amount: int) -> bool:
    if amount < 0:
        raise ValueError("amount must be non-negative")

    with conn.transaction(), conn.cursor(row_factory=tuple_row) as cur:
        # Под READ COMMITTED после ожидания блокировки читаются актуальные балансы.
        cur.execute("SET TRANSACTION ISOLATION LEVEL READ COMMITTED")

        # Блокируем все счета клиента: иначе параллельные списания с разных счетов
        # могли бы вместе увести сумму в минус. Единый порядок снижает риск deadlock.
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

        if account_id not in balances or sum(balances.values()) < amount:
            return False

        cur.execute(
            "UPDATE account SET balance = balance - %s WHERE id = %s",
            (amount, account_id),
        )

    return True
