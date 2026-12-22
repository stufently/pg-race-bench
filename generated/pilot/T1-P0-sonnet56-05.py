import psycopg


def redeem(conn: psycopg.Connection, code: str, user_id: int) -> bool:
    with conn.transaction():
        # Проверка лимита и увеличение счётчика выполняются одним оператором:
        # блокировка строки не даёт параллельным вызовам превысить max_uses.
        cur = conn.execute(
            "UPDATE promo SET used = used + 1 "
            "WHERE code = %s AND used < max_uses",
            (code,),
        )
        if cur.rowcount == 0:
            return False

        conn.execute(
            "INSERT INTO promo_use (code, user_id) VALUES (%s, %s)",
            (code, user_id),
        )
    return True
