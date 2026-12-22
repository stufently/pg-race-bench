import psycopg


def redeem(conn: psycopg.Connection, code: str, user_id: int) -> bool:
    """Активирует промокод. Возвращает True при успехе, False если кода нет или лимит исчерпан.

    Проверка лимита и инкремент выполняются одним атомарным UPDATE,
    что исключает гонку check-then-act: строка блокируется, и конкурирующие
    транзакции перепроверяют условие уже на актуальной версии строки.
    """
    try:
        with conn.cursor() as cur:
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
