import psycopg


def withdraw(conn: psycopg.Connection, account_id: int, amount: int) -> bool:
    """
    Списывает amount со счёта account_id, если сумма балансов всех счетов
    клиента после списания останется неотрицательной.

    Возвращает True, если списание выполнено, и False, если счёта нет
    или условие нарушено. В последнем случае данные не меняются.
    Транзакция всегда завершается commit или rollback.
    """
    if amount <= 0:
        raise ValueError("amount должен быть положительным")

    try:
        with conn.cursor() as cur:
            # Определяем клиента, которому принадлежит счёт.
            cur.execute(
                "SELECT client_id FROM account WHERE id = %s",
                (account_id,),
            )
            row = cur.fetchone()
            if row is None:
                conn.rollback()
                return False
            client_id: int = row[0]

            # Сериализуем списания по клиенту. Блокировка снимается при завершении транзакции.
            # Без неё два параллельных списания могли бы каждое увидеть достаточную сумму.
            cur.execute("SELECT pg_advisory_xact_lock(%s)", (client_id,))

            # Блокируем все счета клиента в одном порядке (по id), чтобы исключить взаимоблокировки
            # и гарантировать согласованность суммы балансов.
            cur.execute(
                "SELECT id, balance FROM account "
                "WHERE client_id = %s ORDER BY id FOR UPDATE",
                (client_id,),
            )
            balances: dict[int, int] = {rid: bal for rid, bal in cur.fetchall()}

            # Счёт мог быть перенесён другому клиенту между первым и текущим запросом.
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
            if cur.rowcount != 1:
                raise RuntimeError(f"Ожидалось обновление одной строки, получено {cur.rowcount}")

        conn.commit()
        return True
    except BaseException:
        conn.rollback()
        raise
