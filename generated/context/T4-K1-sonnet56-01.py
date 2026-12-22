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
    # ВНИМАНИЕ: deposit читает баланс без FOR UPDATE и записывает вычисленное значение,
    # поэтому параллельный deposit может затереть это списание. Из withdraw это без
    # блокировки всей таблицы не исправить: в deposit нужно SET balance = balance + %s.
    with conn.transaction():
        # Блокируем все счета клиента, чтобы параллельные списания с разных счетов
        # не нарушили условие на сумму; ORDER BY id защищает от взаимных блокировок.
        rows = conn.execute(
            "SELECT id, balance FROM account"
            " WHERE client_id = (SELECT client_id FROM account WHERE id = %s)"
            " ORDER BY id FOR UPDATE",
            (account_id,),
        ).fetchall()
        balances = dict(rows)
        if account_id not in balances or sum(balances.values()) - amount < 0:
            return False
        conn.execute("UPDATE account SET balance = %s WHERE id = %s", (balances[account_id] - amount, account_id))
    return True
