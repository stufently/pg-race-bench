from psycopg import Connection
from psycopg.rows import tuple_row


def withdraw(conn: Connection, account_id: int, amount: int) -> bool:
    try:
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
            accounts = cur.fetchall()

            if (
                not any(row_id == account_id for row_id, _ in accounts)
                or sum(balance for _, balance in accounts) < amount
            ):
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
