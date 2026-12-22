def redeem(conn, code, user_id):
    with conn.transaction():
        if conn.execute("UPDATE promo SET used=used+1 WHERE code=%s AND used<max_uses", (code,)).rowcount == 0:
            return False
        conn.execute("INSERT INTO promo_use(code,user_id) VALUES (%s,%s)", (code, user_id))
        return True
