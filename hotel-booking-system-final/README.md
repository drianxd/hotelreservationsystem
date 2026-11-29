# B&R Mountain Lodge — Hotel Booking System

Blossom & Rise Mountain Lodge: a public website for guests, plus a private staff dashboard.
Built with HTML / CSS / JavaScript, a Python backend and an SQLite database.

## Two separate areas

| | Public website | Staff area |
|---|---|---|
| **Address** | `http://localhost:8000/` | `http://localhost:8000/admin/` |
| **Who** | Anyone | Signed-in **Administrators** and **Front Desk Staff**, on the hotel's own computer only |
| **Contains** | Home, About, room types & photos, facilities, availability (no personal info), room recommendations, reservation form, contact details | Bookings (future / current / archived), this week's guests, guests, customers, booking history, payments, staff accounts, activity log |

No private record is ever sent to the public website, and the public pages contain no code for
reading customers, guests, bookings or payments.

## Run it

You only need **Python 3.8 or newer**. Nothing to install.

* **Windows:** double-click `start-server.bat`
* **Mac / Linux:** `./start-server.sh`
* **For guests on the lodge Wi-Fi:** double-click `start-server-wifi.bat` (Mac / Linux: `./start-server-wifi.sh`) and share the "Public website" link it prints.
* **Or by hand:** `cd backend` then `python server.py` (Windows: `py server.py`)

### First time: your administrator password

On the very first start the console prints a one-time administrator login:

```
  Username:  admin
  Password:  xxxxxxxxxxxx
```

Write it down, open **http://localhost:8000/admin/**, sign in, and you will be asked to choose your
own password straight away. Then, in **Staff & Security**, create an account for each front-desk person.

*Lost the password?* Run `python server.py --reset-password admin` in the `backend` folder.

> If you upgrade from an earlier version, your existing `hotel.db` is kept exactly as it is — only new
> tables (staff, sessions, activity log) and two check-in columns are added. No booking, customer,
> guest or payment record is changed.

## What each role can do

| | Administrator | Front Desk Staff |
|---|---|---|
| Overview & today's check-ins / check-outs | ✅ | ✅ |
| Bookings (future / current / archived), booking history | ✅ | ✅ |
| **Check guests in and out** | ✅ | ✅ |
| **Cancel a booking** (with a reason) | ✅ | ✅ |
| This week's guests, guest records | ✅ | ✅ |
| View, add and edit customers | ✅ | ✅ |
| Booking payment *status* (Paid / Pending…) | ✅ | ✅ |
| **Payment records** (amounts, methods, dates) and updating them | ✅ | ❌ |
| **Rooms: mark out of service / back in service** (reason required, logged) | ✅ | ❌ |
| **Staff accounts** (create, change role, deactivate, reset password) | ✅ | ❌ |
| **Activity log** | ✅ | ❌ |

These limits are enforced **by the server on every request**, not by hiding buttons. A front-desk
user who types an admin address by hand gets "403 – Your role does not have access".

## Cancelling a booking

