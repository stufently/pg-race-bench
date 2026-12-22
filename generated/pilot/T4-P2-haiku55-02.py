from psycopg import Connection


def withdraw(conn: Connection, account_id: int, amount: int) -> bool:
    if amount <= 0:
        raise ValueError("amount must be positive")

    try:
        with conn.cursor() as cur:
            cur.execute("SET LOCAL lock_timeout = '10s'")

            # Блокируем все счета клиента в едином порядке (ORDER BY id),
            # чтобы конкурентные списания по разным счетам одного клиента
            # не могли одновременно пройти проверку суммы и не было deadlock.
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
            rows = cur.fetchall()

            if not any(row[0] == account_id for row in rows):
                conn.rollback()
                return False

            total = sum(row[1] for row in rows)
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
