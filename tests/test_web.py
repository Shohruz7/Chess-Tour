import re

from conftest import form_post, games

OPEN_ID = 2


def test_public_pages(client):
    for url in ["/tournaments", "/tournaments/1", f"/tournaments/{OPEN_ID}", "/login", "/signup"]:
        assert client.get(url).status_code == 200, url
    assert client.get("/").status_code == 302
    assert client.get("/me/games").status_code == 302  # login redirect


def test_error_page(client):
    r = client.get("/tournaments/999")
    assert r.status_code == 404 and b"Back to tournaments" in r.data


def test_signup_and_login_with_csrf(client):
    r = form_post(client, "/signup", full_name="New Person", username="newbie", password="secret12")
    assert r.status_code == 302
    assert b"New Person" in client.get("/tournaments").data
    assert form_post(client, "/logout").status_code == 302
    assert form_post(client, "/login", username="newbie", password="secret12").status_code == 302


def test_csrf_required(client):
    assert client.post("/login", data={"username": "director", "password": "demo1234"}).status_code == 400
    with client.session_transaction() as s:
        s["csrf_token"] = "right"
    bad = client.post("/login", data={"username": "director", "password": "demo1234", "csrf_token": "wrong"})
    assert bad.status_code == 400


def test_forms_render_csrf_token(login):
    p = login("player4")
    html = p.get(f"/tournaments/{OPEN_ID}").get_data(as_text=True)
    assert re.search(r'name="csrf_token" value="\w+"', html)


def test_logout_requires_post(login):
    assert login("player1").get("/logout").status_code == 405


def test_register_through_form(login):
    p4 = login("player4")
    form_post(p4, f"/tournaments/{OPEN_ID}/register")
    assert b"chip joined" in p4.get("/tournaments").data


def test_new_tournament_tab_for_everyone(login):
    assert b"New tournament" in login("player1").get("/tournaments").data
    assert login("player1").get("/tournaments/new").status_code == 200


def test_confirm_page_flow(login):
    d, p1 = login("director"), login("player1")
    form_post(d, f"/tournaments/{OPEN_ID}/start")
    gid = games(d, OPEN_ID)[0]["game_id"]
    page = d.get(f"/tournaments/{OPEN_ID}").get_data(as_text=True)
    assert f"/games/{gid}/confirm?result=1-0" in page

    r = d.get(f"/games/{gid}/confirm?result=1-0")
    assert r.status_code == 200 and b"Confirm result" in r.data and b"White wins" in r.data
    assert p1.get(f"/games/{gid}/confirm?result=1-0").status_code == 403
    assert d.get(f"/games/{gid}/confirm?result=9-9").status_code == 302
    assert d.get(f"/games/9999/confirm?result=1-0").status_code == 404
    assert games(d, OPEN_ID)[0]["result"] is None  # viewing the confirm page saves nothing

    assert form_post(d, f"/games/{gid}/result", result="1-0").status_code == 302
    assert games(d, OPEN_ID)[0]["result"] == "1-0"
    assert d.get(f"/games/{gid}/confirm?result=0-1").status_code == 302  # already recorded


def test_champion_banner(client):
    html = client.get("/tournaments/1").get_data(as_text=True)
    assert "Champion" in html


def test_past_date_rejected_in_form(login):
    p1 = login("player1")
    r = form_post(p1, "/tournaments/new", name="Old", event_date="2000-01-01",
                  venue_name="Somewhere", capacity="4")
    assert r.status_code == 200 and b"cannot be in the past" in r.data


def test_login_redirect_keeps_query_string(client):
    r = client.get("/games/1/confirm?result=1-0")
    assert r.status_code == 302
    assert "next=/games/1/confirm?result%3D1-0" in r.headers["Location"]
    r = form_post(client, "/login?next=/games/1/confirm?result%3D1-0", username="director", password="demo1234")
    assert r.headers["Location"] == "/games/1/confirm?result=1-0"


def test_tournaments_tab_active_on_confirm_page(login):
    d = login("director")
    form_post(d, f"/tournaments/{OPEN_ID}/start")
    gid = games(d, OPEN_ID)[0]["game_id"]
    html = d.get(f"/games/{gid}/confirm?result=1-0").get_data(as_text=True)
    assert 'class="tab active" href="/tournaments"' in html


def test_zero_scores_are_floats(client):
    assert all(isinstance(s["score"], float) for s in client.get(f"/api/tournaments/{OPEN_ID}/standings").get_json())
