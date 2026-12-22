import psycopg


def redeem(conn: psycopg.Connection, code: str, user_id: int) -> bool:
    """Активирует промокод для пользователя.

    Проверка лимита, увеличение promo.used и вставка в promo_use выполняются
    одним оператором. UPDATE берёт блокировку строки promo, поэтому конкурентные
    вызовы сериализуются и лимит не может быть превышен.
    """
    try:
        with conn.cursor() as cur:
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
                SELECT code, %s::bigint FROM upd
                RETURNING id
                """,
                (code, user_id),
            )
            row = cur.fetchone()

        if row is None:
            conn.rollback()
            return False

        conn.commit()
        return True
    except BaseException:
        conn.rollback()
        raise
