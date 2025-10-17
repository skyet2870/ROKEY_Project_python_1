import sqlite3
from utils.config import DB_PATH

def get_conn():
    return sqlite3.connect(DB_PATH)

def init_schema():
    with get_conn() as conn:
        c = conn.cursor()
        # 이미지 로그(원래 있던 테이블 + 인덱스)
        c.execute("""
        CREATE TABLE IF NOT EXISTS image_logs(
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            image BLOB,
            prompt TEXT,
            response TEXT,
            timestamp DATETIME DEFAULT CURRENT_TIMESTAMP
        )
        """)
        # 보드게임 메타
        c.execute("""
        CREATE TABLE IF NOT EXISTS games(
            bgg_id INTEGER PRIMARY KEY,
            title TEXT,
            min_players INTEGER,
            max_players INTEGER,
            playing_time INTEGER,
            min_age INTEGER,
            rating REAL,
            categories TEXT,
            mechanics TEXT,
            thumbnail TEXT,
            image TEXT
        )
        """)
        # 히스토리
        c.execute("""
        CREATE TABLE IF NOT EXISTS history(
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            bgg_id INTEGER,
            raw_ocr TEXT,
            raw_vision TEXT,
            chosen_title TEXT,
            created_at DATETIME DEFAULT CURRENT_TIMESTAMP
        )
        """)
        # 즐겨찾기
        c.execute("""
        CREATE TABLE IF NOT EXISTS favorites(
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            bgg_id INTEGER,
            created_at DATETIME DEFAULT CURRENT_TIMESTAMP
        )
        """)
        conn.commit()

def upsert_game(meta: dict):
    with get_conn() as conn:
        c = conn.cursor()
        c.execute("""
        INSERT INTO games(bgg_id, title, min_players, max_players, playing_time, min_age, rating,
                          categories, mechanics, thumbnail, image)
        VALUES(?,?,?,?,?,?,?,?,?,?,?)
        ON CONFLICT(bgg_id) DO UPDATE SET
            title=excluded.title,
            min_players=excluded.min_players,
            max_players=excluded.max_players,
            playing_time=excluded.playing_time,
            min_age=excluded.min_age,
            rating=excluded.rating,
            categories=excluded.categories,
            mechanics=excluded.mechanics,
            thumbnail=excluded.thumbnail,
            image=excluded.image
        """, (
            meta.get("bgg_id"),
            meta.get("title"),
            meta.get("min_players"),
            meta.get("max_players"),
            meta.get("playing_time"),
            meta.get("min_age"),
            meta.get("rating_average"),
            ",".join(meta.get("categories", [])),
            ",".join(meta.get("mechanics", [])),
            meta.get("thumbnail"),
            meta.get("image"),
        ))
        conn.commit()
