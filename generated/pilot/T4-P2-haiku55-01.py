import psycopg


def withdraw(conn: psycopg.Connection, account_id: int, amount: int) -> bool:
    """Списывает amount со счёта account_id, если сумма балансов клиента остаётся >= 0.

    Возвращает True, если списание выполнено, и False, если счёта нет
    или списание недопустимо. Транзакция всегда завершается commit или rollback.
    """
    if amount <= 0:
        raise ValueError("amount must be positive")

    try:
        with conn.cursor() as cur:
            # Блокируем все счета клиента в едином порядке (ORDER BY id).
            # Параллельные списания одного клиента выполняются последовательно,
            # а единый порядок блокировок исключает взаимные блокировки (deadlock).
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

            target_found = False
            total = 0
            for acc_id, balance in rows:
                total += balance
                if acc_id == account_id:
                    target_found = True

            # Счёта нет (rows пуст или целевой id не найден) либо сумма станет отрицательной
            if not target_found or total - amount < 0:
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
