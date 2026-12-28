-- One row each time a customer is credited.
-- There is no unique rule on event_id on purpose: if our code credits an event
-- twice, the experiment has to see it.
CREATE TABLE IF NOT EXISTS credits (
    id          bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    event_id    text NOT NULL,
    customer    text NOT NULL,
    amount      integer NOT NULL,
    created_at  timestamptz NOT NULL DEFAULT now()
);

-- What we believe about each customer's subscription.
CREATE TABLE IF NOT EXISTS subscriptions (
    customer  text PRIMARY KEY,
    seats     integer NOT NULL
);

-- Used only by the "check first" approach.
CREATE TABLE IF NOT EXISTS seen_events (
    id  text PRIMARY KEY
);

-- Every event is written here before we answer the sender.
CREATE TABLE IF NOT EXISTS inbox (
    id            text PRIMARY KEY,
    payload       jsonb NOT NULL,
    status        text NOT NULL DEFAULT 'waiting' CHECK (status IN ('waiting', 'done', 'set_aside')),
    attempts      integer NOT NULL DEFAULT 0,
    run_after     timestamptz NOT NULL DEFAULT now(),
    locked_until  timestamptz,
    last_error    text,
    received_at   timestamptz NOT NULL DEFAULT now()
);

CREATE INDEX IF NOT EXISTS inbox_waiting ON inbox (run_after) WHERE status = 'waiting';
