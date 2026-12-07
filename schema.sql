PRAGMA foreign_keys = ON;

-- 1. player: every account; role decides what the UI lets you do
CREATE TABLE player (
    player_id     INTEGER PRIMARY KEY,
    username      TEXT NOT NULL UNIQUE,
    password_hash TEXT NOT NULL,
    full_name     TEXT NOT NULL,
    role          TEXT NOT NULL CHECK (role IN ('player','director'))
);

-- 2. venue: where events are held (address/capacity depend on the venue, not the tournament -> 3NF)
CREATE TABLE venue (
    venue_id INTEGER PRIMARY KEY,
    name     TEXT NOT NULL UNIQUE,
    address  TEXT NOT NULL,
    city     TEXT NOT NULL,
    capacity INTEGER NOT NULL CHECK (capacity > 0)
);

-- 3. tournament: run by one director (player row), held at one venue
CREATE TABLE tournament (
    tournament_id INTEGER PRIMARY KEY,
    name          TEXT NOT NULL,
    event_date    TEXT NOT NULL,                      -- ISO 8601: YYYY-MM-DD
    num_rounds    INTEGER NOT NULL CHECK (num_rounds >= 1),
    status        TEXT NOT NULL DEFAULT 'open'
                  CHECK (status IN ('open','in_progress','completed')),
    director_id   INTEGER NOT NULL REFERENCES player(player_id),
    venue_id      INTEGER NOT NULL REFERENCES venue(venue_id)
);

-- 4. registration: player <-> tournament (many-to-many junction)
CREATE TABLE registration (
    registration_id INTEGER PRIMARY KEY,
    tournament_id   INTEGER NOT NULL REFERENCES tournament(tournament_id),
    player_id       INTEGER NOT NULL REFERENCES player(player_id),
    withdrawn       INTEGER NOT NULL DEFAULT 0 CHECK (withdrawn IN (0,1)),
    UNIQUE (tournament_id, player_id)
);

-- 5. round: one per round number in a tournament
CREATE TABLE round (
    round_id      INTEGER PRIMARY KEY,
    tournament_id INTEGER NOT NULL REFERENCES tournament(tournament_id),
    round_no      INTEGER NOT NULL CHECK (round_no >= 1),
    UNIQUE (tournament_id, round_no)
);

-- 6. game: two relationships to player (white_id, black_id); result NULL until played
CREATE TABLE game (
    game_id  INTEGER PRIMARY KEY,
    round_id INTEGER NOT NULL REFERENCES round(round_id),
    white_id INTEGER NOT NULL REFERENCES player(player_id),
    black_id INTEGER NOT NULL REFERENCES player(player_id),
    result   TEXT CHECK (result IN ('1-0','0-1','1/2-1/2')),
    CHECK (white_id <> black_id),
    UNIQUE (round_id, white_id),
    UNIQUE (round_id, black_id)
);

CREATE INDEX idx_registration_tournament ON registration(tournament_id);
CREATE INDEX idx_registration_player     ON registration(player_id);
CREATE INDEX idx_game_round              ON game(round_id);
CREATE INDEX idx_game_white              ON game(white_id);
CREATE INDEX idx_game_black              ON game(black_id);

-- Registration cannot exceed the venue's capacity
CREATE TRIGGER trg_registration_capacity
BEFORE INSERT ON registration
WHEN (SELECT COUNT(*) FROM registration r WHERE r.tournament_id = NEW.tournament_id AND r.withdrawn = 0)
     >= (SELECT v.capacity FROM tournament t JOIN venue v ON v.venue_id = t.venue_id
         WHERE t.tournament_id = NEW.tournament_id)
BEGIN
    SELECT RAISE(ABORT, 'tournament is full');
END;

-- One row per player per game: points are 1 / 0.5 / 0, NULL until the result is in
CREATE VIEW player_game AS
SELECT r.tournament_id, r.round_no, g.game_id, g.white_id AS player_id, g.black_id AS opponent_id,
       CASE g.result WHEN '1-0' THEN 1.0 WHEN '0-1' THEN 0.0 WHEN '1/2-1/2' THEN 0.5 END AS points
FROM game g JOIN round r ON r.round_id = g.round_id
UNION ALL
SELECT r.tournament_id, r.round_no, g.game_id, g.black_id, g.white_id,
       CASE g.result WHEN '0-1' THEN 1.0 WHEN '1-0' THEN 0.0 WHEN '1/2-1/2' THEN 0.5 END
FROM game g JOIN round r ON r.round_id = g.round_id;
