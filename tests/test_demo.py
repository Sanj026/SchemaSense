from sqlalchemy import inspect

from app.services.demo_database import demo_engine
from app.services.sql_policy import execute_read_query


def test_demo_schema_and_queries():
    engine = demo_engine()
    assert set(inspect(engine).get_table_names()) == {"artists", "albums", "tracks"}
    assert execute_read_query(
        engine, "SELECT artists.name FROM artists JOIN albums ON artists.artist_id = albums.artist_id ORDER BY artists.name"
    ) == [{"name": "North"}, {"name": "South"}]
