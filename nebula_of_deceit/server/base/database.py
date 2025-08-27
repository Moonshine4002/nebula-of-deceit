from aiosqlite import Connection, Cursor, Row, connect
from collections.abc import AsyncGenerator
from contextlib import asynccontextmanager

from ...common.log import log


class Database:
    @staticmethod
    @asynccontextmanager
    async def get_conn() -> AsyncGenerator[Connection, None]:
        conn = await connect('data.db')
        conn.row_factory = Row
        try:
            yield conn
            await conn.commit()
        except Exception as e:
            log(f'Error: {e}')
            await conn.rollback()
            raise
        finally:
            await conn.close()

    @staticmethod
    @asynccontextmanager
    async def get_cursor(sql: str, para: tuple = ()) -> AsyncGenerator[Cursor, None]:
        async with connect('data.db') as conn:
            conn.row_factory = Row
            try:
                async with conn.execute(sql, para) as cursor:
                    yield cursor
                await conn.commit()
            except Exception as e:
                log(f'Error: {e}')
                await conn.rollback()
                raise

    @staticmethod
    async def fetchall(cursor: Cursor) -> list[Row]:
        fetches = await cursor.fetchall()
        return list(fetches)

    @staticmethod
    async def fetchone(cursor: Cursor) -> Row | None:
        fetch = await cursor.fetchone()
        return fetch

    @staticmethod
    async def init() -> None:
        ...
