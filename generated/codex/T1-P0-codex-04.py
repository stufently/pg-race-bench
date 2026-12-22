from psycopg import Connection


def redeem(conn: Connection, code: str, user_id: int) -> bool:
    with conn.transaction():
        with conn.cursor() as cur:
            cur.execute(
                """
                UPDATE promo
                SET used = used + 1
                WHERE code = %s AND used < max_uses
                RETURNING code
                """,
                (code,),
            )
            if cur.fetchone() is None:
                return False

            cur.execute(
                "INSERT INTO promo_use (code, user_id) VALUES (%s, %s)",
                (code, user_id),
            )
            return True
