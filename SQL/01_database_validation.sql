
PRAGMA integrity_check;

SELECT name
FROM sqlite_master
WHERE type = 'table';

SELECT COUNT(*) AS total_events
FROM events;

SELECT COUNT(*) AS total_sessions
FROM sessions;

SELECT COUNT(*) AS total_users
FROM users;
