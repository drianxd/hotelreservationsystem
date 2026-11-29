"""
PUBLIC API - safe for anyone to call.

It only contains what the public website needs: rooms, room types, facilities, availability and
the reservation form. It never returns customer, guest, booking or payment records.
(Those live in admin_api.py, behind login, role checks and the localhost-only rule.)
"""
import sqlite3
from datetime import date, timedelta

import security
from common import (ApiError, as_int, booking_ref, clean_text, parse_date, split_name, validate_email)

MAX_NIGHTS = 60


def room_statuses(conn, check_in, check_out):
    """room_id -> 'available' | 'booked' | 'unavailable' for the date range [check_in, check_out)."""
    booked = {
        r[0] for r in conn.execute(
            "SELECT DISTINCT brg.room_id FROM booking_room_guests brg"
            " JOIN bookings b ON b.booking_id = brg.booking_id"
            " WHERE b.check_in < ? AND b.check_out > ? AND b.cancelled_at IS NULL",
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


def create_booking(conn, data, ip):
    """Public reservation. Returns only a small confirmation - nothing about other people."""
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
            " WHERE brg.room_id = ? AND b.check_in < ? AND b.check_out > ? AND b.cancelled_at IS NULL LIMIT 1",
            (room_id, co, ci),
        ).fetchone()
        if clash:
            raise ApiError(409, "Room %s is already booked for those dates." % room["room_number"])

        forenames, surnames = split_name(name)
        existing = conn.execute("SELECT customer_id FROM customers WHERE email = ?", (email,)).fetchone()
        if existing:
            customer_id = existing["customer_id"]       # existing details are never overwritten
        else:
            customer_id = conn.execute(
                "INSERT INTO customers (forenames, surnames, email) VALUES (?,?,?)",
                (forenames, surnames, email),
            ).lastrowid
        guest_id = conn.execute(
            "INSERT INTO guests (forenames, surnames) VALUES (?,?)", (forenames, surnames)
        ).lastrowid

        total = nights * room["base_price"]      # price always calculated here, never trusted from the browser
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
        conn.execute(
            "INSERT INTO payments (booking_id, customer_id, payment_method_id, amount, paid_on, status, comments)"
            " VALUES (?,?,?,?,NULL,'Pending','Created with booking')",
            (booking_id, customer_id, method["payment_method_id"] if method else 1, total),
        )
        security.audit(conn, None, "booking_created_public", "%s room %s" % (booking_ref(booking_id), room["room_number"]), ip)
        conn.execute("COMMIT")
    except BaseException:
        try:
            conn.execute("ROLLBACK")
        except sqlite3.Error:
            pass
        raise

    return {
        "reference": booking_ref(booking_id),
        "roomNumber": room["room_number"],
        "checkIn": ci,
        "checkOut": co,
        "nights": nights,
        "total": total,
    }


def dispatch(method, path, query, body, conn, ip):
    """Return (status_code, json_payload). Anything not listed here does not exist publicly."""
    if method == "GET":
        if path == "/api/health":
            return 200, {"status": "ok"}

        if path == "/api/rooms":
            today = date.today()
            return 200, rooms_payload(conn, today.isoformat(), (today + timedelta(days=1)).isoformat())

        if path == "/api/room-types":
            rows = conn.execute(
                "SELECT t.*, (SELECT MIN(base_price) FROM rooms r WHERE r.room_type_id = t.room_type_id) AS starting_price"
                " FROM room_types t ORDER BY t.room_type_id"
            )
            return 200, [{
                "id": t["room_type_id"], "name": t["name"], "description": t["description"],
                "maxOccupancy": t["max_occupancy"], "startingPrice": t["starting_price"] or 0,
            } for t in rows]

        if path == "/api/price-bands":
            rows = conn.execute("SELECT * FROM price_bands ORDER BY price_band_id")
            return 200, [{"id": b["price_band_id"], "name": b["name"], "multiplier": b["multiplier"]} for b in rows]

        if path == "/api/facilities":
            rows = conn.execute("SELECT * FROM facilities ORDER BY facility_id")
            return 200, [{"id": f["facility_id"], "name": f["name"], "icon": f["icon"]} for f in rows]

        if path == "/api/availability":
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

    if method == "POST" and path == "/api/bookings":
        security.booking_limiter.hit(ip)
        return 201, create_booking(conn, body, ip)

    if path in ("/api/health", "/api/rooms", "/api/room-types", "/api/price-bands",
                "/api/facilities", "/api/availability", "/api/bookings"):
        raise ApiError(405, "Method not allowed.")
    raise ApiError(404, "Not found.")
