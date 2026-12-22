from psycopg import Connection


def withdraw(conn: Connection, account_id: int, amount: int) -> bool:
    if amount <= 0:
        raise ValueError("amount must be positive")

    try:
        with conn.cursor() as cur:
            # Блокируем все счета клиента в едином порядке (по id), чтобы
            # параллельные списания по одному клиенту сериализовались
            # и не возникало взаимных блокировок (дедлоков).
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
            balances = {row_id: balance for row_id, balance in cur.fetchall()}

            if account_id not in balances:
                conn.rollback()
                return False

            if sum(balances.values()) - amount < 0:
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
