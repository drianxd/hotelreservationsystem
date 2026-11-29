/* =========================================================
   API.JS
   Connects the frontend to the backend (backend/server.py).

   How it works:
   - On page load, loadAllData() asks the backend for everything and
     replaces the sample data in rooms.js / bookings.js with real data.
   - If the backend can't be reached, the built-in sample data stays
     in place ("offline demo mode") so the page still works.

   When the page is served by the backend itself (http://localhost:8000)
   requests go to the same origin. If you open the HTML some other way
   (e.g. VS Code Live Server) requests go to http://localhost:8000.
   Override by setting window.API_BASE before this script loads.
   ========================================================= */

const API_BASE = window.API_BASE !== undefined
  ? window.API_BASE
  : (location.port === "8000" ? "" : "http://localhost:8000");

let backendOnline = false;

/* ---------- Low-level request helper ---------- */
async function apiRequest(method, path, body, timeoutMs = 8000) {
  const controller = new AbortController();
  const timer = setTimeout(() => controller.abort(), timeoutMs);
  const options = { method, headers: {}, signal: controller.signal };
  if (body !== undefined) {
    options.headers["Content-Type"] = "application/json";
    options.body = JSON.stringify(body);
  }

  try {
    const response = await fetch(API_BASE + path, options);
    let data = null;
    try { data = await response.json(); } catch (e) { /* empty body */ }
    if (!response.ok) {
      const error = new Error((data && data.error) || `Request failed (${response.status})`);
      error.status = response.status;
      throw error;
    }
    return data;
  } finally {
    clearTimeout(timer);
  }
}

const apiGet = (path) => apiRequest("GET", path);
const apiPost = (path, body) => apiRequest("POST", path, body);
const apiPut = (path, body) => apiRequest("PUT", path, body);

/* ---------- Helpers to shape server data for the UI ---------- */
function typeImageKey(typeName) {
  return String(typeName || "").split(" ")[0].toLowerCase();   // "Deluxe Room" -> "deluxe"
}

// Room photos are chosen by room type (see IMG in rooms.js)
function enrichRoom(room) {
  const type = mockRoomTypes.find((t) => t.id === room.roomTypeId);
  return { ...room, image: IMG[typeImageKey(type && type.name)] || IMG.deluxe };
}

// "2026-11-15" -> Date at local midnight
function parseServerDate(text) {
  return text ? new Date(text + "T00:00:00") : null;
}

function replaceContents(target, items) {
  target.splice(0, target.length, ...items);
}

/* ---------- Load everything from the backend ---------- */
async function loadAllData() {
  try {
    await apiRequest("GET", "/api/health", undefined, 2500);
  } catch (e) {
    backendOnline = false;
    return false;
  }

  try {
    const [types, bands, facilities, rooms, customers, guests, bookings, payments] = await Promise.all([
      apiGet("/api/room-types"),
      apiGet("/api/price-bands"),
      apiGet("/api/facilities"),
      apiGet("/api/rooms"),
      apiGet("/api/customers"),
      apiGet("/api/guests"),
      apiGet("/api/bookings"),
      apiGet("/api/payments"),
    ]);

    replaceContents(mockRoomTypes, types.map((t) => ({ ...t, image: IMG[typeImageKey(t.name)] || IMG.deluxe })));
    replaceContents(mockPriceBands, bands);
    replaceContents(mockFacilities, facilities);
    replaceContents(mockRooms, rooms.map(enrichRoom));
    replaceContents(mockCustomers, customers);
    replaceContents(mockGuests, guests);
    replaceContents(mockBookings, bookings.map((b) => ({
      ...b,
      checkIn: parseServerDate(b.checkIn),
      checkOut: parseServerDate(b.checkOut),
      bookingDate: parseServerDate(b.bookingDate),
    })));
    replaceContents(mockPayments, payments.map((p) => ({ ...p, date: parseServerDate(p.date) })));

    backendOnline = true;
    return true;
  } catch (e) {
    console.error("Could not load data from the backend:", e);
    backendOnline = false;
    return false;
  }
}
