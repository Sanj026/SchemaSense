from app.services.schema_retrieval import retrieve_tables


def test_ranks_matching_tables():
    schema = {"artists": ["name"], "tracks": ["duration"], "albums": ["title"]}
    assert retrieve_tables("Show artist names", schema, 1)[0][0] == "artists"


def test_stable_ties():
    assert retrieve_tables("unknown", {"b": [], "a": []}, 2) == [("a", 0), ("b", 0)]
