import psycopg

# Проверка лимита и увеличение счётчика выполняются одним UPDATE: он блокирует
# строку промокода, а конкурентные вызовы после ожидания перепроверяют
# used < max_uses на актуальной версии строки (READ COMMITTED).
# Строка в promo_use вставляется только при успешном UPDATE.
_REDEEM_SQL = """
    WITH claimed AS (
        UPDATE promo
           SET used = used + 1
         WHERE code = %s AND used < max_uses
     RETURNING code
    )
    INSERT INTO promo_use (code, user_id)
    SELECT code, %s
      FROM claimed
"""


def redeem(conn: psycopg.Connection, code: str, user_id: int) -> bool:
    """Активирует промокод.

    Возвращает False, если кода нет или лимит исчерпан.
    Ошибки БД пробрасываются после отката транзакции. Если соединение
    оборвалось во время commit, результат активации неизвестен, поэтому
    автоматически повторять вызов небезопасно.
    """
    with conn.transaction():
        # Не зависим от настроек изоляции соединения и сервера: при более
        # строгих уровнях конкуренты получали бы SerializationFailure.
        conn.execute("SET TRANSACTION ISOLATION LEVEL READ COMMITTED")
        redeemed = conn.execute(_REDEEM_SQL, (code, user_id)).rowcount == 1

    # True возвращается только после успешного commit.
    return redeemed
