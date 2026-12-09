from conftest import games

FUTURE = "2099-01-01"
OPEN_ID = 2  # seeded "Winter Open": director owns it, player1..3 registered


def new_tournament(c, **kw):
    body = {"name": "Test Cup", "event_date": FUTURE, "venue_name": "Test Hall", "capacity": 8}
    body.update(kw)
    return c.post("/api/tournaments", json=body)


def test_public_reads(client):
    assert client.get("/api/tournaments").status_code == 200
    standings = client.get("/api/tournaments/1/standings").get_json()
    assert [s["place"] for s in standings] == sorted(s["place"] for s in standings)
    assert client.get("/api/tournaments/1/games").status_code == 200
    assert client.get("/api/tournaments/999").status_code == 404


def test_login_required(client):
    assert client.post(f"/api/tournaments/{OPEN_ID}/start").status_code == 401
    assert client.get("/api/me/games").status_code == 401
    assert client.post("/api/login", json={"username": "director", "password": "nope"}).status_code == 401


def test_full_lifecycle(login):
    d, p4 = login("director"), login("player4")
    assert p4.post(f"/api/tournaments/{OPEN_ID}/register").status_code == 201
    r = d.post(f"/api/tournaments/{OPEN_ID}/start")
    assert r.status_code == 200 and r.get_json()["num_rounds"] == 3
    gs = games(d, OPEN_ID)
    assert len(gs) == 6
    assert d.post(f"/api/tournaments/{OPEN_ID}/close").status_code == 409  # results missing
    for g in gs:
        assert d.put(f"/api/games/{g['game_id']}/result", json={"result": "1-0"}).status_code == 200
    assert d.put(f"/api/games/{gs[0]['game_id']}/result", json={"result": "0-1"}).status_code == 409
    assert d.post(f"/api/tournaments/{OPEN_ID}/close").status_code == 200
    assert d.get(f"/api/tournaments/{OPEN_ID}").get_json()["status"] == "completed"
    mine = [g for g in p4.get("/api/me/games").get_json() if g["tournament_id"] == OPEN_ID]
    assert len(mine) == 3  # player4 also has 3 games from the seeded Fall Classic


def test_only_the_director_manages(login):
    d, p1, p2 = login("director"), login("player1"), login("player2")
    assert p1.post(f"/api/tournaments/{OPEN_ID}/start").status_code == 403
    assert d.post(f"/api/tournaments/{OPEN_ID}/start").status_code == 200
    gid = games(d, OPEN_ID)[0]["game_id"]
    assert p2.put(f"/api/games/{gid}/result", json={"result": "1-0"}).status_code == 403
    assert p1.post(f"/api/tournaments/{OPEN_ID}/close").status_code == 403


def test_any_user_can_create_and_direct(login):
    p1, p2 = login("player1"), login("player2")
    r = new_tournament(p1)
    assert r.status_code == 201
    tid = r.get_json()["tournament_id"]
    assert p1.post(f"/api/tournaments/{tid}/register").status_code == 403  # own tournament
    assert p2.post(f"/api/tournaments/{tid}/register").status_code == 201
    assert p1.post(f"/api/tournaments/{tid}/start").status_code == 409  # only 1 player
    assert login("player3").post(f"/api/tournaments/{tid}/register").status_code == 201
    assert p2.post(f"/api/tournaments/{tid}/start").status_code == 403
    assert p1.post(f"/api/tournaments/{tid}/start").status_code == 200
    assert p1.post(f"/api/tournaments/{tid}/start").status_code == 409  # double start


def test_register_withdraw_rejoin(login):
    p4 = login("player4")
    url = f"/api/tournaments/{OPEN_ID}/register"
    assert p4.post(url).status_code == 201
    assert p4.post(url).status_code == 409
    assert p4.delete(url).status_code == 200
    assert p4.delete(url).status_code == 409
    assert p4.post(url).status_code == 201


def test_capacity_and_rejoin_when_full(login):
    p1 = login("player1")
    tid = new_tournament(p1, venue_name="Tiny Room", capacity=2).get_json()["tournament_id"]
    a, b, c = login("player2"), login("player3"), login("player4")
    url = f"/api/tournaments/{tid}/register"
    assert a.post(url).status_code == 201
    assert b.post(url).status_code == 201
    assert c.post(url).status_code == 409  # trigger: full
    assert b.delete(url).status_code == 200
    assert c.post(url).status_code == 201
    assert b.post(url).status_code == 409  # rejoin is an UPDATE: app checks seats


def test_odd_player_count(login):
    d = login("director")  # Winter Open has 3 players
    assert d.post(f"/api/tournaments/{OPEN_ID}/start").get_json()["num_rounds"] == 3
    assert len(games(d, OPEN_ID)) == 3


def test_create_validation(login):
    p1 = login("player1")
    assert new_tournament(p1, name="").status_code == 400
    assert new_tournament(p1, event_date="not-a-date").status_code == 400
    assert new_tournament(p1, event_date="2000-01-01").status_code == 400
    assert new_tournament(p1, capacity=0).status_code == 400
    assert new_tournament(p1, venue_name="").status_code == 400
    assert p1.post("/api/tournaments", data="x").status_code == 400


def test_venue_reuse(login):
    p1 = login("player1")
    first = new_tournament(p1, venue_name="My Garage", capacity=6).get_json()
    again = new_tournament(p1, venue_name="my garage", capacity=6).get_json()
    assert first["venue_id"] == again["venue_id"]
    assert new_tournament(p1, venue_name="MY GARAGE", capacity=9).status_code == 409
    assert new_tournament(p1, venue_id=1).status_code == 201


def test_bad_result_and_missing_game(login):
    d = login("director")
    d.post(f"/api/tournaments/{OPEN_ID}/start")
    gid = games(d, OPEN_ID)[0]["game_id"]
    assert d.put(f"/api/games/{gid}/result", json={"result": "2-0"}).status_code == 400
    assert d.put("/api/games/9999/result", json={"result": "1-0"}).status_code == 404


def test_api_unknown_url_is_json(client):
    r = client.get("/api/nope")
    assert r.status_code == 404 and "error" in r.get_json()
