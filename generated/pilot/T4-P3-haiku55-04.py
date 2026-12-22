import psycopg
from psycopg import Connection


def withdraw(conn: Connection, account_id: int, amount: int) -> bool:
    if amount <= 0:
        raise ValueError("amount must be positive")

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
            client_id = row[0]

            # Сериализуем все списания по клиенту. Это защищает от write skew:
            # проверка читает несколько строк, а изменяется одна.
            # Все операции, меняющие счета клиента, должны брать этот же лок.
            cur.execute("SELECT pg_advisory_xact_lock(%s)", (client_id,))

            # Блокируем все счета клиента в фиксированном порядке (ORDER BY id),
            # чтобы читать актуальные балансы и не получить дедлоков.
            cur.execute(
                "SELECT id, balance FROM account "
                "WHERE client_id = %s ORDER BY id FOR UPDATE",
                (client_id,),
            )
            rows = cur.fetchall()

            total = 0
            found = False
            for acc_id, balance in rows:
                total += balance
                if acc_id == account_id:
                    found = True

            if not found or total - amount < 0:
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
