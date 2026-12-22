import psycopg


def withdraw(conn: psycopg.Connection, account_id: int, amount: int) -> bool:
    with conn.transaction():
        # При REPEATABLE READ и выше ожидание блокировки приводило бы к ошибке сериализации
        conn.execute("SET TRANSACTION ISOLATION LEVEL READ COMMITTED")

        # Блокируем все счета клиента в едином порядке: параллельные списания
        # с разных счетов выполняются по очереди и без взаимных блокировок
        locked = conn.execute(
            """
            SELECT id, client_id
            FROM account
            WHERE client_id = (SELECT client_id FROM account WHERE id = %s)
            ORDER BY id
            FOR NO KEY UPDATE
            """,
            (account_id,),
        ).fetchall()

        client_id = next((cid for aid, cid in locked if aid == account_id), None)
        if client_id is None:
            return False

        # Отдельный запрос получает свежий снимок и видит счета,
        # добавленные, пока мы ждали блокировку
        allowed = conn.execute(
            "SELECT sum(balance) >= %s FROM account WHERE client_id = %s",
            (amount, client_id),
        ).fetchone()[0]
        if not allowed:
            return False

        conn.execute(
            "UPDATE account SET balance = balance - %s WHERE id = %s",
            (amount, account_id),
        )

    return True
