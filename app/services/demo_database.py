"""Deterministic, synthetic in-memory demonstration database."""
from functools import lru_cache
from sqlalchemy import create_engine
from sqlalchemy.pool import StaticPool


@lru_cache(maxsize=1)
def demo_engine():
    engine = create_engine(
        "sqlite://", poolclass=StaticPool,
        connect_args={"check_same_thread": False},
    )
    with engine.begin() as conn:
        for statement in [
            "CREATE TABLE artists (artist_id INTEGER PRIMARY KEY, name TEXT)",
            "CREATE TABLE albums (album_id INTEGER PRIMARY KEY, title TEXT, artist_id INTEGER REFERENCES artists(artist_id))",
            "CREATE TABLE tracks (track_id INTEGER PRIMARY KEY, name TEXT, album_id INTEGER REFERENCES albums(album_id), milliseconds INTEGER, unit_price NUMERIC)",
            "INSERT INTO artists VALUES (1, 'North'), (2, 'South')",
            "INSERT INTO albums VALUES (1, 'Dawn', 1), (2, 'Dusk', 2)",
            "INSERT INTO tracks VALUES (1, 'Light', 1, 180000, 0.99), (2, 'Shade', 2, 210000, 1.49)",
        ]:
            conn.exec_driver_sql(statement)
    return engine
