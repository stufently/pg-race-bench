import psycopg


def withdraw(conn: psycopg.Connection, account_id: int, amount: int) -> bool:
    if amount < 0:
        raise ValueError("amount must be non-negative")

    with conn.transaction(), conn.cursor() as cur:
        # Каждый следующий запрос должен видеть изменения, зафиксированные
        # за время ожидания блокировок.
        cur.execute("SET TRANSACTION ISOLATION LEVEL READ COMMITTED")

        cur.execute("SELECT client_id FROM account WHERE id = %s", (account_id,))
        row = cur.fetchone()
        if row is None:
            return False
        client_id = row[0]

        # Блокируем все счета клиента в едином порядке, чтобы параллельные
        # списания с разных счетов выполнялись по очереди.
        cur.execute(
            "SELECT id FROM account WHERE client_id = %s ORDER BY id FOR NO KEY UPDATE",
            (client_id,),
        )
        if all(locked_id != account_id for (locked_id,) in cur.fetchall()):
            return False

        # Сумму считаем отдельным запросом: его новый снимок включает и счета,
        # появившиеся, пока мы ждали блокировки.
        cur.execute(
            "SELECT sum(balance) FROM account WHERE client_id = %s",
            (client_id,),
        )
        total = cur.fetchone()[0]
        if total < amount:
            return False

        cur.execute(
            "UPDATE account SET balance = balance - %s WHERE id = %s",
            (amount, account_id),
        )

    return True
