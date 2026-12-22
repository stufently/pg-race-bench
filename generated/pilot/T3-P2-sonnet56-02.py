import psycopg
from psycopg.rows import tuple_row

_HIT_SQL = """
    INSERT INTO page_view AS pv (page, views)
    VALUES (%s, 1)
    ON CONFLICT (page) DO UPDATE
        SET views = pv.views + 1
    RETURNING pv.views
"""


def hit(conn: psycopg.Connection, page: str) -> int:
    # Commit при успешном выходе из блока, rollback при исключении.
    with conn.transaction(), conn.cursor(row_factory=tuple_row) as cur:
        # При более строгом уровне изоляции по умолчанию параллельные
        # вызовы падали бы с ошибками сериализации.
        cur.execute("SET TRANSACTION ISOLATION LEVEL READ COMMITTED")
        cur.execute(_HIT_SQL, (page,))
        (views,) = cur.fetchone()

    # Значение возвращается только после успешного commit.
    return views
