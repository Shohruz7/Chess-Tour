-- Standings for one tournament (:tournament_id). Ties share a rank.
SELECT RANK() OVER (ORDER BY COALESCE(SUM(pg.points),0.0) DESC) AS place,
       p.full_name,
       COALESCE(SUM(pg.points),0.0) AS score,
       COUNT(pg.points)           AS games_played
FROM registration reg
JOIN player p ON p.player_id = reg.player_id
LEFT JOIN player_game pg ON pg.player_id = p.player_id AND pg.tournament_id = reg.tournament_id
WHERE reg.tournament_id = :tournament_id AND reg.withdrawn = 0
GROUP BY p.player_id
ORDER BY place, p.full_name;

-- A player's own games (:player_id), with opponent and color
SELECT t.name AS tournament, r.round_no,
       CASE WHEN g.white_id = :player_id THEN 'White' ELSE 'Black' END AS color,
       o.full_name AS opponent, g.result
FROM game g
JOIN round r ON r.round_id = g.round_id
JOIN tournament t ON t.tournament_id = r.tournament_id
JOIN player o ON o.player_id = CASE WHEN g.white_id = :player_id THEN g.black_id ELSE g.white_id END
WHERE :player_id IN (g.white_id, g.black_id)
ORDER BY t.event_date DESC, r.round_no;

-- Open tournaments with seats left, and whether :player_id already joined
SELECT t.tournament_id, t.name, t.event_date, v.name AS venue,
       v.capacity - COUNT(CASE WHEN reg.withdrawn = 0 THEN 1 END) AS seats_left,
       MAX(CASE WHEN reg.player_id = :player_id AND reg.withdrawn = 0 THEN 1 ELSE 0 END) AS joined
FROM tournament t
JOIN venue v ON v.venue_id = t.venue_id
LEFT JOIN registration reg ON reg.tournament_id = t.tournament_id
WHERE t.status = 'open'
GROUP BY t.tournament_id;

-- Players who registered but have not played anyone yet (EXCEPT demo)
SELECT player_id FROM registration WHERE tournament_id = :tournament_id AND withdrawn = 0
EXCEPT
SELECT player_id FROM player_game WHERE tournament_id = :tournament_id;

-- Same idea with a subquery: NOT EXISTS instead of EXCEPT
SELECT p.player_id, p.full_name
FROM registration reg
JOIN player p ON p.player_id = reg.player_id
WHERE reg.tournament_id = :tournament_id AND reg.withdrawn = 0
  AND NOT EXISTS (SELECT 1 FROM player_game pg
                  WHERE pg.player_id = reg.player_id AND pg.tournament_id = reg.tournament_id)
ORDER BY p.full_name;

-- All tournaments with director name (2nd relationship to player), seats left (correlated subquery)
-- and whether :player_id is registered (EXISTS)
SELECT t.tournament_id, t.name, t.event_date, t.num_rounds, t.status,
       d.full_name AS director_name, v.name AS venue, v.capacity,
       v.capacity - (SELECT COUNT(*) FROM registration r
                     WHERE r.tournament_id = t.tournament_id AND r.withdrawn = 0) AS seats_left,
       EXISTS (SELECT 1 FROM registration r
               WHERE r.tournament_id = t.tournament_id AND r.player_id = :player_id
                 AND r.withdrawn = 0) AS joined
FROM tournament t
JOIN player d ON d.player_id = t.director_id
JOIN venue v  ON v.venue_id = t.venue_id
ORDER BY t.event_date DESC;

-- Games of one tournament with both player names (join to player twice: white and black)
SELECT r.round_no, w.full_name AS white, b.full_name AS black, g.result
FROM game g
JOIN round r  ON r.round_id = g.round_id
JOIN player w ON w.player_id = g.white_id
JOIN player b ON b.player_id = g.black_id
WHERE r.tournament_id = :tournament_id
ORDER BY r.round_no, g.game_id;

-- Find an existing venue by name, case-insensitive (reused when a tournament is created)
SELECT * FROM venue WHERE lower(name) = lower(:name);
