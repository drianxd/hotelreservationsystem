#!/usr/bin/env python3
"""
B&R Mountain Lodge - backend

A small REST API on top of an SQLite database. It also serves the website,
so one command runs everything:

    python server.py            ->  http://localhost:8000

Python standard library only - nothing to install.

Options:
    --port 8000     change the port
    --reset         delete hotel.db and re-create it with fresh sample data
"""
import argparse
import json
import mimetypes
import re
import sqlite3
import sys
import traceback
from contextlib import closing
from datetime import date, datetime, timedelta
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, unquote, urlparse

BASE = Path(__file__).resolve().parent
ROOT = BASE.parent                      # the website lives one folder up
DB_PATH = BASE / "hotel.db"
SCHEMA_PATH = BASE / "schema.sql"

EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
MAX_BODY_BYTES = 64 * 1024
MAX_NIGHTS = 60


# ---------------------------------------------------------
# Errors
# ---------------------------------------------------------
class ApiError(Exception):
    def __init__(self, status, message):
        super().__init__(message)
        self.status = status
        self.message = message


# ---------------------------------------------------------
# Database helpers
# ---------------------------------------------------------
def connect():
    conn = sqlite3.connect(DB_PATH, timeout=10)
    conn.row_factory = sqlite3.Row
    conn.isolation_level = None          # we control transactions ourselves
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


def offset_date(days):
    return (date.today() + timedelta(days=days)).isoformat()


