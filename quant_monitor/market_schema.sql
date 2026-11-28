CREATE TABLE IF NOT EXISTS room (
    name text PRIMARY KEY, start_day date NOT NULL
);
CREATE TABLE IF NOT EXISTS instruments (
    symbol text PRIMARY KEY, units_per_price integer NOT NULL CHECK (units_per_price > 0)
);
CREATE TABLE IF NOT EXISTS market_files (
    symbol text REFERENCES instruments, day date, side text CHECK (side IN ('BID','ASK')),
    url text NOT NULL, sha256 text NOT NULL, bars integer NOT NULL,
    fetched timestamptz NOT NULL DEFAULT now(), recheck timestamptz NOT NULL,
    PRIMARY KEY(symbol,day,side)
);
-- Prices are stored in the original integer units, without rounding.
CREATE TABLE IF NOT EXISTS market_minutes (
    symbol text REFERENCES instruments, at timestamptz, side text CHECK (side IN ('BID','ASK')),
    open_units integer NOT NULL, high_units integer NOT NULL, low_units integer NOT NULL,
    close_units integer NOT NULL, quote_volume real NOT NULL CHECK (quote_volume > 0),
    PRIMARY KEY (symbol,at,side)
);
CREATE OR REPLACE VIEW prices AS SELECT symbol, at, side,
    open_units::numeric/units_per_price AS open, high_units::numeric/units_per_price AS high,
    low_units::numeric/units_per_price AS low, close_units::numeric/units_per_price AS close,
    quote_volume FROM market_minutes JOIN instruments USING(symbol);

CREATE TABLE IF NOT EXISTS histdata_files (
    symbol text REFERENCES instruments, month date, url text NOT NULL, sha256 text NOT NULL,
    bars integer NOT NULL, checked timestamptz NOT NULL DEFAULT now(),
    PRIMARY KEY(symbol,month)
);
CREATE TABLE IF NOT EXISTS histdata_bid (
    symbol text REFERENCES instruments, at timestamptz,
    open numeric NOT NULL, high numeric NOT NULL, low numeric NOT NULL, close numeric NOT NULL,
    PRIMARY KEY(symbol,at)
);
ALTER TABLE histdata_files ADD COLUMN IF NOT EXISTS conflicting_minutes integer NOT NULL DEFAULT 0;

CREATE TABLE IF NOT EXISTS room_search_audits (
    observed timestamptz PRIMARY KEY,
    aggregate jsonb NOT NULL
);
