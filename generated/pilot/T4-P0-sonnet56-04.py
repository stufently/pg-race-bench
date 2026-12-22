import psycopg


def withdraw(conn: psycopg.Connection, account_id: int, amount: int) -> bool:
    if amount < 0:
        raise ValueError("amount must be non-negative")

    with conn.transaction():
        # Каждый следующий запрос должен видеть изменения, закоммиченные до его начала
        conn.execute("SET TRANSACTION ISOLATION LEVEL READ COMMITTED")

        # Блокируем все счета клиента в едином порядке:
        # параллельные списания одного клиента выполняются по очереди
        locked_ids = [
            row[0]
            for row in conn.execute(
                """
                SELECT id
                FROM account
                WHERE client_id = (SELECT client_id FROM account WHERE id = %s)
                ORDER BY id
                FOR NO KEY UPDATE
                """,
                (account_id,),
            )
        ]
        if account_id not in locked_ids:
            return False

        # Сумму считаем отдельным запросом: его снимок берётся уже после получения блокировок
        # и включает счета, появившиеся во время ожидания
        allowed = conn.execute(
            """
            SELECT sum(balance) >= %s
            FROM account
            WHERE client_id = (SELECT client_id FROM account WHERE id = %s)
            """,
            (amount, account_id),
        ).fetchone()[0]
        if not allowed:
            return False

        conn.execute(
            "UPDATE account SET balance = balance - %s WHERE id = %s",
            (amount, account_id),
        )

    return True