def seed(conn):
    """Sample data. Dates are relative to today so the demo always looks alive."""
    conn.execute("BEGIN")

    conn.executemany(
        "INSERT INTO room_types (room_type_id, name, description, max_occupancy) VALUES (?,?,?,?)",
        [
            (1, "Single Room", "A cosy room built for the solo traveller who still wants a little comfort.", 1),
            (2, "Double Room", "One generous bed, warm tones, and enough space for two to settle in.", 2),
            (3, "Twin Room", "Two separate beds, ideal for friends or colleagues travelling together.", 2),
            (4, "Deluxe Room", "Extra square footage, garden views, and upgraded in-room finishes.", 3),
            (5, "Family Room", "Connecting sleeping areas built around families and small groups.", 5),
            (6, "Suite", "A separate living area, premium furnishings, and our quietest corners.", 4),
        ],
    )
    conn.executemany(
        "INSERT INTO price_bands (price_band_id, name, multiplier) VALUES (?,?,?)",
        [(1, "Standard", 1.0), (2, "Premium", 1.15), (3, "Peak Season", 1.3)],
    )
    conn.executemany(
        "INSERT INTO facilities (facility_id, name, icon) VALUES (?,?,?)",
        [
            (1, "Wi-Fi", "\U0001F4F6"), (2, "Air Conditioning", "\u2744\uFE0F"),
            (3, "Smart TV", "\U0001F4FA"), (4, "Mini-bar", "\U0001F377"),
            (5, "Private Bathroom", "\U0001F6BF"), (6, "Bathtub", "\U0001F6C1"),
            (7, "Balcony", "\U0001F307"), (8, "Room Service", "\U0001F6CE\uFE0F"),
            (9, "Refrigerator", "\U0001F9CA"), (10, "Workspace", "\U0001F4BB"),
        ],
    )

    # (room_id, number, type, band, price, max_guests, facility ids, is_available)
    rooms = [
        (101, "101", 1, 1, 1800, 1, [1, 2, 5], 1),
        (102, "102", 1, 1, 1800, 1, [1, 2, 5, 9], 1),
        (201, "201", 2, 2, 2400, 2, [1, 2, 3, 5], 1),
        (202, "202", 2, 1, 2400, 2, [1, 2, 3, 5, 9], 1),
        (301, "301", 3, 2, 2500, 2, [1, 2, 3, 5, 10], 1),
        (302, "302", 3, 1, 2400, 2, [1, 2, 3, 5], 0),   # out of service
        (205, "205", 4, 2, 3200, 3, [1, 2, 3, 4, 5, 7], 1),
        (206, "206", 4, 2, 3200, 3, [1, 2, 3, 4, 5], 1),
        (210, "210", 4, 3, 3600, 3, [1, 2, 3, 4, 5, 6, 7], 1),
        (401, "401", 5, 2, 4200, 5, [1, 2, 3, 4, 5, 9], 1),
        (402, "402", 5, 1, 4000, 5, [1, 2, 3, 5, 9], 1),
        (501, "501", 6, 3, 6800, 4, [1, 2, 3, 4, 5, 6, 7, 8, 10], 1),
        (502, "502", 6, 2, 6500, 4, [1, 2, 3, 4, 5, 6, 8], 1),
    ]
    price_of = {}
    for room_id, number, type_id, band_id, price, max_guests, facs, is_available in rooms:
        conn.execute(
            "INSERT INTO rooms (room_id, room_number, room_type_id, price_band_id, base_price,"
            " max_guests, floor, is_available) VALUES (?,?,?,?,?,?,?,?)",
            (room_id, number, type_id, band_id, price, max_guests, number[0], is_available),
        )
        conn.executemany(
            "INSERT INTO room_facilities (room_id, facility_id) VALUES (?,?)",
            [(room_id, f) for f in facs],
        )
        price_of[room_id] = price

    customers = [
        (1, "John", "Smith", "john.smith@mail.com", "+63 917 555 0101"),
        (2, "Amara", "Reyes", "amara.reyes@mail.com", "+63 917 555 0142"),
        (3, "Michael", "Tan", "michael.tan@mail.com", "+63 917 555 0193"),
        (4, "Grace", "Villanueva", "grace.v@mail.com", "+63 917 555 0207"),
        (5, "Diego", "Santos", "diego.santos@mail.com", "+63 917 555 0288"),
    ]
    conn.executemany(
        "INSERT INTO customers (customer_id, forenames, surnames, email, mobile_phone) VALUES (?,?,?,?,?)",
        customers,
    )

    guests = [
        (1, "John", "Smith", "+63 917 555 0101"),
        (2, "Maria", "Smith", "+63 917 555 0102"),
        (3, "Amara", "Reyes", "+63 917 555 0142"),
        (4, "Michael", "Tan", "+63 917 555 0193"),
        (5, "Grace", "Villanueva", "+63 917 555 0207"),
        (6, "Peter", "Villanueva", "+63 917 555 0208"),
        (7, "Anna", "Villanueva", "+63 917 555 0209"),
        (8, "Diego", "Santos", "+63 917 555 0288"),
        (9, "Elena", "Cruz", "+63 917 555 0311"),
        (10, "Rico", "Fernandez", "+63 917 555 0345"),
    ]
    conn.executemany(
        "INSERT INTO guests (guest_id, forenames, surnames, contact_phone) VALUES (?,?,?,?)", guests
    )

    conn.executemany(
        "INSERT INTO payment_methods (payment_method_id, name) VALUES (?,?)",
        [(1, "Credit Card"), (2, "GCash"), (3, "Bank Transfer"), (4, "Cash"), (5, "Pay on Arrival")],
    )

    # customer, guests, rooms, check-in, check-out, booked (day offsets),
    # payment: (method id, status, paid-on offset or None, share of total)
    bookings = [
        (-70, 5, [8], [502], -60, -55, (1, "Paid", -69, 1.0)),
        (-55, 3, [4], [202], -40, -36, (3, "Paid", -54, 1.0)),
        (-40, 2, [10], [101], -25, -22, (4, "Refunded", -39, 1.0)),
        (-20, 3, [4], [401], 1, 6, (3, "Paid", -19, 1.0)),
        (-18, 5, [8], [501], -2, 3, (1, "Paid", -17, 1.0)),
        (-15, 4, [5, 6, 7], [402], -1, 2, (1, "Partial", -14, 0.5)),
        (-10, 1, [1, 2], [205, 206], 5, 8, (1, "Paid", -9, 1.0)),
        (-9, 1, [9], [301], 0, 4, (2, "Paid", -8, 1.0)),
        (-3, 2, [3], [201], 12, 15, (2, "Pending", None, 1.0)),
    ]
    for booked, cust, guest_ids, room_ids, ci, co, pay in bookings:
        nights = co - ci
        total = nights * sum(price_of[r] for r in room_ids)
        cur = conn.execute(
            "INSERT INTO bookings (customer_id, booked_at, check_in, check_out, guest_count, total_due)"
            " VALUES (?,?,?,?,?,?)",
            (cust, offset_date(booked) + " 10:00:00", offset_date(ci), offset_date(co), len(guest_ids), total),
        )
        booking_id = cur.lastrowid
        # every room and every guest appears at least once in the link table
        for i in range(max(len(room_ids), len(guest_ids))):
            conn.execute(
                "INSERT OR IGNORE INTO booking_room_guests (booking_id, room_id, guest_id) VALUES (?,?,?)",
                (booking_id, room_ids[i % len(room_ids)], guest_ids[i % len(guest_ids)]),
            )
        method_id, status, paid_offset, share = pay
        conn.execute(
            "INSERT INTO payments (booking_id, customer_id, payment_method_id, amount, paid_on, status)"
            " VALUES (?,?,?,?,?,?)",
            (booking_id, cust, method_id, round(total * share),
             offset_date(paid_offset) if paid_offset is not None else None, status),
        )

    conn.execute("COMMIT")


