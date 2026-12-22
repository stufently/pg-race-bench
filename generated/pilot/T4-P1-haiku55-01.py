import psycopg
from psycopg import Connection


def _withdraw(conn: Connection, account_id: int, amount: int) -> bool:
    with conn.cursor() as cur:
        cur.execute(
            "SELECT client_id FROM account WHERE id = %s",
            (account_id,),
        )
        row = cur.fetchone()
        if row is None:
            return False
        client_id = row[0]

        # Блокируем все счета клиента в едином порядке (по id), чтобы
        # параллельные списания с разных счетов одного клиента
        # выполнялись последовательно и не обходили проверку суммы.
        cur.execute(
            "SELECT id, balance FROM account "
            "WHERE client_id = %s ORDER BY id FOR UPDATE",
            (client_id,),
        )
        balances = {acc_id: balance for acc_id, balance in cur.fetchall()}

        # Счёт мог быть удалён или переназначен другому клиенту между запросами.
        if account_id not in balances:
            return False

        if sum(balances.values()) - amount < 0:
            return False

        cur.execute(
            "UPDATE account SET balance = balance - %s WHERE id = %s",
            (amount, account_id),
        )
        return True


def withdraw(conn: Connection, account_id: int, amount: int) -> bool:
    """Списывает amount со счёта account_id.

    Баланс отдельного счёта может стать отрицательным, но сумма балансов
    всех счетов клиента после списания должна быть не меньше нуля.

    Возвращает True, если списание выполнено и зафиксировано.
    Возвращает False, если счёта нет или условие нарушено; в этом случае
    данные не изменяются.

    Ожидает соединение с autocommit=False и без активной транзакции.
    Транзакцию завершает сама функция (commit или rollback).
    """
    if amount <= 0:
        raise ValueError("amount must be positive")

    try:
        ok = _withdraw(conn, account_id, amount)
    except BaseException:
        conn.rollback()
        raise

    if ok:
        conn.commit()
    else:
        conn.rollback()
    return ok
