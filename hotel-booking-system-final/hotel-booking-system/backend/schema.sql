-- =========================================================
-- B&R Mountain Lodge — database schema (SQLite dialect)
--
-- Mirrors the ERD:
--   customers 1--N bookings
--   bookings  1--N booking_room_guests N--1 rooms / guests   (ternary link)
--   rooms     N--1 room_types / price_bands
--   rooms     N--M facilities  (via room_facilities)
--   bookings  1--N payments N--1 payment_methods
--
-- Booking status (future / current / archived) is NOT stored.
-- It is calculated from the dates so it can never go stale.
-- =========================================================

PRAGMA foreign_keys = ON;

CREATE TABLE IF NOT EXISTS room_types (
    room_type_id  INTEGER PRIMARY KEY AUTOINCREMENT,
    name          TEXT    NOT NULL UNIQUE,
    description   TEXT    NOT NULL DEFAULT '',
    max_occupancy INTEGER NOT NULL CHECK (max_occupancy > 0)
);

CREATE TABLE IF NOT EXISTS price_bands (
    price_band_id INTEGER PRIMARY KEY AUTOINCREMENT,
    name          TEXT NOT NULL UNIQUE,
    multiplier    REAL NOT NULL DEFAULT 1.0 CHECK (multiplier > 0)
);

CREATE TABLE IF NOT EXISTS facilities (
    facility_id INTEGER PRIMARY KEY AUTOINCREMENT,
    name        TEXT NOT NULL UNIQUE,
    icon        TEXT NOT NULL DEFAULT ''
);

CREATE TABLE IF NOT EXISTS rooms (
    room_id       INTEGER PRIMARY KEY,
    room_number   TEXT    NOT NULL UNIQUE,
    room_type_id  INTEGER NOT NULL REFERENCES room_types(room_type_id),
    price_band_id INTEGER NOT NULL REFERENCES price_bands(price_band_id),
    base_price    REAL    NOT NULL CHECK (base_price >= 0),
    max_guests    INTEGER NOT NULL CHECK (max_guests > 0),
    floor         TEXT    NOT NULL DEFAULT '',
    notes         TEXT    NOT NULL DEFAULT '',
    -- 0 = out of service (maintenance etc.), shown as "Unavailable"
    is_available  INTEGER NOT NULL DEFAULT 1 CHECK (is_available IN (0, 1))
);

CREATE TABLE IF NOT EXISTS room_facilities (
    room_id     INTEGER NOT NULL REFERENCES rooms(room_id)           ON DELETE CASCADE,
    facility_id INTEGER NOT NULL REFERENCES facilities(facility_id)  ON DELETE CASCADE,
    details     TEXT    NOT NULL DEFAULT '',
    PRIMARY KEY (room_id, facility_id)
);

CREATE TABLE IF NOT EXISTS customers (
    customer_id  INTEGER PRIMARY KEY AUTOINCREMENT,
    title        TEXT NOT NULL DEFAULT '',
    forenames    TEXT NOT NULL,
    surnames     TEXT NOT NULL DEFAULT '',
    dob          TEXT,
    street       TEXT NOT NULL DEFAULT '',
    town         TEXT NOT NULL DEFAULT '',
    county       TEXT NOT NULL DEFAULT '',
    postal_code  TEXT NOT NULL DEFAULT '',
    home_phone   TEXT NOT NULL DEFAULT '',
    work_phone   TEXT NOT NULL DEFAULT '',
    mobile_phone TEXT NOT NULL DEFAULT '',
    email        TEXT NOT NULL UNIQUE COLLATE NOCASE
);

-- A guest is NOT necessarily the customer who made the booking.
CREATE TABLE IF NOT EXISTS guests (
    guest_id      INTEGER PRIMARY KEY AUTOINCREMENT,
    title         TEXT NOT NULL DEFAULT '',
    forenames     TEXT NOT NULL,
    surnames      TEXT NOT NULL DEFAULT '',
    dob           TEXT,
    street        TEXT NOT NULL DEFAULT '',
    town          TEXT NOT NULL DEFAULT '',
    county        TEXT NOT NULL DEFAULT '',
    postal_code   TEXT NOT NULL DEFAULT '',
    contact_phone TEXT NOT NULL DEFAULT ''
);

CREATE TABLE IF NOT EXISTS payment_methods (
    payment_method_id INTEGER PRIMARY KEY AUTOINCREMENT,
    name              TEXT NOT NULL UNIQUE
);

CREATE TABLE IF NOT EXISTS bookings (
    booking_id   INTEGER PRIMARY KEY AUTOINCREMENT,
    customer_id  INTEGER NOT NULL REFERENCES customers(customer_id),
    booked_at    TEXT    NOT NULL DEFAULT (datetime('now', 'localtime')),
    check_in     TEXT    NOT NULL,   -- YYYY-MM-DD
    check_out    TEXT    NOT NULL,   -- YYYY-MM-DD
    guest_count  INTEGER NOT NULL DEFAULT 1 CHECK (guest_count > 0),
    total_due    REAL    NOT NULL DEFAULT 0 CHECK (total_due >= 0),
    comments     TEXT    NOT NULL DEFAULT '',
    CHECK (check_out > check_in)
);

-- Which guest stays in which room, for which booking.
CREATE TABLE IF NOT EXISTS booking_room_guests (
    booking_id INTEGER NOT NULL REFERENCES bookings(booking_id) ON DELETE CASCADE,
    room_id    INTEGER NOT NULL REFERENCES rooms(room_id),
    guest_id   INTEGER NOT NULL REFERENCES guests(guest_id),
    PRIMARY KEY (booking_id, room_id, guest_id)
);

CREATE TABLE IF NOT EXISTS payments (
    payment_id        INTEGER PRIMARY KEY AUTOINCREMENT,
    booking_id        INTEGER NOT NULL REFERENCES bookings(booking_id),
    customer_id       INTEGER NOT NULL REFERENCES customers(customer_id),
    payment_method_id INTEGER NOT NULL REFERENCES payment_methods(payment_method_id),
    amount            REAL    NOT NULL CHECK (amount >= 0),
    paid_on           TEXT,          -- NULL until money is actually received
    status            TEXT    NOT NULL CHECK (status IN ('Paid', 'Pending', 'Partial', 'Refunded')),
    comments          TEXT    NOT NULL DEFAULT ''
);

CREATE INDEX IF NOT EXISTS idx_bookings_dates   ON bookings(check_in, check_out);
CREATE INDEX IF NOT EXISTS idx_brg_room         ON booking_room_guests(room_id);
CREATE INDEX IF NOT EXISTS idx_payments_booking ON payments(booking_id);
