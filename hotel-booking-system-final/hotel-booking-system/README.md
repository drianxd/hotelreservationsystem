# B&R Mountain Lodge — Hotel Booking System

Website (HTML / CSS / JavaScript) + backend (Python) + SQL database (SQLite).

## Run it

You only need **Python 3.8 or newer**. Nothing to install.

**Windows:** double-click `start-server.bat`
**Mac / Linux:** `./start-server.sh`
**Or by hand:**

```
cd backend
python server.py        (on Windows you can also use:  py server.py)
```

Then open **http://localhost:8000** in your browser.

The first run creates `backend/hotel.db` and fills it with sample data.
The footer of the website shows **"Connected to live database"** when everything is working.

> Open the site through `http://localhost:8000`, not by double-clicking `index.html`.
> (If you do open the file directly, or use VS Code Live Server, the site still works as long
> as the backend is running — otherwise it falls back to read-only sample data, and the footer says
> "Offline demo mode".)

## What is saved to the database

| Action on the website | What happens |
|---|---|
| Book Now → Confirm Booking | Creates the customer (or reuses them by email), a guest, the booking, the room link and a *Pending* payment. Rejected if the room is already booked for those dates, out of service, or too small for the party. |
| Check Room Availability → Search | Availability is calculated from real bookings for the dates you choose. |
| Add Customer / Edit | Saved to the `customers` table. Emails must be unique. |
| Everything else (rooms, bookings, guests, payments, dashboard) | Read live from the database. |

Booking status (Future / Current / Archived) is **calculated from the dates**, never stored, so it can't go stale.

## Folder layout

```
hotel-booking-system/
├── index.html, css/, js/, images/      the website
│   └── js/api.js                       the only file that talks to the backend
├── backend/
│   ├── server.py                       REST API + serves the website
│   ├── schema.sql                      the database tables
│   └── hotel.db                        created on first run (your data)
├── start-server.bat / start-server.sh
└── README.md
```

## Start over with fresh sample data

```
cd backend
python server.py --reset
```

(or just delete `backend/hotel.db`). Other option: `--port 9000` to change the port.

## Database (see `backend/schema.sql`)

```
customers 1──N bookings 1──N booking_room_guests N──1 rooms ──N──1 room_types
                  │                         └──N──1 guests        └─N──1 price_bands
                  └──1──N payments N──1 payment_methods      rooms N──M facilities (room_facilities)
```

## API

All responses are JSON. Errors look like `{"error": "message"}` with a 4xx status.

| Method | Path | Purpose |
|---|---|---|
| GET | `/api/health` | is the server up |
| GET | `/api/rooms` | all rooms with facilities and today's status |
| GET | `/api/room-types` · `/api/price-bands` · `/api/facilities` | lookup tables |
| GET | `/api/availability?check_in=YYYY-MM-DD&check_out=YYYY-MM-DD&guests=2` | rooms that fit, each marked `available` / `booked` / `unavailable` for those dates |
| GET | `/api/bookings` | all bookings (`status`: future / current / archived) |
| POST | `/api/bookings` | `{roomId, name, email, checkIn, checkOut, guests}` → 201, or 400 / 404 / 409 |
| GET | `/api/customers` | customers with booking counts |
| POST | `/api/customers` | `{name, email, phone}` |
| PUT | `/api/customers/<id>` | `{name, email, phone}` |
| GET | `/api/guests` | guests |
| GET | `/api/payments` | payments |

## Moving to a C++ backend later

The website only knows this API. To use C++ instead of `server.py`, build a server that answers the
same routes with the same JSON (for example with cpp-httplib + SQLite or MySQL), serve the website
folder from it, and nothing in `index.html`, `css/` or `js/` has to change.
`schema.sql` is plain SQL — for MySQL change `AUTOINCREMENT` to `AUTO_INCREMENT` and the
`datetime('now','localtime')` default to `CURRENT_TIMESTAMP`.

## Security notes

* All database access uses parameterised queries (no SQL is built from user input).
* Text typed by people is HTML-escaped before it is shown on the page.
* The server refuses to serve `backend/` (database and source) and any hidden files.
* It listens on `127.0.0.1` only (your own computer). Don't expose it to a network as-is: there is no
  login, so anyone who can reach it could add or change customers and bookings. A staff login would be
  the next step before real use.
* Prices are always calculated by the server, never trusted from the browser.

## Replacing the pictures

Put your own photos in `images/` using the same file names (`logo.jpg`, `slide-1.jpg` … `slide-4.jpg`,
`room-single.jpg`, `room-double.jpg`, `room-twin.jpg`, `room-deluxe.jpg`, `room-family.jpg`, `room-suite.jpg`).
