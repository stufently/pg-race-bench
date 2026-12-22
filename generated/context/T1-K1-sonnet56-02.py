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


def redeem(conn, code: str, user_id: int) -> bool:
    # Внимание: cancel_use записывает в used ранее прочитанное значение и при параллельном
    # вызове может затереть это увеличение, после чего лимит будет превышен.
    # Там нужен UPDATE promo SET used = used - 1 (и защита от повторной отмены).
    try:
        # Проверка лимита и увеличение одним запросом: параллельные вызовы не превысят max_uses
        row = conn.execute(
            "UPDATE promo SET used = used + 1 WHERE code = %s AND used < max_uses RETURNING code",
            (code,),
        ).fetchone()
        if row is None:
            conn.rollback()
            return False
        conn.execute("INSERT INTO promo_use (code, user_id) VALUES (%s, %s)", (code, user_id))
        conn.commit()
        return True
    except BaseException:
        conn.rollback()
        raise
