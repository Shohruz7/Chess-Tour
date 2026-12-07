"""Round-robin pairings (circle method). Pure Python, no DB calls."""


def round_robin(player_ids):
    """Return a list of rounds; each round is a list of (a, b) pairs.
    Odd counts get a bye (None) which is dropped, so one player sits out per round."""
    players = list(player_ids)
    if len(players) % 2:
        players.append(None)
    n = len(players)
    rounds = []
    for _ in range(n - 1):
        pairs = []
        for i in range(n // 2):
            a, b = players[i], players[n - 1 - i]
            if a is not None and b is not None:
                pairs.append((a, b))
        rounds.append(pairs)
        # keep first fixed, rotate the rest
        players = [players[0]] + [players[-1]] + players[1:-1]
    return rounds


def assign_colors(rounds):
    """Return rounds of (white, black): White goes to whoever has had fewer Whites."""
    whites = {}
    out = []
    for pairs in rounds:
        rnd = []
        for a, b in pairs:
            wa, wb = whites.get(a, 0), whites.get(b, 0)
            white, black = (b, a) if wb < wa else (a, b)
            whites[white] = whites.get(white, 0) + 1
            whites.setdefault(black, 0)
            rnd.append((white, black))
        out.append(rnd)
    return out


if __name__ == "__main__":
    for n in range(2, 10):
        ids = list(range(1, n + 1))
        rounds = assign_colors(round_robin(ids))
        assert len(rounds) == (n - 1 if n % 2 == 0 else n), n
        seen = set()
        for rnd in rounds:
            used = [p for g in rnd for p in g]
            assert len(used) == len(set(used)), "player twice in a round"
            for w, b in rnd:
                seen.add(frozenset((w, b)))
        assert len(seen) == n * (n - 1) // 2, n
    print("pairing OK")