def init_db(reset=False):
    if reset and DB_PATH.exists():
        DB_PATH.unlink()
    with closing(connect()) as conn:
        conn.executescript(SCHEMA_PATH.read_text(encoding="utf-8"))
        if conn.execute("SELECT COUNT(*) FROM rooms").fetchone()[0] == 0:
            seed(conn)
            print("Created hotel.db with sample data.")


# ---------------------------------------------------------
# Small helpers
# ---------------------------------------------------------
def booking_ref(booking_id):
    return "BK-%d" % (1000 + booking_id)


def payment_ref(payment_id):
    return "PM-%d" % (500 + payment_id)


def booking_status(check_in, check_out):
    today = date.today().isoformat()
    if check_out < today:
        return "archived"
    if check_in > today:
        return "future"
    return "current"


def as_int(value, label):
    try:
        if isinstance(value, bool):
            raise ValueError
        return int(value)
    except (TypeError, ValueError):
        raise ApiError(400, "Invalid %s." % label)


def clean_text(value, label, max_len):
    text = str(value or "").strip()
    if not text:
        raise ApiError(400, "Please provide the %s." % label)
    if len(text) > max_len:
        raise ApiError(400, "The %s is too long (max %d characters)." % (label, max_len))
    return text


def parse_date(value, label):
    try:
        return date.fromisoformat(str(value))
    except (TypeError, ValueError):
        raise ApiError(400, "Invalid %s." % label)


def split_name(full_name):
    parts = full_name.split()
    if len(parts) == 1:
        return parts[0], ""
    return " ".join(parts[:-1]), parts[-1]


def full_name(row, first="forenames", last="surnames"):
    return ("%s %s" % (row[first], row[last])).strip()


def validate_email(value):
    email = clean_text(value, "email address", 120).lower()
    if not EMAIL_RE.match(email):
        raise ApiError(400, "Please enter a valid email address.")
    return email


# ---------------------------------------------------------
# Queries -> JSON-ready dictionaries (shapes the frontend expects)
# ---------------------------------------------------------
def room_statuses(conn, check_in, check_out):
    """room_id -> 'available' | 'booked' | 'unavailable' for the date range [check_in, check_out)."""
    booked = {
        r[0] for r in conn.execute(
            "SELECT DISTINCT brg.room_id FROM booking_room_guests brg"
            " JOIN bookings b ON b.booking_id = brg.booking_id"
            " WHERE b.check_in < ? AND b.check_out > ?",
            (check_out, check_in),
        )
    }
    result = {}
    for r in conn.execute("SELECT room_id, is_available FROM rooms"):
        if not r["is_available"]:
            result[r["room_id"]] = "unavailable"
        elif r["room_id"] in booked:
            result[r["room_id"]] = "booked"
        else:
            result[r["room_id"]] = "available"
    return result


