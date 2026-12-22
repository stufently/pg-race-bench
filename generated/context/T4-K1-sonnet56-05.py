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


# Внимание: deposit и close_account читают баланс без блокировки, поэтому при параллельных
# вызовах deposit может затереть списание, а close_account может удалить счёт с уже
# изменившимся балансом. Изнутри withdraw это здесь не устраняется.
def withdraw(conn, account_id: int, amount: int) -> bool:
    try:
        # Блокируем все счета клиента в одном порядке, чтобы параллельные списания шли по очереди
        rows = conn.execute(
            "SELECT id FROM account"
            " WHERE client_id = (SELECT client_id FROM account WHERE id = %s)"
            " ORDER BY id FOR UPDATE",
            (account_id,),
        ).fetchall()
        if (account_id,) not in rows:
            conn.rollback()
            return False
        # Сумму считаем отдельным запросом: после ожидания блокировки нужен свежий снимок
        total = conn.execute(
            "SELECT sum(balance) FROM account"
            " WHERE client_id = (SELECT client_id FROM account WHERE id = %s)",
            (account_id,),
        ).fetchone()[0]
        if total < amount:
            conn.rollback()
            return False
        conn.execute("UPDATE account SET balance = balance - %s WHERE id = %s", (amount, account_id))
        conn.commit()
        return True
    except BaseException:
        conn.rollback()
        raise
