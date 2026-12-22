import psycopg


def redeem(conn: psycopg.Connection, code: str, user_id: int) -> bool:
    try:
        with conn.cursor() as cur:
            # Атомарная проверка и увеличение счётчика: строка блокируется,
            # условие используется повторно после ожидания блокировки,
            # поэтому lost update исключён.
            cur.execute(
                """
                UPDATE promo
                   SET used = used + 1
                 WHERE code = %s
                   AND used < max_uses
                RETURNING code
                """,
                (code,),
            )
            if cur.fetchone() is None:
                conn.rollback()
                return False

            cur.execute(
                "INSERT INTO promo_use (code, user_id) VALUES (%s, %s)",
                (code, user_id),
            )

        conn.commit()
        return True
    except BaseException:
        try:
            conn.rollback()
        except psycopg.Error:
            pass
        raise
