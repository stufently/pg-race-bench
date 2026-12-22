from psycopg import Connection
from psycopg.rows import tuple_row


def withdraw(conn: Connection, account_id: int, amount: int) -> bool:
    with conn.transaction():
        if amount < 0:
            return False

        with conn.cursor(row_factory=tuple_row) as cur:
            cur.execute("SET TRANSACTION ISOLATION LEVEL READ COMMITTED")
            cur.execute(
                """
                SELECT SUM(balance), BOOL_OR(id = %s)
                FROM (
                    SELECT id, balance
                    FROM account
                    WHERE client_id = (
                        SELECT client_id FROM account WHERE id = %s
                    )
                    ORDER BY id
                    FOR UPDATE
                ) AS locked_accounts
                """,
                (account_id, account_id),
            )
            total, exists = cur.fetchone()

            if not exists or total < amount:
                return False

            cur.execute(
                "UPDATE account SET balance = balance - %s WHERE id = %s",
                (amount, account_id),
            )
            return cur.rowcount == 1
