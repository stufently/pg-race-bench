import psycopg
from psycopg import Connection


def withdraw(conn: Connection, account_id: int, amount: int) -> bool:
    if amount < 0:
        return False

    try:
        with conn.cursor() as cur:
            cur.execute(
                "SELECT client_id FROM account WHERE id = %s",
                (account_id,),
            )
            row = cur.fetchone()
            if row is None:
                conn.rollback()
                return False
            (client_id,) = row

            # Блокируем все счета клиента в едином порядке (ORDER BY id),
            # чтобы параллельные списания по одному клиенту шли последовательно.
            cur.execute(
                "SELECT id, balance FROM account "
                "WHERE client_id = %s ORDER BY id FOR UPDATE",
                (client_id,),
            )
            rows = cur.fetchall()

            if not any(acc_id == account_id for acc_id, _ in rows):
                conn.rollback()
                return False

            total = sum(balance for _, balance in rows)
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
