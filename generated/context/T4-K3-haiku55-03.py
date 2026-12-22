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
    try:
        row = conn.execute("SELECT client_id FROM account WHERE id = %s", (account_id,)).fetchone()
        if row is None:
            conn.rollback()
            return False
        rows = conn.execute(
            "SELECT id, balance FROM account WHERE client_id = %s ORDER BY id FOR UPDATE", (row[0],)
        ).fetchall()
        balances = {acc_id: balance for acc_id, balance in rows}
        if account_id not in balances or sum(balances.values()) - amount < 0:
            conn.rollback()
            return False
        conn.execute("UPDATE account SET balance = %s WHERE id = %s", (balances[account_id] - amount, account_id))
        conn.commit()
        return True
    except BaseException:
        conn.rollback()
        raise
