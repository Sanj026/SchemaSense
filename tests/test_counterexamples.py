from math import comb
from pathlib import Path

from app.counterexamples import experiment, render


def test_exhaustive_search():
    cases = experiment()["cases"]
    assert len({ids for ids, _ in cases}) == len(cases) == comb(13, 5)
    assert all(a == b for _, values in cases for a, b in values[-1:])
    assert all(len(ids) >= 2 for ids, values in cases if values[2][0] != values[2][1])
    lookup = dict(cases)
    assert lookup[0, 0, 5][0] == [1, 1]
    assert lookup[0, 4, 5][0] == [1, 2]
    assert lookup[(0,)][0] == [0, 1]
    assert lookup[0, 2][2] == [25, 40]
    witnesses = [ids for ids, values in cases if all(a != b for a, b in values[:-1])]
    assert min(map(len, witnesses)) == 4


def test_published_lab_matches_sqlite():
    assert Path("docs/index.html").read_text().strip() == render().strip()
