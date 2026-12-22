def withdraw(conn, account_id, amount):
    with conn.transaction():
        r = conn.execute("SELECT client_id FROM account WHERE id=%s FOR UPDATE", (account_id,)).fetchone()
        if r is None: return False
        if conn.execute("SELECT sum(balance) FROM account WHERE client_id=%s", (r[0],)).fetchone()[0] < amount: return False
        conn.execute("UPDATE account SET balance=balance-%s WHERE id=%s", (amount, account_id))
        return True
