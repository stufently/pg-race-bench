import psycopg


def withdraw(conn: psycopg.Connection, account_id: int, amount: int) -> bool:
    """
    Списывает amount со счёта account_id, если сумма балансов всех счетов
    клиента после списания останется неотрицательной.

    Возвращает True при успешном списании, False если счёта нет или
    условие нарушено. В обоих случаях транзакция завершается.
    """
    if amount <= 0:
        raise ValueError("amount must be positive")

    try:
        with conn.cursor() as cur:
            # Определяем клиента счёта (без блокировки).
            cur.execute(
                "SELECT client_id FROM account WHERE id = %s",
                (account_id,),
            )
            row = cur.fetchone()
            if row is None:
                conn.rollback()
                return False
            client_id = row[0]

            # Блокируем все счета клиента в едином порядке (по id),
            # чтобы параллельные списания одного клиента выстраивались в очередь
            # и не возникало взаимных блокировок. Если счёт за время между
            # запросами перешёл к другому клиенту, он не попадёт в выборку.
            cur.execute(
                "SELECT id, balance FROM account "
                "WHERE client_id = %s ORDER BY id FOR UPDATE",
                (client_id,),
            )
            rows = cur.fetchall()

            balances = {acc_id: balance for acc_id, balance in rows}
            if account_id not in balances:
                conn.rollback()
                return False

            total = sum(balances.values())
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
