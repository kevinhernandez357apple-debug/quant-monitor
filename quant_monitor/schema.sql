CREATE TABLE IF NOT EXISTS strategies (name text PRIMARY KEY, config jsonb NOT NULL DEFAULT '{}');
INSERT INTO strategies(name) VALUES ('TITAN'), ('SNIPER'), ('KAIROS') ON CONFLICT DO NOTHING;
CREATE TABLE IF NOT EXISTS sources (
    peer bigint PRIMARY KEY, title text NOT NULL, handle text, access_hash bigint NOT NULL,
    strategy text REFERENCES strategies, media boolean NOT NULL DEFAULT false,
    links boolean NOT NULL DEFAULT false, active boolean NOT NULL DEFAULT true,
    baseline integer NOT NULL, activated_at timestamptz NOT NULL DEFAULT now()
);
CREATE TABLE IF NOT EXISTS checkpoints (
    peer bigint PRIMARY KEY REFERENCES sources, last_id integer NOT NULL, checked_at timestamptz
);
CREATE TABLE IF NOT EXISTS messages (
    peer bigint REFERENCES sources, msg integer, published timestamptz NOT NULL,
    received timestamptz NOT NULL, original text, PRIMARY KEY(peer,msg)
);
CREATE TABLE IF NOT EXISTS revisions (
    id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY, peer bigint NOT NULL, msg integer NOT NULL,
    event_at timestamptz NOT NULL, received timestamptz NOT NULL, body text NOT NULL,
    fingerprint text NOT NULL, is_edit boolean NOT NULL, origin text NOT NULL,
    FOREIGN KEY(peer,msg) REFERENCES messages,
    UNIQUE(peer,msg,event_at,fingerprint)
);
CREATE INDEX IF NOT EXISTS rev_latest ON revisions(peer,msg,id DESC);
CREATE TABLE IF NOT EXISTS signals (
    revision bigint PRIMARY KEY REFERENCES revisions, strategy text REFERENCES strategies,
    fields jsonb NOT NULL DEFAULT '{}'
);
CREATE TABLE IF NOT EXISTS attachments (
    revision bigint PRIMARY KEY REFERENCES revisions, telegram_id bigint NOT NULL, kind text NOT NULL,
    name text NOT NULL, size_bytes bigint, mime text
);
CREATE TABLE IF NOT EXISTS notifications (
    id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY, revision bigint NOT NULL REFERENCES revisions,
    part integer NOT NULL, kind text NOT NULL, body text NOT NULL,
    status text NOT NULL DEFAULT 'pending' CHECK(status IN ('pending','sending','sent','uncertain','failed','skipped')),
    attempts integer NOT NULL DEFAULT 0, due timestamptz NOT NULL DEFAULT now(),
    delivered timestamptz, telegram_id bigint, error text, UNIQUE(revision,part)
);
CREATE INDEX IF NOT EXISTS notification_due ON notifications(due,id) WHERE status='pending';
CREATE TABLE IF NOT EXISTS errors (
    id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY, at timestamptz NOT NULL DEFAULT now(),
    component text NOT NULL, category text NOT NULL, peer bigint, notification bigint
);
CREATE TABLE IF NOT EXISTS settings (
    singleton boolean PRIMARY KEY DEFAULT true CHECK(singleton), paused boolean NOT NULL DEFAULT false,
    bot_offset bigint NOT NULL DEFAULT 0, bot_after timestamptz
);
INSERT INTO settings(singleton) VALUES(true) ON CONFLICT DO NOTHING;
CREATE OR REPLACE VIEW latency AS
SELECT r.id AS revision, r.origin, r.peer, r.msg,
extract(epoch from r.received-r.event_at) AS acquisition_s,
extract(epoch from min(n.delivered)-r.received) AS delivery_s,
extract(epoch from min(n.delivered)-r.event_at) AS total_s
FROM revisions r LEFT JOIN notifications n ON n.revision=r.id AND n.kind='text' AND n.part=0
GROUP BY r.id;
CREATE TABLE IF NOT EXISTS source_requests (
    id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY, options jsonb NOT NULL, result text
);
ALTER TABLE attachments ADD COLUMN IF NOT EXISTS payload bytea;
ALTER TABLE settings ADD COLUMN IF NOT EXISTS last_owner_command text;
ALTER TABLE settings ADD COLUMN IF NOT EXISTS command_delivered timestamptz;
ALTER TABLE settings ADD COLUMN IF NOT EXISTS room_links_since timestamptz;
CREATE TABLE IF NOT EXISTS link_rooms (
    peer bigint PRIMARY KEY CHECK (peer < -1000000000000),
    name text NOT NULL UNIQUE, latest integer NOT NULL CHECK (latest > 0),
    alert_floor integer NOT NULL DEFAULT 0
);
CREATE TABLE IF NOT EXISTS room_alerts (
    id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    peer bigint NOT NULL REFERENCES link_rooms, msg integer NOT NULL CHECK (msg > 0),
    published timestamptz NOT NULL, received timestamptz NOT NULL DEFAULT clock_timestamp(),
    status text NOT NULL DEFAULT 'pending'
        CHECK(status IN ('pending','sending','sent','failed','uncertain','skipped')),
    due timestamptz NOT NULL DEFAULT now(), attempts integer NOT NULL DEFAULT 0,
    error text, telegram_id bigint, delivered timestamptz, UNIQUE(peer,msg)
);
CREATE INDEX IF NOT EXISTS room_alert_due ON room_alerts(due,id) WHERE status='pending';