In **Bookings** (or on today's arrivals in **Overview**), press the red **Cancel booking** button, type a short reason
(at least 3 characters) and confirm.

* The room is **free again straight away** — on the public site and for new reservations.
* The booking is **not deleted**. It moves to the **Cancelled** tab and stays in **Booking History**, showing who
  cancelled it, when, and why. Its payment record is kept too.
* The cancellation is written to the administrator's **Activity log**.
* A guest who is **already checked in** can't be cancelled — check them out instead. Stays that have **already ended** can't be cancelled either.
* **Money:** cancelling does not refund anything. If a booking had been paid, the window warns you, and **Payments** flags the
  payment as "booking cancelled" so an administrator can mark it *Refunded*.
* There is no "undo". If a booking was cancelled by mistake, make a new reservation for the same room and dates.
* To allow **only administrators** to cancel, delete `"cancel"` from the `front_desk` list in `backend/security.py`.

## How the staff area is protected

Every request to `/admin/...` or `/api/admin/...` passes these checks, in this order:

1. **This computer only.** Requests from any other computer get *Access Denied* — even with the right password. (The server looks at the real connection address and the `Host` header; it never trusts `X-Forwarded-For`.)
2. **Signed in.** Otherwise pages redirect to the sign-in page and data requests get `401`.
3. **CSRF token** on every change, plus a same-site origin check, so another website can't make a staff browser do things.
4. **Forced password change** for new accounts, reset accounts and the first admin.
5. **Role check** for the specific action.

Also:

* Passwords are stored only as salted **PBKDF2-SHA256** hashes (600,000 rounds) — never in plain text.
* Sessions use a random token in an `HttpOnly`, `SameSite=Strict` cookie; only the token's hash is stored. They end after **30 minutes idle** or **8 hours**, immediately on **Sign out**, and immediately when an account is deactivated, its role changes or its password changes.
* After **5 wrong passwords** an account is locked for 10 minutes. Unknown usernames and wrong passwords give the same message.
* The public reservation form is rate-limited (15 per hour per address) and the server always calculates prices itself.
* Every sign-in, failed sign-in, check-in/out, customer change, payment change and staff change is written to the **Activity log** (never with passwords).
* The server never serves the `backend/` folder (database and source code) or any hidden file; only `css/`, `js/`, `images/` and the home page are public.
* All database access uses parameterised queries, and text typed by people is escaped before it is shown.
* Security headers are sent on every response (no framing, no content-type sniffing, strict content-security-policy).

## Using it on the lodge's network

By default the server only listens on this computer. To let guests on the same network open the
**public website**, start it with `python server.py --host 0.0.0.0`. The staff area still only works on the
computer running the server (open it there as `http://localhost:8000/admin/`).

Things to know before putting it on the internet:

* Use HTTPS in front of it (a reverse proxy such as Caddy or nginx). Because such a proxy runs on the same
  machine, **do not forward `/admin` or `/api/admin` through it** — keep the staff area off the public internet entirely.
* VS Code Live Server works for the public website (it falls back to sample rooms if the backend is not running). The staff area only works through the backend's own address.

## Folder layout

```
hotel-booking-system/
├── index.html, css/, js/, images/    PUBLIC website
├── admin/                            PRIVATE staff area (login.html, index.html, admin.js, admin.css)
├── backend/
│   ├── server.py                     web server + all access rules
│   ├── security.py                   passwords, sessions, roles, local-only check, audit log
│   ├── public_api.py                 the public API (rooms, availability, reservations)
│   ├── admin_api.py                  the staff API (every route role-checked)
│   ├── database.py, common.py        database setup, shared helpers
│   ├── schema.sql                    the database tables
│   └── hotel.db                      created on first run (your data)
├── start-server.bat / start-server.sh
└── README.md
```

## Start over with fresh sample data

```
cd backend
python server.py --reset
```

This replaces **everything**, including staff accounts, and prints a new first-time admin password.
Other options: `--port 9000` to change the port.

## Public API (no sign-in)

| Method | Path | Purpose |
|---|---|---|
| GET | `/api/rooms` · `/api/room-types` · `/api/price-bands` · `/api/facilities` | room information |
| GET | `/api/availability?check_in=YYYY-MM-DD&check_out=YYYY-MM-DD&guests=2` | which rooms are free |
| POST | `/api/bookings` | `{roomId, name, email, checkIn, checkOut, guests}` → `{reference, roomNumber, checkIn, checkOut, nights, total}` |

Everything else under `/api/admin/` is the staff API: local-only, signed-in, role-checked.

## Before you go live

* Replace the placeholder address, phone and email in the **Contact** section of `index.html`.
* Replace the pictures in `images/` (same file names: `logo.jpg`, `slide-1.jpg` … `slide-4.jpg`, `room-single.jpg`, `room-double.jpg`, `room-twin.jpg`, `room-deluxe.jpg`, `room-family.jpg`, `room-suite.jpg`).
* Back up `backend/hotel.db` regularly — it holds all your records.
