-- ─── Extensions ────────────────────────────────────────────────────────────────
CREATE EXTENSION IF NOT EXISTS "pgcrypto";

-- ─── USERS ─────────────────────────────────────────────────────────────────────
CREATE TABLE IF NOT EXISTS users (
    user_id       UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    email         VARCHAR(320) UNIQUE NOT NULL,
    password_hash TEXT NOT NULL,
    full_name     VARCHAR(255) NOT NULL,
    phone         VARCHAR(20),
    is_active     BOOLEAN DEFAULT TRUE,
    created_at    TIMESTAMPTZ DEFAULT NOW(),
    updated_at    TIMESTAMPTZ DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_users_email ON users(email);

-- ─── EVENTS ────────────────────────────────────────────────────────────────────
CREATE TABLE IF NOT EXISTS events (
    event_id      UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    organiser_id  UUID NOT NULL REFERENCES users(user_id),
    name          VARCHAR(255) NOT NULL,
    description   TEXT,
    venue         VARCHAR(255),
    city          VARCHAR(100),
    event_date    TIMESTAMPTZ NOT NULL,
    status        VARCHAR(20) NOT NULL DEFAULT 'DRAFT'
                  CHECK (status IN ('DRAFT','ON_SALE','SOLD_OUT','CANCELLED')),
    total_seats   INTEGER NOT NULL DEFAULT 0,
    available_seats INTEGER NOT NULL DEFAULT 0,
    search_vector TSVECTOR GENERATED ALWAYS AS
                  (to_tsvector('english', name || ' ' || COALESCE(description, '') || ' ' || COALESCE(venue, '') || ' ' || COALESCE(city, ''))) STORED,
    created_at    TIMESTAMPTZ DEFAULT NOW(),
    updated_at    TIMESTAMPTZ DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_events_status_date ON events(status, event_date);
CREATE INDEX IF NOT EXISTS idx_events_city_date   ON events(city, event_date);
CREATE INDEX IF NOT EXISTS idx_events_search      ON events USING GIN(search_vector);
CREATE INDEX IF NOT EXISTS idx_events_organiser   ON events(organiser_id);

-- ─── SEATS ─────────────────────────────────────────────────────────────────────
CREATE TABLE IF NOT EXISTS seats (
    seat_id         UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    event_id        UUID NOT NULL REFERENCES events(event_id) ON DELETE CASCADE,
    section         VARCHAR(20),
    row_label       VARCHAR(10),
    seat_number     INTEGER,
    category        VARCHAR(20) NOT NULL DEFAULT 'STANDARD'
                    CHECK (category IN ('STANDARD','PREMIUM','VIP')),
    price           NUMERIC(10,2) NOT NULL,
    status          VARCHAR(20) NOT NULL DEFAULT 'AVAILABLE'
                    CHECK (status IN ('AVAILABLE','HELD','BOOKED','DISABLED')),
    held_by         UUID REFERENCES users(user_id),
    hold_expires_at TIMESTAMPTZ,
    version         INTEGER NOT NULL DEFAULT 0,
    created_at      TIMESTAMPTZ DEFAULT NOW(),
    updated_at      TIMESTAMPTZ DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_seats_event_status    ON seats(event_id, status);
-- Partial index covering only available seats — the most queried subset
CREATE INDEX IF NOT EXISTS idx_seats_available       ON seats(event_id) WHERE status = 'AVAILABLE';
CREATE INDEX IF NOT EXISTS idx_seats_hold_expiry     ON seats(hold_expires_at) WHERE status = 'HELD';

-- ─── HOLDS ─────────────────────────────────────────────────────────────────────
CREATE TABLE IF NOT EXISTS holds (
    hold_id     UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id     UUID NOT NULL REFERENCES users(user_id),
    event_id    UUID NOT NULL REFERENCES events(event_id),
    seat_ids    UUID[] NOT NULL,
    expires_at  TIMESTAMPTZ NOT NULL,
    status      VARCHAR(20) NOT NULL DEFAULT 'ACTIVE'
                CHECK (status IN ('ACTIVE','COMPLETED','EXPIRED','CANCELLED')),
    created_at  TIMESTAMPTZ DEFAULT NOW(),
    updated_at  TIMESTAMPTZ DEFAULT NOW()
);

-- Partial index on active holds only — minimises index size, speeds up expiry cron
CREATE INDEX IF NOT EXISTS idx_holds_expires_active ON holds(expires_at) WHERE status = 'ACTIVE';
CREATE INDEX IF NOT EXISTS idx_holds_user           ON holds(user_id, created_at DESC);

-- ─── BOOKINGS ──────────────────────────────────────────────────────────────────
CREATE TABLE IF NOT EXISTS bookings (
    booking_id      UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id         UUID NOT NULL REFERENCES users(user_id),
    event_id        UUID NOT NULL REFERENCES events(event_id),
    hold_id         UUID NOT NULL REFERENCES holds(hold_id),
    payment_id      VARCHAR(255) UNIQUE NOT NULL,
    amount          NUMERIC(10,2) NOT NULL,
    currency        CHAR(3) NOT NULL DEFAULT 'INR',
    status          VARCHAR(20) NOT NULL DEFAULT 'CONFIRMED'
                    CHECK (status IN ('CONFIRMED','CANCELLED','REFUNDED')),
    confirmation_no VARCHAR(20) UNIQUE NOT NULL,
    created_at      TIMESTAMPTZ DEFAULT NOW(),
    updated_at      TIMESTAMPTZ DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_bookings_user  ON bookings(user_id, created_at DESC);
CREATE INDEX IF NOT EXISTS idx_bookings_event ON bookings(event_id, status);

-- ─── BOOKING SEATS (junction: which seats belong to which booking) ─────────────
CREATE TABLE IF NOT EXISTS booking_seats (
    booking_id UUID NOT NULL REFERENCES bookings(booking_id) ON DELETE CASCADE,
    seat_id    UUID NOT NULL REFERENCES seats(seat_id),
    PRIMARY KEY (booking_id, seat_id)
);

-- ─── PAYMENTS ──────────────────────────────────────────────────────────────────
CREATE TABLE IF NOT EXISTS payments (
    payment_id      UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    external_id     VARCHAR(255) UNIQUE,  -- Stripe payment intent ID
    booking_id      UUID REFERENCES bookings(booking_id),
    hold_id         UUID NOT NULL REFERENCES holds(hold_id),
    user_id         UUID NOT NULL REFERENCES users(user_id),
    amount          NUMERIC(10,2) NOT NULL,
    currency        CHAR(3) NOT NULL DEFAULT 'INR',
    status          VARCHAR(20) NOT NULL DEFAULT 'PENDING'
                    CHECK (status IN ('PENDING','SUCCEEDED','FAILED','REFUNDED')),
    idempotency_key VARCHAR(255) UNIQUE,
    failure_reason  TEXT,
    created_at      TIMESTAMPTZ DEFAULT NOW(),
    updated_at      TIMESTAMPTZ DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_payments_hold    ON payments(hold_id);
CREATE INDEX IF NOT EXISTS idx_payments_user    ON payments(user_id, created_at DESC);
CREATE INDEX IF NOT EXISTS idx_payments_idem    ON payments(idempotency_key);

-- ─── OUTBOX (Transactional Outbox Pattern) ─────────────────────────────────────
-- Written in same transaction as the triggering DB change.
-- A background worker polls this and publishes to Kafka, then marks PROCESSED.
-- Prevents the dual-write problem: if service crashes after DB write, event is not lost.
CREATE TABLE IF NOT EXISTS outbox_events (
    id           BIGSERIAL PRIMARY KEY,
    aggregate_id UUID NOT NULL,        -- booking_id / payment_id / hold_id
    event_type   VARCHAR(100) NOT NULL, -- e.g. 'booking.created'
    payload      JSONB NOT NULL,
    status       VARCHAR(20) NOT NULL DEFAULT 'PENDING'
                 CHECK (status IN ('PENDING','PROCESSED','FAILED')),
    created_at   TIMESTAMPTZ DEFAULT NOW(),
    processed_at TIMESTAMPTZ
);

CREATE INDEX IF NOT EXISTS idx_outbox_pending ON outbox_events(created_at) WHERE status = 'PENDING';

-- ─── PROCESSED EVENTS (Idempotency for Notification consumers) ─────────────────
-- Kafka consumers insert here before processing; duplicate events are rejected.
CREATE TABLE IF NOT EXISTS processed_events (
    event_id   VARCHAR(255) PRIMARY KEY,  -- Kafka message key / event UUID
    topic      VARCHAR(100) NOT NULL,
    processed_at TIMESTAMPTZ DEFAULT NOW()
);

-- ─── NOTIFICATIONS ─────────────────────────────────────────────────────────────
CREATE TABLE IF NOT EXISTS notifications (
    notification_id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id         UUID NOT NULL REFERENCES users(user_id),
    type            VARCHAR(50) NOT NULL,  -- 'BOOKING_CONFIRMED','BOOKING_CANCELLED','PAYMENT_FAILED'
    channel         VARCHAR(20) NOT NULL DEFAULT 'EMAIL',
    subject         TEXT,
    body            TEXT,
    status          VARCHAR(20) NOT NULL DEFAULT 'SENT'
                    CHECK (status IN ('SENT','FAILED')),
    reference_id    UUID,                 -- booking_id or payment_id
    created_at      TIMESTAMPTZ DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_notifications_user ON notifications(user_id, created_at DESC);

-- ─── Trigger: keep updated_at current ──────────────────────────────────────────
CREATE OR REPLACE FUNCTION update_updated_at()
RETURNS TRIGGER LANGUAGE plpgsql AS $$
BEGIN
    NEW.updated_at = NOW();
    RETURN NEW;
END;
$$;

DO $$
DECLARE
    t TEXT;
BEGIN
    FOREACH t IN ARRAY ARRAY['users','events','seats','holds','bookings','payments'] LOOP
        EXECUTE format(
            'CREATE TRIGGER trg_%s_updated_at
             BEFORE UPDATE ON %s
             FOR EACH ROW EXECUTE FUNCTION update_updated_at()',
            t, t
        );
    END LOOP;
END;
$$;
