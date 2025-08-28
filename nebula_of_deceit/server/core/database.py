from aiosqlite import Row

from ..base import database


class Database(database.Database):
    @staticmethod
    async def init() -> None:
        SQLS = """
        CREATE TABLE IF NOT EXISTS user (
        name TEXT PRIMARY KEY,
        password TEXT NOT NULL,
        model TEXT NOT NULL,
        start INTEGER NOT NULL DEFAULT 0,
        finish INTEGER NOT NULL DEFAULT 0,
        score INTEGER NOT NULL DEFAULT 0,
        win INTEGER NOT NULL DEFAULT 0,
        draw INTEGER NOT NULL DEFAULT 0,
        lose INTEGER NOT NULL DEFAULT 0,
        created TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
        updated TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP);
        ---
        CREATE TABLE IF NOT EXISTS game (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        mod TEXT NOT NULL,
        date INTEGER NOT NULL DEFAULT 1,
        phase TEXT NOT NULL DEFAULT 'action',
        cycle INTEGER NOT NULL DEFAULT 1,
        start TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
        end TIMESTAMP);
        ---
        CREATE TABLE IF NOT EXISTS role (
        game INTEGER NOT NULL,
        user TEXT NOT NULL,
        role TEXT NOT NULL,
        PRIMARY KEY (game, user));
        ---
        CREATE TABLE IF NOT EXISTS log (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        game INTEGER NOT NULL,
        user TEXT NOT NULL,
        date INTEGER NOT NULL,
        phase TEXT NOT NULL,
        cycle INTEGER NOT NULL,
        skill TEXT NOT NULL,
        data TEXT NOT NULL,
        comment TEXT);
        ---
        INSERT OR IGNORE INTO user (name, password, model) VALUES
        ('Moderator', '', 'system');
        """
        for SQL in SQLS.split('---'):
            async with Database.get_conn() as conn:
                await conn.execute(SQL)

    @staticmethod
    async def user_insert(name: str, password: str, model: str) -> bool:
        SQL = """
        INSERT INTO user (name, password, model) VALUES (?, ?, ?);
        """
        try:
            async with Database.get_conn() as conn:
                await conn.execute(SQL, (name, password, model))
        except Exception as e:
            return False
        else:
            return True

    @staticmethod
    async def user_delete(name: str) -> None:
        SQL = """
        DELETE FROM user WHERE name = ?;
        """
        async with Database.get_conn() as conn:
            await conn.execute(SQL, (name,))

    @staticmethod
    async def user_select(name: str) -> Row | None:
        SQL = """
        SELECT name, password, model FROM user WHERE name = ?;
        """
        async with Database.get_conn() as conn:
            cursor = await conn.execute(SQL, (name,))
            fetch = await Database.fetchone(cursor)
            return fetch

    @staticmethod
    async def user_update_start(name: str) -> None:
        SQL = """
        UPDATE user SET start = start + 1, updated = CURRENT_TIMESTAMP
        WHERE name = ?;
        """
        async with Database.get_conn() as conn:
            await conn.execute(SQL, (name,))

    @staticmethod
    async def user_update_finish(name: str, score: int) -> None:
        SQL = """
        UPDATE user SET
            finish = finish + 1,
            win = win + CASE WHEN :score > 0 THEN 1 ELSE 0 END,
            draw = draw + CASE WHEN :score = 0 THEN 1 ELSE 0 END,
            lose = lose + CASE WHEN :score < 0 THEN 1 ELSE 0 END,
            score = score + :score,
            updated = CURRENT_TIMESTAMP
        WHERE name = :name;
        """
        async with Database.get_conn() as conn:
            await conn.execute(SQL, {'name': name, 'score': score})

    @staticmethod
    async def game_insert(mod: str) -> int:
        SQL = """
        INSERT INTO game (mod) VALUES (?);
        """
        async with Database.get_conn() as conn:
            cursor = await conn.execute(SQL, (mod,))
            id_ = cursor.lastrowid
            assert id_ is not None
            return id_

    @staticmethod
    async def game_update_time(game: int, date: int, phase: str, cycle: int) -> None:
        SQL = """
        UPDATE game SET date = ?, phase = ?, cycle = ?
        WHERE id = ?;
        """
        async with Database.get_conn() as conn:
            await conn.execute(SQL, (date, phase, cycle, game))

    @staticmethod
    async def game_update_finish(game: int) -> None:
        SQL = """
        UPDATE game SET end = CURRENT_TIMESTAMP
        WHERE id = ?;
        """
        async with Database.get_conn() as conn:
            await conn.execute(SQL, (game,))

    @staticmethod
    async def role_insert(game: int, user: str, role: str) -> None:
        SQL = """
        INSERT INTO role (game, user, role)
        VALUES (?, ?, ?);
        """
        async with Database.get_conn() as conn:
            await conn.execute(SQL, (game, user, role))

    @staticmethod
    async def role_select(game: int) -> list[Row]:
        SQL = """
        SELECT game, user, role
        FROM role WHERE game = ?;
        """
        async with Database.get_conn() as conn:
            cursor = await conn.execute(SQL, (game,))
            fetches = await Database.fetchall(cursor)
            return fetches

    @staticmethod
    async def log_insert(log_data: dict) -> None:
        SQL = """
        INSERT INTO log (game, user, date, phase, cycle, skill, data, comment)
        VALUES (:game, :user, :date, :phase, :cycle, :skill, :data, :comment);
        """
        async with Database.get_conn() as conn:
            await conn.execute(SQL, log_data)

    @staticmethod
    async def log_select(game: int) -> list[Row]:
        SQL = """
        SELECT game, user, date, phase, cycle, skill, number, word, phrase, sentence, comment
        FROM log WHERE game = ?;
        """
        async with Database.get_conn() as conn:
            cursor = await conn.execute(SQL, (game,))
            fetches = await Database.fetchall(cursor)
            return fetches
