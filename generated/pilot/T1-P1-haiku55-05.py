import psycopg


def redeem(conn: psycopg.Connection, code: str, user_id: int) -> bool:
    try:
        with conn.cursor() as cur:
            # Атомарная проверка лимита и инкремент. Строка блокируется до конца транзакции,
            # поэтому параллельные активации не могут превысить max_uses.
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
        conn.rollback()
        raise
