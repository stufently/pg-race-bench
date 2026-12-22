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
    with conn.transaction():
        # Блокируем все счета клиента: иначе параллельные списания с разных счетов вместе уведут сумму в минус.
        # ORDER BY задаёт единый порядок блокировок и защищает от взаимоблокировки между вызовами withdraw.
        # Внимание: deposit читает баланс без FOR UPDATE и при параллельном вызове может затереть это списание.
        # Отсюда это не исправить: в deposit нужен UPDATE ... SET balance = balance + %s.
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
