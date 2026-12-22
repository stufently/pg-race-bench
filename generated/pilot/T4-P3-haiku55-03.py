import psycopg


def withdraw(conn: psycopg.Connection, account_id: int, amount: int) -> bool:
    if amount < 0:
        raise ValueError("amount must be non-negative")

    try:
        with conn.cursor() as cur:
            # Блокируем все счета клиента, к которому относится account_id.
            # Сортировка по id гарантирует одинаковый порядок захвата блокировок
            # во всех процессах и исключает дедлоки между параллельными списаниями.
            # Все строки, по которым считается сумма, заблокированы, поэтому
            # write skew невозможен: параллельная транзакция того же клиента
            # будет ждать и увидит уже зафиксированные изменения.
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
            rows = cur.fetchall()

            balances = {row_id: balance for row_id, balance in rows}

            if account_id not in balances:
                conn.rollback()
                return False

            total_after = sum(balances.values()) - amount
            if total_after < 0:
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