def rooms_payload(conn, check_in, check_out, min_guests=0):
    statuses = room_statuses(conn, check_in, check_out)
    facilities = {}
    for r in conn.execute("SELECT room_id, facility_id FROM room_facilities ORDER BY facility_id"):
        facilities.setdefault(r["room_id"], []).append(r["facility_id"])
    rooms = []
    for r in conn.execute("SELECT * FROM rooms WHERE max_guests >= ? ORDER BY room_number", (min_guests,)):
        rooms.append({
            "id": r["room_id"],
            "number": r["room_number"],
            "roomTypeId": r["room_type_id"],
            "priceBandId": r["price_band_id"],
            "basePrice": r["base_price"],
            "maxGuests": r["max_guests"],
            "floor": r["floor"],
            "notes": r["notes"],
            "facilityIds": facilities.get(r["room_id"], []),
            "status": statuses[r["room_id"]],
        })
    return rooms


def bookings_payload(conn, only_id=None):
    where, params = ("WHERE booking_id = ?", (only_id,)) if only_id else ("", ())
    rows = conn.execute("SELECT * FROM bookings %s ORDER BY booking_id" % where, params).fetchall()
    rooms_by, guests_by = {}, {}
    for link in conn.execute(
        "SELECT booking_id, room_id, guest_id FROM booking_room_guests ORDER BY room_id, guest_id"
    ):
        rooms = rooms_by.setdefault(link["booking_id"], [])
        guests = guests_by.setdefault(link["booking_id"], [])
        if link["room_id"] not in rooms:
            rooms.append(link["room_id"])
        if link["guest_id"] not in guests:
            guests.append(link["guest_id"])
    return [{
        "id": booking_ref(b["booking_id"]),
        "customerId": b["customer_id"],
        "guests": guests_by.get(b["booking_id"], []),
        "rooms": rooms_by.get(b["booking_id"], []),
        "checkIn": b["check_in"],
        "checkOut": b["check_out"],
        "bookingDate": b["booked_at"][:10],
        "totalPrice": b["total_due"],
        "status": booking_status(b["check_in"], b["check_out"]),
    } for b in rows]


def customers_payload(conn):
    rows = conn.execute(
        "SELECT c.*, (SELECT COUNT(*) FROM bookings b WHERE b.customer_id = c.customer_id) AS booking_count"
        " FROM customers c ORDER BY c.customer_id"
    )
    return [{
        "id": c["customer_id"],
        "name": full_name(c),
        "email": c["email"],
        "phone": c["mobile_phone"] or c["home_phone"] or c["work_phone"],
        "bookingCount": c["booking_count"],
    } for c in rows]


def customer_by_id(conn, customer_id):
    for c in customers_payload(conn):
        if c["id"] == customer_id:
            return c
    return None


def payments_payload(conn):
    rows = conn.execute(
        "SELECT p.*, m.name AS method FROM payments p"
        " JOIN payment_methods m ON m.payment_method_id = p.payment_method_id"
        " ORDER BY p.payment_id"
    )
    return [{
        "id": payment_ref(p["payment_id"]),
        "bookingId": booking_ref(p["booking_id"]),
        "customerId": p["customer_id"],
        "amount": p["amount"],
        "date": p["paid_on"],
        "method": p["method"],
        "status": p["status"],
    } for p in rows]


# ---------------------------------------------------------
# Write operations
# ---------------------------------------------------------
def create_customer(conn, data):
    name = clean_text(data.get("name"), "full name", 80)
    email = validate_email(data.get("email"))
    phone = clean_text(data.get("phone"), "phone number", 30)
    forenames, surnames = split_name(name)
    try:
        cur = conn.execute(
            "INSERT INTO customers (forenames, surnames, email, mobile_phone) VALUES (?,?,?,?)",
            (forenames, surnames, email, phone),
        )
    except sqlite3.IntegrityError:
        raise ApiError(409, "A customer with this email already exists.")
    return customer_by_id(conn, cur.lastrowid)


