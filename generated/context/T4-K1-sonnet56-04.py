def deposit(conn, account_id: int, amount: int) -> bool:
    row = conn.execute("SELECT balance FROM account WHERE id = %s", (account_id,)).fetchone()
    if row is None:
        return False
    conn.execute("UPDATE account SET balance = %s WHERE id = %s", (row[0] + amount, account_id))
    conn.commit()
    return True


def close_account(conn, account_id: int) -> bool:
    row = conn.execute("SELECT balance FROM account WHERE id = %s", (account_id,)).fetchone()
    if row is None or row[0] != 0:
        return False
    conn.execute("DELETE FROM account WHERE id = %s", (account_id,))
    conn.commit()
    return True


def withdraw(conn, account_id: int, amount: int) -> bool:
    # Внимание: deposit читает баланс без блокировки и записывает абсолютное значение,
    # поэтому при параллельном выполнении может затереть это списание.
    with conn.transaction():
        # Блокируем все счета клиента, чтобы параллельные списания с разных его счетов
        # шли по очереди. ORDER BY задаёт единый порядок блокировок против дедлоков.
        rows = conn.execute(
            "SELECT id, balance FROM account"
            " WHERE client_id = (SELECT client_id FROM account WHERE id = %s)"
            " ORDER BY id FOR UPDATE",
            (account_id,),
        ).fetchall()
        # Счёт могли удалить, пока мы ждали блокировку, поэтому ищем его среди заблокированных.
        if all(row[0] != account_id for row in rows) or sum(row[1] for row in rows) < amount:
            return False
        conn.execute("UPDATE account SET balance = balance - %s WHERE id = %s", (amount, account_id))
    return True
