import psycopg


def withdraw(conn: psycopg.Connection, account_id: int, amount: int) -> bool:
    with conn.transaction():
        # После ожидания блокировки нужны свежие версии строк,
        # поэтому уровень изоляции задаётся явно.
        conn.execute("SET TRANSACTION ISOLATION LEVEL READ COMMITTED")

        # Блокируются все счета клиента, чтобы параллельные списания с разных
        # счетов не нарушили общий лимит. Единый порядок по id исключает
        # взаимные блокировки между вызовами этой функции.
        rows = conn.execute(
            """
            SELECT id, balance
            FROM account
            WHERE client_id = (SELECT client_id FROM account WHERE id = %s)
            ORDER BY id
            FOR NO KEY UPDATE
            """,
            (account_id,),
        ).fetchall()

        if all(row_id != account_id for row_id, _ in rows):
            return False

        if sum(balance for _, balance in rows) - amount < 0:
            return False

        conn.execute(
            "UPDATE account SET balance = balance - %s WHERE id = %s",
            (amount, account_id),
        )

    return True
