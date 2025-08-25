import aiosqlite
from collections.abc import AsyncGenerator
import contextlib
import typing

from ..common import log
from . import base


class Database:
    @staticmethod
    @contextlib.asynccontextmanager
    async def get_conn() -> AsyncGenerator[aiosqlite.Connection, None]:
        conn = await aiosqlite.connect('data.db')
        try:
            # conn.row_factory = aiosqlite.Row
            yield conn
            await conn.commit()
        except Exception as e:
            log.log(f'Error: {e}')
            await conn.rollback()
        finally:
            await conn.close()

    @staticmethod
    @contextlib.asynccontextmanager
    async def get_cursor(sql: str, para: tuple = ()) -> AsyncGenerator[aiosqlite.Cursor, None]:
        async with aiosqlite.connect('data.db') as conn:
            try:
                async with conn.execute(sql, para) as cursor:
                    yield cursor
                await conn.commit()
            except Exception as e:
                log.log(f'Error: {e}')
                await conn.rollback()

    @staticmethod
    async def fetchall(cursor: aiosqlite.Cursor) -> list[tuple]:
        fetches = await cursor.fetchall()
        if fetches is None:
            return []
        return [tuple(fetch) for fetch in fetches]

    @staticmethod
    async def fetchone(cursor: aiosqlite.Cursor) -> tuple:
        fetch = await cursor.fetchone()
        if fetch is None:
            return ()
        return tuple(fetch)

    @staticmethod
    async def init_db() -> None:
        SQLS = """
        CREATE TABLE IF NOT EXISTS user (
        name TEXT PRIMARY KEY,
        password TEXT NOT NULL,
        model TEXT NOT NULL,
        start INTEGER NOT NULL DEFAULT 0,
        finish INTEGER NOT NULL DEFAULT 0,
        win INTEGER NOT NULL DEFAULT 0,
        draw INTEGER NOT NULL DEFAULT 0,
        lose INTEGER NOT NULL DEFAULT 0,
        created TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
        updated TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP);
        ---
        CREATE TABLE IF NOT EXISTS game (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        date INTEGER NOT NULL DEFAULT 1,
        phase TEXT NOT NULL DEFAULT 'action',
        cycle INTEGER NOT NULL DEFAULT 1,
        start TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
        end TIMESTAMP);
        ---
        CREATE TABLE IF NOT EXISTS role (
        game INTEGER NOT NULL,
        user INTEGER NOT NULL,
        role TEXT NOT NULL,
        PRIMARY KEY (game, user));
        ---
        CREATE TABLE IF NOT EXISTS log (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        game INTEGER NOT NULL,
        user INTEGER NOT NULL,
        date INTEGER NOT NULL,
        phase TEXT NOT NULL,
        cycle INTEGER NOT NULL,
        audience TEXT NOT NULL,
        type TEXT NOT NULL,
        skill TEXT NOT NULL,
        dialogue TEXT,
        seat INTEGER,
        word TEXT,
        comment TEXT);
        ---
        INSERT OR IGNORE INTO user (name, password, model) VALUES
        ('Moderator', '', 'system');
        """
        for SQL in SQLS.split('---'):
            async with Database.get_conn() as conn:
                await conn.execute(SQL)

    @staticmethod
    async def insert_user(name: str, password: str, model: str) -> None:
        SQL = """
        INSERT INTO user (name, password, model) VALUES (?, ?, ?);
        """
        async with Database.get_conn() as conn:
            await conn.execute(SQL, (name, password, model))

    @staticmethod
    async def delete_user(name: str) -> None:
        SQL = """
        DELETE FROM user WHERE name = ?;
        """
        async with Database.get_conn() as conn:
            await conn.execute(SQL, (name,))

    @staticmethod
    async def select_user(name: str) -> tuple:
        SQL = """
        SELECT password, model FROM user WHERE name = ?;
        """
        async with Database.get_conn() as conn:
            cursor = await conn.execute(SQL, (name,))
            fetch = await Database.fetchone(cursor)
            return fetch

    @staticmethod
    async def update_user_start(name: str) -> None:
        SQL = """
        UPDATE user SET start = start + 1, updated = CURRENT_TIMESTAMP
        WHERE name = ?;
        """
        async with Database.get_conn() as conn:
            await conn.execute(SQL, (name,))

    @staticmethod
    async def update_user_finish(name: str, result: typing.Literal['win', 'draw', 'lose']) -> None:
        SQL = f"""
        UPDATE user SET
            finish = finish + 1,
            {result} = {result} + 1,
            updated = CURRENT_TIMESTAMP
        WHERE name = ?;
        """
        async with Database.get_conn() as conn:
            await conn.execute(SQL, (name,))

    @staticmethod
    async def start() -> int:
        SQL = """
        INSERT INTO game DEFAULT VALUES;
        """
        async with Database.get_conn() as conn:
            await conn.execute(SQL)
            cursor = await conn.execute('SELECT last_insert_rowid()')
            fetch = await Database.fetchone(cursor)
            return fetch[0]

    @staticmethod
    async def log(log_data: base.LogData) -> None:
        SQL = """
        INSERT INTO log (game, user, date, phase, cycle, audience, type, skill, dialogue, seat, word, comment)
        VALUES (:game, :user, :date, :phase, :cycle, :audience, :type, :skill, :dialogue, :seat, :word, :comment);
        """
        async with Database.get_conn() as conn:
            await conn.execute(SQL, log_data.__dict__)

    @staticmethod
    async def retrieve(game: int) -> list[base.LogData]:
        SQL = """
        SELECT game, user, date, phase, cycle, audience, type, skill, dialogue, seat, word, comment
        FROM log WHERE game = ?;
        """
        async with Database.get_conn() as conn:
            cursor = await conn.execute(SQL, (game,))
            fetch = await Database.fetchall(cursor)
            return [base.LogData(*f) for f in fetch]
