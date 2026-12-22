from psycopg import Connection
from psycopg.rows import tuple_row


def withdraw(conn: Connection, account_id: int, amount: int) -> bool:
    with conn.transaction():
        with conn.cursor(row_factory=tuple_row) as cur:
            cur.execute("SET TRANSACTION ISOLATION LEVEL READ COMMITTED")
            cur.execute(
                """
                SELECT id, balance
                FROM account
                WHERE client_id = (
                    SELECT client_id FROM account WHERE id = %s
                )
                ORDER BY id
                FOR UPDATE
                """,
                (account_id,),
            )
            accounts = dict(cur.fetchall())

            if account_id not in accounts or sum(accounts.values()) < amount:
                return False

            cur.execute(
                "UPDATE account SET balance = balance - %s WHERE id = %s",
                (amount, account_id),
            )
            return True
