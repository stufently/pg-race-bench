import psycopg


def redeem(conn: psycopg.Connection, code: str, user_id: int) -> bool:
    """Активирует промокод для пользователя.

    Возвращает True при успешной активации, False если кода нет
    или лимит использований исчерпан. Транзакцию завершает сама функция.
    """
    try:
        with conn.cursor() as cur:
            # Атомарная проверка и увеличение счётчика в одном UPDATE:
            # условие used < max_uses проверяется под блокировкой строки,
            # поэтому параллельные активации не превысят лимит.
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
            # Соединение могло быть разорвано; исходное исключение важнее.
            pass
        raise
