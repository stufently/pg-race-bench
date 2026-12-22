import psycopg

# Блокируем все счета клиента в фиксированном порядке (ORDER BY id),
# чтобы параллельные списания по одному клиенту сериализовались и не было дедлоков.
_SQL_LOCK_CLIENT_ACCOUNTS = """
SELECT id, balance
FROM account
WHERE client_id = (SELECT client_id FROM account WHERE id = %s)
ORDER BY id
FOR UPDATE
"""

_SQL_DEBIT = "UPDATE account SET balance = balance - %s WHERE id = %s"


def withdraw(conn: psycopg.Connection, account_id: int, amount: int) -> bool:
    """
    Списывает amount со счёта account_id.

    Отдельный баланс может стать отрицательным, но сумма балансов всех счетов
    клиента после списания должна остаться >= 0.

    Возвращает True, если списание выполнено и закоммичено.
    Возвращает False, если счёта нет или условие нарушено (ничего не меняется).
    Транзакция всегда завершается commit или rollback.
    """
    if amount <= 0:
        raise ValueError("amount must be positive")

    try:
        with conn.cursor() as cur:
            cur.execute(_SQL_LOCK_CLIENT_ACCOUNTS, (account_id,))
            balances = dict(cur.fetchall())  # {id: balance} всех счетов клиента, залочены

            if account_id not in balances:
                conn.rollback()
                return False

            total_after = sum(balances.values()) - amount
            if total_after < 0:
                conn.rollback()
                return False

            cur.execute(_SQL_DEBIT, (amount, account_id))

        conn.commit()
        return True
    except BaseException:
        conn.rollback()
        raise