def update_customer(conn, customer_id, data):
    name = clean_text(data.get("name"), "full name", 80)
    email = validate_email(data.get("email"))
    phone = clean_text(data.get("phone"), "phone number", 30)
    forenames, surnames = split_name(name)
    try:
        cur = conn.execute(
            "UPDATE customers SET forenames = ?, surnames = ?, email = ?, mobile_phone = ?"
            " WHERE customer_id = ?",
            (forenames, surnames, email, phone, customer_id),
        )
    except sqlite3.IntegrityError:
        raise ApiError(409, "Another customer already uses this email.")
    if cur.rowcount == 0:
        raise ApiError(404, "Customer not found.")
    return customer_by_id(conn, customer_id)


def create_booking(conn, data):
    room_id = as_int(data.get("roomId"), "room")
    name = clean_text(data.get("name"), "full name", 80)
    email = validate_email(data.get("email"))
    check_in = parse_date(data.get("checkIn"), "check-in date")
    check_out = parse_date(data.get("checkOut"), "check-out date")
    guests = as_int(data.get("guests", 1), "number of guests")

    if check_in < date.today():
        raise ApiError(400, "Check-in cannot be in the past.")
    if check_out <= check_in:
        raise ApiError(400, "Check-out must be after check-in.")
    nights = (check_out - check_in).days
    if nights > MAX_NIGHTS:
        raise ApiError(400, "Stays are limited to %d nights." % MAX_NIGHTS)
    if guests < 1 or guests > 20:
        raise ApiError(400, "Number of guests must be between 1 and 20.")

    ci, co = check_in.isoformat(), check_out.isoformat()
    conn.execute("BEGIN IMMEDIATE")     # lock so two people can't grab the same room
    try:
        room = conn.execute("SELECT * FROM rooms WHERE room_id = ?", (room_id,)).fetchone()
        if room is None:
            raise ApiError(404, "Room not found.")
        if not room["is_available"]:
            raise ApiError(409, "Room %s is out of service." % room["room_number"])
        if guests > room["max_guests"]:
            raise ApiError(400, "Room %s sleeps at most %d guest(s)." % (room["room_number"], room["max_guests"]))
        clash = conn.execute(
            "SELECT 1 FROM booking_room_guests brg JOIN bookings b ON b.booking_id = brg.booking_id"
            " WHERE brg.room_id = ? AND b.check_in < ? AND b.check_out > ? LIMIT 1",
            (room_id, co, ci),
        ).fetchone()
        if clash:
            raise ApiError(409, "Room %s is already booked for those dates." % room["room_number"])

        existing = conn.execute("SELECT customer_id FROM customers WHERE email = ?", (email,)).fetchone()
        if existing:
            customer_id = existing["customer_id"]
        else:
            forenames, surnames = split_name(name)
            customer_id = conn.execute(
                "INSERT INTO customers (forenames, surnames, email) VALUES (?,?,?)",
                (forenames, surnames, email),
            ).lastrowid

        forenames, surnames = split_name(name)
        guest_id = conn.execute(
            "INSERT INTO guests (forenames, surnames) VALUES (?,?)", (forenames, surnames)
        ).lastrowid

        total = nights * room["base_price"]
        booking_id = conn.execute(
            "INSERT INTO bookings (customer_id, check_in, check_out, guest_count, total_due)"
            " VALUES (?,?,?,?,?)",
            (customer_id, ci, co, guests, total),
        ).lastrowid
        conn.execute(
            "INSERT INTO booking_room_guests (booking_id, room_id, guest_id) VALUES (?,?,?)",
            (booking_id, room_id, guest_id),
        )
        method = conn.execute("SELECT payment_method_id FROM payment_methods WHERE name = 'Pay on Arrival'").fetchone()
        method_id = method["payment_method_id"] if method else 1
        conn.execute(
            "INSERT INTO payments (booking_id, customer_id, payment_method_id, amount, paid_on, status, comments)"
            " VALUES (?,?,?,?,NULL,'Pending','Created with booking')",
            (booking_id, customer_id, method_id, total),
        )
        conn.execute("COMMIT")
    except BaseException:
        try:
            conn.execute("ROLLBACK")
        except sqlite3.Error:
            pass
        raise
    return bookings_payload(conn, booking_id)[0]


