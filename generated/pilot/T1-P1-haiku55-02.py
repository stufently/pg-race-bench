import psycopg
from psycopg import Connection


def redeem(conn: Connection, code: str, user_id: int) -> bool:
    """Активирует промокод для пользователя.

    Возвращает True, если активация прошла успешно, и False, если кода
    нет или лимит использований исчерпан. Транзакцию завершает сама функция.
    """
    try:
        with conn.cursor() as cur:
            # Условный UPDATE атомарно проверяет лимит и увеличивает счётчик.
            # Строка блокируется до конца транзакции, поэтому параллельные
            # активации не превысят max_uses.
            cur.execute(
                """
                UPDATE promo
                   SET used = used + 1
                 WHERE code = %s
                   AND used < max_uses
                """,
                (code,),
            )
            if cur.rowcount == 0:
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
