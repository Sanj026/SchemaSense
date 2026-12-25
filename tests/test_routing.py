import pytest

from app.services.routing import route_query


def test_routing_decisions():
    assert route_query(valid=True, ambiguous=True, score=1).action == "clarify"
    assert route_query(valid=False, ambiguous=False, score=1).action == "escalate"
    assert route_query(valid=True, ambiguous=False, score=0.5).action == "escalate"
    assert route_query(valid=True, ambiguous=False, score=0.9).action == "answer"


def test_invalid_score():
    with pytest.raises(ValueError):
        route_query(valid=True, ambiguous=False, score=2)