# ---------------------------------------------------------
# Routing
# ---------------------------------------------------------
def dispatch(method, path, query, body, conn):
    """Return (status_code, json_payload)."""
    if path == "/api/health" and method == "GET":
        return 200, {"status": "ok", "time": datetime.now().isoformat(timespec="seconds")}

    if path == "/api/rooms" and method == "GET":
        today = date.today()
        return 200, rooms_payload(conn, today.isoformat(), (today + timedelta(days=1)).isoformat())

    if path == "/api/room-types" and method == "GET":
        rows = conn.execute(
            "SELECT t.*, (SELECT MIN(base_price) FROM rooms r WHERE r.room_type_id = t.room_type_id) AS starting_price"
            " FROM room_types t ORDER BY t.room_type_id"
        )
        return 200, [{
            "id": t["room_type_id"], "name": t["name"], "description": t["description"],
            "maxOccupancy": t["max_occupancy"], "startingPrice": t["starting_price"] or 0,
        } for t in rows]

    if path == "/api/price-bands" and method == "GET":
        rows = conn.execute("SELECT * FROM price_bands ORDER BY price_band_id")
        return 200, [{"id": b["price_band_id"], "name": b["name"], "multiplier": b["multiplier"]} for b in rows]

    if path == "/api/facilities" and method == "GET":
        rows = conn.execute("SELECT * FROM facilities ORDER BY facility_id")
        return 200, [{"id": f["facility_id"], "name": f["name"], "icon": f["icon"]} for f in rows]

    if path == "/api/availability" and method == "GET":
        check_in = parse_date((query.get("check_in") or [""])[0], "check-in date")
        check_out = parse_date((query.get("check_out") or [""])[0], "check-out date")
        guests = as_int((query.get("guests") or ["1"])[0], "number of guests")
        if check_out <= check_in:
            raise ApiError(400, "Check-out must be after check-in.")
        return 200, {
            "checkIn": check_in.isoformat(),
            "checkOut": check_out.isoformat(),
            "nights": (check_out - check_in).days,
            "rooms": rooms_payload(conn, check_in.isoformat(), check_out.isoformat(), max(guests, 0)),
        }

    if path == "/api/customers":
        if method == "GET":
            return 200, customers_payload(conn)
        if method == "POST":
            return 201, create_customer(conn, body)

    match = re.fullmatch(r"/api/customers/(\d+)", path)
    if match and method == "PUT":
        return 200, update_customer(conn, int(match.group(1)), body)

    if path == "/api/guests" and method == "GET":
        rows = conn.execute("SELECT * FROM guests ORDER BY guest_id")
        return 200, [{"id": g["guest_id"], "name": full_name(g), "contact": g["contact_phone"]} for g in rows]

    if path == "/api/bookings":
        if method == "GET":
            return 200, bookings_payload(conn)
        if method == "POST":
            return 201, create_booking(conn, body)

    if path == "/api/payments" and method == "GET":
        return 200, payments_payload(conn)

    known = {"/api/health", "/api/rooms", "/api/room-types", "/api/price-bands", "/api/facilities",
             "/api/availability", "/api/customers", "/api/guests", "/api/bookings", "/api/payments"}
    if path in known or match:
        raise ApiError(405, "Method not allowed.")
    raise ApiError(404, "Unknown API endpoint.")


