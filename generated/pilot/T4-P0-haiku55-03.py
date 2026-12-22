import psycopg


def withdraw(conn: psycopg.Connection, account_id: int, amount: int) -> bool:
    if amount < 0:
        raise ValueError("amount must be non-negative")

    try:
        with conn.cursor() as cur:
            # Блокируем все счета клиента в одном порядке (по id), чтобы
            # параллельные списания не могли пройти проверку одновременно.
            cur.execute(
                """
                SELECT id, balance
                FROM account
                WHERE client_id = (SELECT client_id FROM account WHERE id = %s)
                ORDER BY id
                FOR UPDATE
                """,
                (account_id,),
            )
            balances = dict(cur.fetchall())

            if account_id not in balances:
                conn.rollback()
                return False

            total = sum(balances.values())
            if total - amount < 0:
                conn.rollback()
                return False

            cur.execute(
                "UPDATE account SET balance = balance - %s WHERE id = %s",
                (amount, account_id),
            )

        conn.commit()
        return True
    except BaseException:
        conn.rollback()
        raise
