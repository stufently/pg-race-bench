from psycopg import Connection


def withdraw(conn: Connection, account_id: int, amount: int) -> bool:
    with conn.transaction():
        with conn.cursor() as cur:
            cur.execute("SET TRANSACTION ISOLATION LEVEL READ COMMITTED")
            cur.execute(
                """
                WITH locked AS MATERIALIZED (
                    SELECT id, balance
                    FROM account
                    WHERE client_id = (
                        SELECT client_id FROM account WHERE id = %s
                    )
                    ORDER BY id
                    FOR NO KEY UPDATE
                )
                UPDATE account
                SET balance = balance - %s
                WHERE id = %s
                  AND EXISTS (SELECT 1 FROM locked WHERE id = %s)
                  AND (SELECT SUM(balance) FROM locked) >= %s
                """,
                (account_id, amount, account_id, account_id, amount),
            )
            return cur.rowcount == 1
