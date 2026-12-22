import psycopg


def withdraw(conn: psycopg.Connection, account_id: int, amount: int) -> bool:
    """
    Списывает amount со счёта account_id.

    Баланс отдельного счёта может стать отрицательным, но сумма балансов
    всех счетов клиента после списания должна быть >= 0.

    Возвращает True, если списание выполнено и зафиксировано.
    Возвращает False, если счёта нет или списание недопустимо (ничего не меняется).
    Транзакция всегда завершается commit или rollback.
    """
    if amount <= 0:
        raise ValueError("amount must be positive")

    committed = False
    try:
        with conn.cursor() as cur:
            # Не ждать блокировку бесконечно
            cur.execute("SET LOCAL lock_timeout = '10s'")

            # Определяем клиента счёта (без блокировки)
            cur.execute(
                "SELECT client_id FROM account WHERE id = %s",
                (account_id,),
            )
            row = cur.fetchone()
            if row is None:
                return False
            client_id = row[0]

            # Блокируем все счета клиента.
            # ORDER BY id гарантирует единый порядок захвата блокировок
            # у всех процессов и исключает взаимные дедлоки.
            cur.execute(
                "SELECT id, balance FROM account "
                "WHERE client_id = %s ORDER BY id FOR UPDATE",
                (client_id,),
            )
            rows = cur.fetchall()

            total = 0
            target_found = False
            for acc_id, balance in rows:
                total += balance
                if acc_id == account_id:
                    target_found = True

            # Счёт мог быть удалён или переназначен другому клиенту
            # между первым SELECT и блокировкой
            if not target_found:
                return False

            if total - amount < 0:
                return False

            cur.execute(
                "UPDATE account SET balance = balance - %s WHERE id = %s",
                (amount, account_id),
            )

        conn.commit()
        committed = True
        return True
    finally:
        if not committed:
            conn.rollback()
