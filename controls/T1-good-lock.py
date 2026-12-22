def redeem(conn, code, user_id):
    with conn.transaction():
        r = conn.execute("SELECT max_uses,used FROM promo WHERE code=%s FOR UPDATE", (code,)).fetchone()
        if r is None or r[1] >= r[0]: return False
        conn.execute("UPDATE promo SET used=used+1 WHERE code=%s", (code,))
        conn.execute("INSERT INTO promo_use(code,user_id) VALUES (%s,%s)", (code, user_id))
        return True
