def add_bonus(conn, promo_code: str, extra: int) -> bool:
    row = conn.execute("SELECT max_uses FROM promo WHERE code = %s", (promo_code,)).fetchone()
    if row is None:
        return False
    new_max = row[0] + extra
    conn.execute("UPDATE promo SET max_uses = %s WHERE code = %s", (new_max, promo_code))
    conn.commit()
    return True


def cancel_use(conn, use_id: int) -> bool:
    row = conn.execute("SELECT code FROM promo_use WHERE id = %s", (use_id,)).fetchone()
    if row is None:
        return False
    used = conn.execute("SELECT used FROM promo WHERE code = %s", (row[0],)).fetchone()[0]
    conn.execute("DELETE FROM promo_use WHERE id = %s", (use_id,))
    conn.execute("UPDATE promo SET used = %s WHERE code = %s", (used - 1, row[0]))
    conn.commit()
    return True