# ---------------------------------------------------------
# HTTP handler
# ---------------------------------------------------------
class Handler(BaseHTTPRequestHandler):
    server_version = "BRLodge/1.0"

    def log_message(self, fmt, *args):
        sys.stderr.write("  %s %s\n" % (self.command, self.path))

    # ----- helpers -----
    def _cors(self):
        # The site is normally served from this same server, but allowing other
        # origins lets you open the HTML with VS Code Live Server as well.
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Access-Control-Allow-Methods", "GET, POST, PUT, OPTIONS")
        self.send_header("Access-Control-Allow-Headers", "Content-Type")

    def _send_json(self, status, payload):
        data = json.dumps(payload).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-store")
        self._cors()
        self.end_headers()
        self.wfile.write(data)

    def _read_json(self):
        length = int(self.headers.get("Content-Length") or 0)
        if length > MAX_BODY_BYTES:
            raise ApiError(413, "Request too large.")
        raw = self.rfile.read(length) if length else b""
        if not raw:
            return {}
        try:
            data = json.loads(raw.decode("utf-8"))
        except (ValueError, UnicodeDecodeError):
            raise ApiError(400, "Request body must be valid JSON.")
        if not isinstance(data, dict):
            raise ApiError(400, "Request body must be a JSON object.")
        return data

    def _handle_api(self, method):
        parsed = urlparse(self.path)
        path = parsed.path.rstrip("/") or "/"
        try:
            body = self._read_json() if method in ("POST", "PUT") else None
            with closing(connect()) as conn:
                status, payload = dispatch(method, path, parse_qs(parsed.query), body, conn)
            self._send_json(status, payload)
        except ApiError as err:
            self._send_json(err.status, {"error": err.message})
        except Exception:
            traceback.print_exc()
            self._send_json(500, {"error": "Something went wrong on the server."})

    def _serve_static(self):
        url_path = unquote(urlparse(self.path).path)
        rel = url_path.lstrip("/") or "index.html"
        target = (ROOT / rel).resolve()
        try:
            parts = target.relative_to(ROOT).parts
        except ValueError:
            return self._plain(403, "Forbidden")
        # never expose the backend folder (database, source) or dotfiles
        if not parts or parts[0] == "backend" or any(p.startswith(".") for p in parts):
            return self._plain(404, "Not found")
        if target.is_dir():
            target = target / "index.html"
        if not target.is_file():
            return self._plain(404, "Not found")
        data = target.read_bytes()
        ctype = mimetypes.guess_type(str(target))[0] or "application/octet-stream"
        if ctype.startswith("text/") or ctype in ("application/javascript", "application/json"):
            ctype += "; charset=utf-8"
        self.send_response(200)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-cache")
        self.end_headers()
        self.wfile.write(data)

    def _plain(self, status, message):
        data = message.encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "text/plain; charset=utf-8")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    # ----- verbs -----
    def do_OPTIONS(self):
        self.send_response(204)
        self._cors()
        self.send_header("Content-Length", "0")
        self.end_headers()

    def do_GET(self):
        if self.path.startswith("/api/") or self.path == "/api":
            self._handle_api("GET")
        else:
            self._serve_static()

    def do_POST(self):
        self._handle_api("POST") if self.path.startswith("/api/") else self._plain(404, "Not found")

    def do_PUT(self):
        self._handle_api("PUT") if self.path.startswith("/api/") else self._plain(404, "Not found")


# ---------------------------------------------------------
def main():
    parser = argparse.ArgumentParser(description="B&R Mountain Lodge backend")
    parser.add_argument("--port", type=int, default=8000)
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--reset", action="store_true", help="re-create the database with sample data")
    args = parser.parse_args()

    init_db(reset=args.reset)
    server = ThreadingHTTPServer((args.host, args.port), Handler)
    print("B&R Mountain Lodge is running:  http://%s:%d   (Ctrl+C to stop)" % (
        "localhost" if args.host == "127.0.0.1" else args.host, args.port))
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nStopped.")
    finally:
        server.server_close()


if __name__ == "__main__":
    main()
