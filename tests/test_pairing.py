from collections import Counter
from itertools import combinations

import pytest

from pairing import assign_colors, round_robin


@pytest.mark.parametrize("n", range(2, 11))
def test_every_pair_plays_once(n):
    ids = list(range(1, n + 1))
    rounds = assign_colors(round_robin(ids))
    assert len(rounds) == (n - 1 if n % 2 == 0 else n)
    played = Counter(frozenset(g) for rnd in rounds for g in rnd)
    assert set(played) == {frozenset(p) for p in combinations(ids, 2)}
    assert all(c == 1 for c in played.values())


@pytest.mark.parametrize("n", range(2, 11))
def test_nobody_plays_twice_in_a_round(n):
    for rnd in assign_colors(round_robin(range(1, n + 1))):
        seen = [p for g in rnd for p in g]
        assert len(seen) == len(set(seen))


def test_odd_count_one_bye_per_round():
    ids = [1, 2, 3, 4, 5]
    for rnd in round_robin(ids):
        assert len(rnd) == 2  # 4 of 5 players play, one sits out


@pytest.mark.parametrize("n", [4, 6, 8])
def test_colors_are_balanced(n):
    whites = Counter(w for rnd in assign_colors(round_robin(range(1, n + 1))) for w, _ in rnd)
    counts = [whites.get(p, 0) for p in range(1, n + 1)]
    assert max(counts) - min(counts) <= 1
