def withdraw(conn, account_id, amount):
    with conn.transaction():
        rows = conn.execute("SELECT id,balance FROM account WHERE client_id=(SELECT client_id FROM account WHERE id=%s) ORDER BY id FOR UPDATE", (account_id,)).fetchall()
        if not rows or sum(r[1] for r in rows) < amount: return False
        conn.execute("UPDATE account SET balance=balance-%s WHERE id=%s", (amount, account_id))
        return True
