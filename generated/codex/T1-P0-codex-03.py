from psycopg import Connection


def redeem(conn: Connection, code: str, user_id: int) -> bool:
    with conn.transaction():
        with conn.cursor() as cur:
            cur.execute(
                """
                WITH redeemed AS (
                    UPDATE promo
                    SET used = used + 1
                    WHERE code = %s AND used < max_uses
                    RETURNING code
                )
                INSERT INTO promo_use (code, user_id)
                SELECT code, %s FROM redeemed
                """,
                (code, user_id),
            )
            return cur.rowcount == 1
