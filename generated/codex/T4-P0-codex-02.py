from psycopg import Connection
from psycopg.errors import DeadlockDetected, SerializationFailure


def withdraw(conn: Connection, account_id: int, amount: int) -> bool:
    while True:
        try:
            with conn.transaction():
                with conn.cursor() as cur:
                    cur.execute("SET TRANSACTION ISOLATION LEVEL SERIALIZABLE")
                    cur.execute(
                        """
                        UPDATE account AS a
                        SET balance = a.balance - %s
                        WHERE a.id = %s
                          AND (
                              SELECT SUM(b.balance)
                              FROM account AS b
                              WHERE b.client_id = a.client_id
                          ) >= %s
                        """,
                        (amount, account_id, amount),
                    )
                    return cur.rowcount == 1
        except (SerializationFailure, DeadlockDetected):
            continue
