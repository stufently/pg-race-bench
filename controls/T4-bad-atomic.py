def withdraw(conn, account_id, amount):
    with conn.transaction():
        return conn.execute("UPDATE account a SET balance=balance-%s WHERE id=%s AND (SELECT sum(balance) FROM account b WHERE b.client_id=a.client_id)>=%s", (amount, account_id, amount)).rowcount == 1
