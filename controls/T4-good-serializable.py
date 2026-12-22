import psycopg
def withdraw(conn, account_id, amount):
    conn.isolation_level = psycopg.IsolationLevel.SERIALIZABLE
    while True:
        try:
            with conn.transaction():
                s = conn.execute("SELECT sum(balance) FROM account WHERE client_id=(SELECT client_id FROM account WHERE id=%s)", (account_id,)).fetchone()[0]
                if s is None or s < amount: return False
                conn.execute("UPDATE account SET balance=balance-%s WHERE id=%s", (amount, account_id))
            return True
        except psycopg.errors.SerializationFailure:
            continue
