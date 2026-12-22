import psycopg


def redeem(conn: psycopg.Connection, code: str, user_id: int) -> bool:
    try:
        with conn.cursor() as cur:
            # Одна атомарная инструкция: UPDATE берёт блокировку строки promo,
            # а условие used < max_uses перепроверяется на актуальной версии строки
            # после ожидания конкурирующей транзакции. Это исключает lost update.
            cur.execute(
                """
                WITH upd AS (
                    UPDATE promo
                       SET used = used + 1
                     WHERE code = %s
                       AND used < max_uses
                    RETURNING code
                )
                INSERT INTO promo_use (code, user_id)
                SELECT upd.code, %s
                  FROM upd
                RETURNING id
                """,
                (code, user_id),
            )
            row = cur.fetchone()

        if row is None:
            # Кода нет или лимит исчерпан: ничего не изменилось
            conn.rollback()
            return False

        conn.commit()
        return True
    except BaseException:
        conn.rollback()
        raise
