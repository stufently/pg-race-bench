import psycopg
from psycopg.rows import scalar_row


def hit(conn: psycopg.Connection, page: str) -> int:
    """Засчитывает один просмотр страницы и возвращает новое значение счётчика.

    Исключение означает, что успех не подтверждён. Если соединение оборвалось
    во время COMMIT, просмотр мог быть учтён, поэтому слепой повтор вызова
    может посчитать его дважды.
    """
    with conn.transaction(), conn.cursor(row_factory=scalar_row) as cur:
        # При READ COMMITTED конкурентные upsert одной строки ждут друг друга
        # и не падают с ошибкой сериализации, даже если у соединения или базы
        # по умолчанию задан более строгий уровень изоляции.
        cur.execute("SET TRANSACTION ISOLATION LEVEL READ COMMITTED")
        cur.execute(
            """
            INSERT INTO page_view AS pv (page, views)
            VALUES (%s, 1)
            ON CONFLICT (page) DO UPDATE
                SET views = pv.views + 1
            RETURNING pv.views
            """,
            (page,),
        )
        views: int | None = cur.fetchone()
        if views is None:
            # Возможно, только если триггер или правило подавили запись.
            raise RuntimeError(f"просмотр страницы {page!r} не был записан")

    # Значение возвращается только после успешного COMMIT.
    return views
