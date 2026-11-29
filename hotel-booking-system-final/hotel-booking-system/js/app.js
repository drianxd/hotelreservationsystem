/* =========================================================
   APP.JS
   Navigation, hero slideshow, toasts, modals, availability
   search, filters/tabs, and app initialisation.
   ========================================================= */

/* ---------- Toasts ---------- */
function showToast(message, type = "success") {
  const stack = document.getElementById("toastStack");
  if (!stack) return;
  const toast = document.createElement("div");
  toast.className = "toast" + (type === "error" ? " toast-error" : "");
  toast.textContent = message;
  stack.appendChild(toast);
  setTimeout(() => {
    toast.style.transition = "opacity .3s ease";
    toast.style.opacity = "0";
    setTimeout(() => toast.remove(), 300);
  }, 3200);
}

/* ---------- Mobile nav ---------- */
function initMobileNav() {
  const toggle = document.getElementById("navToggle");
  const links = document.getElementById("navLinks");
  if (!toggle || !links) return;

  toggle.addEventListener("click", () => {
    const isOpen = links.classList.toggle("is-open");
    toggle.setAttribute("aria-expanded", String(isOpen));
  });

  links.querySelectorAll(".nav-link").forEach((link) => {
    link.addEventListener("click", () => {
      links.classList.remove("is-open");
      toggle.setAttribute("aria-expanded", "false");
    });
  });
}

/* ---------- Scroll-spy active nav link ---------- */
function initScrollSpy() {
  const sections = document.querySelectorAll("main > section[id], .intro[id]");
  const navLinks = document.querySelectorAll(".nav-link");

  const observer = new IntersectionObserver(
    (entries) => {
      entries.forEach((entry) => {
        if (!entry.isIntersecting) return;
        const id = entry.target.getAttribute("id");
        navLinks.forEach((link) => {
          link.classList.toggle("active", link.getAttribute("href") === `#${id}`);
        });
      });
    },
    { rootMargin: "-45% 0px -50% 0px" }
  );

  sections.forEach((s) => observer.observe(s));
}

/* ---------- Hero slideshow ---------- */
function initSlideshow() {
  const slidesEl = document.getElementById("slides");
  if (!slidesEl) return;
  const slides = Array.from(slidesEl.querySelectorAll(".slide"));
  const dotsWrap = document.getElementById("slideDots");
  const prevBtn = document.getElementById("slidePrev");
  const nextBtn = document.getElementById("slideNext");
  let current = 0;
  let timer;

  dotsWrap.innerHTML = slides.map((_, i) => `<button class="slide-dot${i === 0 ? " is-active" : ""}" data-index="${i}" aria-label="Go to slide ${i + 1}"></button>`).join("");
  const dots = Array.from(dotsWrap.querySelectorAll(".slide-dot"));

  function goTo(index) {
    slides[current].classList.remove("is-active");
    dots[current].classList.remove("is-active");
    current = (index + slides.length) % slides.length;
    slides[current].classList.add("is-active");
    dots[current].classList.add("is-active");
  }

  function next() { goTo(current + 1); }
  function prev() { goTo(current - 1); }

  function startTimer() { timer = setInterval(next, 5500); }
  function stopTimer() { clearInterval(timer); }

  nextBtn.addEventListener("click", () => { next(); stopTimer(); startTimer(); });
  prevBtn.addEventListener("click", () => { prev(); stopTimer(); startTimer(); });
  dots.forEach((dot) => dot.addEventListener("click", () => { goTo(Number(dot.dataset.index)); stopTimer(); startTimer(); }));

  const slideshowEl = document.getElementById("slideshow");
  slideshowEl.addEventListener("mouseenter", stopTimer);
  slideshowEl.addEventListener("mouseleave", startTimer);

  startTimer();
}

/* ---------- Modals ---------- */
function openModal(backdropId) { document.getElementById(backdropId).classList.add("is-open"); }
function closeModal(backdropId) { document.getElementById(backdropId).classList.remove("is-open"); }

function initModals() {
  document.querySelectorAll("[data-close-modal]").forEach((btn) => btn.addEventListener("click", () => closeModal("modalBackdrop")));
  document.querySelectorAll("[data-close-booking-modal]").forEach((btn) => btn.addEventListener("click", () => closeModal("bookingModalBackdrop")));
  document.querySelectorAll("[data-close-customer-modal]").forEach((btn) => btn.addEventListener("click", () => closeModal("customerModalBackdrop")));

  [["modalBackdrop"], ["bookingModalBackdrop"], ["customerModalBackdrop"]].forEach(([id]) => {
    document.getElementById(id).addEventListener("click", (e) => {
      if (e.target.id === id) closeModal(id);
    });
  });

  document.addEventListener("keydown", (e) => {
    if (e.key === "Escape") {
      closeModal("modalBackdrop");
      closeModal("bookingModalBackdrop");
      closeModal("customerModalBackdrop");
    }
  });
}

/* ---------- Local-date helper (toISOString() would use UTC and can be a day off) ---------- */
function toLocalISO(date) {
  const y = date.getFullYear();
  const m = String(date.getMonth() + 1).padStart(2, "0");
  const d = String(date.getDate()).padStart(2, "0");
  return `${y}-${m}-${d}`;
}

/* ---------- Room view / book buttons (work anywhere on the page) ---------- */
function initRoomActionDelegation() {
  document.addEventListener("click", async (e) => {
    const viewBtn = e.target.closest(".btn-view-room");
    if (viewBtn) {
      const roomId = viewBtn.dataset.roomId;
      document.getElementById("roomDetailContent").innerHTML = await getRoomDetailHTML(roomId);
      openModal("modalBackdrop");
      return;
    }

    const bookBtn = e.target.closest(".btn-book-room");
    if (bookBtn) {
      if (bookBtn.hasAttribute("disabled")) return;
      openBookingModal(Number(bookBtn.dataset.roomId));
      return;
    }

    const typeBtn = e.target.closest(".btn-view-type");
    if (typeBtn) {
      const typeName = typeBtn.dataset.type;
      document.querySelectorAll(".filter-chip").forEach((c) => c.classList.toggle("active", c.dataset.filter === typeName));
      renderRooms(typeName);
      document.getElementById("rooms").scrollIntoView({ behavior: "smooth" });
    }
  });
}

/* ---------- Booking modal ---------- */
function openBookingModal(roomId) {
  const room = mockRooms.find((r) => r.id === roomId);
  document.getElementById("bookRoomId").value = roomId;

  const summary = document.getElementById("bookRoomSummary");
  const guestsInput = document.getElementById("bookGuests");
  if (room) {
    summary.textContent = `Room ${room.number} \u00B7 ${roomTypeOf(room).name} \u00B7 ${formatPHP(room.basePrice)} / night \u00B7 up to ${room.maxGuests} guest${room.maxGuests > 1 ? "s" : ""}`;
    guestsInput.max = room.maxGuests;
  }

  // carry over the dates and guest count already chosen in the availability search
  const searchIn = document.getElementById("checkIn").value;
  const searchOut = document.getElementById("checkOut").value;
  const searchGuests = Number(document.getElementById("guestCount").value);
  if (searchIn) document.getElementById("bookCheckIn").value = searchIn;
  if (searchOut) document.getElementById("bookCheckOut").value = searchOut;
  if (searchGuests) guestsInput.value = room ? Math.min(searchGuests, room.maxGuests) : searchGuests;

  updateBookingEstimate();
  closeModal("modalBackdrop");
  openModal("bookingModalBackdrop");
}

function updateBookingEstimate() {
  const el = document.getElementById("bookEstimate");
  const room = mockRooms.find((r) => r.id === Number(document.getElementById("bookRoomId").value));
  const checkIn = document.getElementById("bookCheckIn").value;
  const checkOut = document.getElementById("bookCheckOut").value;

  if (!room || !checkIn || !checkOut || new Date(checkOut) <= new Date(checkIn)) {
    el.textContent = "";
    return;
  }
  const nights = Math.round((new Date(checkOut) - new Date(checkIn)) / 86400000);
  el.textContent = `${nights} night${nights > 1 ? "s" : ""} \u00D7 ${formatPHP(room.basePrice)} = ${formatPHP(nights * room.basePrice)}`;
}

/* ---------- Booking form ---------- */
function initBookingForm() {
  const form = document.getElementById("bookingForm");
  if (!form) return;

  ["bookCheckIn", "bookCheckOut"].forEach((id) => {
    document.getElementById(id).addEventListener("change", updateBookingEstimate);
  });

  form.addEventListener("submit", async (e) => {
    e.preventDefault();
    const roomId = Number(document.getElementById("bookRoomId").value);
    const name = document.getElementById("bookName").value.trim();
    const email = document.getElementById("bookEmail").value.trim();
    const checkIn = document.getElementById("bookCheckIn").value;
    const checkOut = document.getElementById("bookCheckOut").value;
    const guests = Number(document.getElementById("bookGuests").value);

    if (!name || !email || !checkIn || !checkOut) {
      showToast("Please fill in every field before confirming.", "error");
      return;
    }
    if (new Date(checkOut) <= new Date(checkIn)) {
      showToast("Check-out must be after check-in.", "error");
      return;
    }
    if (checkIn < toLocalISO(new Date())) {
      showToast("Check-in cannot be in the past.", "error");
      return;
    }
    if (!Number.isInteger(guests) || guests < 1) {
      showToast("Please enter a valid number of guests.", "error");
      return;
    }

    // Offline demo mode: nothing is saved
    if (!backendOnline) {
      closeModal("bookingModalBackdrop");
      form.reset();
      setDefaultDates();
      showToast(`Demo mode: booking for ${name} was not saved (backend offline).`);
      return;
    }

    const submitBtn = form.querySelector('button[type="submit"]');
    submitBtn.disabled = true;
    submitBtn.textContent = "Booking\u2026";
    try {
      const booking = await apiPost("/api/bookings", { roomId, name, email, checkIn, checkOut, guests });
      closeModal("bookingModalBackdrop");
      form.reset();
      setDefaultDates();
      showToast(`Booking ${booking.id} confirmed for ${name}.`);
      await refreshAll();
      rerunAvailabilitySearch();
    } catch (err) {
      showToast(err.message, "error");
      if (err.status === 409) await refreshAll();   // someone else may have taken the room
    } finally {
      submitBtn.disabled = false;
      submitBtn.textContent = "Confirm Booking";
    }
  });
}

/* ---------- Customer form (add + edit) ---------- */
function openCustomerModal(customer) {
  document.getElementById("customerModalTitle").textContent = customer ? "Edit Customer" : "Add Customer";
  document.getElementById("custId").value = customer ? customer.id : "";
  document.getElementById("custName").value = customer ? customer.name : "";
  document.getElementById("custEmail").value = customer ? customer.email : "";
  document.getElementById("custPhone").value = customer ? customer.phone : "";
  openModal("customerModalBackdrop");
}

function initCustomerForm() {
  const addBtn = document.getElementById("addCustomerBtn");
  const form = document.getElementById("customerForm");
  if (addBtn) addBtn.addEventListener("click", () => openCustomerModal(null));

  if (form) {
    form.addEventListener("submit", async (e) => {
      e.preventDefault();
      const id = document.getElementById("custId").value;
      const name = document.getElementById("custName").value.trim();
      const email = document.getElementById("custEmail").value.trim();
      const phone = document.getElementById("custPhone").value.trim();
      if (!name || !email || !phone) {
        showToast("Please complete all customer details.", "error");
        return;
      }

      if (!backendOnline) {
        // Offline demo mode: changes live only until the page is refreshed
        if (id) {
          const existing = mockCustomers.find((c) => c.id === Number(id));
          if (existing) Object.assign(existing, { name, email, phone });
        } else {
          const newId = Math.max(0, ...mockCustomers.map((c) => c.id)) + 1;
          mockCustomers.push({ id: newId, name, email, phone });
        }
        renderCustomers();
        closeModal("customerModalBackdrop");
        form.reset();
        showToast(`Demo mode: ${name} saved locally only.`);
        return;
      }

      try {
        if (id) await apiPut(`/api/customers/${id}`, { name, email, phone });
        else await apiPost("/api/customers", { name, email, phone });
        closeModal("customerModalBackdrop");
        form.reset();
        showToast(id ? `${name} updated.` : `${name} added to Customers.`);
        await refreshAll();
      } catch (err) {
        showToast(err.message, "error");
      }
    });
  }

  document.addEventListener("click", (e) => {
    const viewBtn = e.target.closest(".btn-view-customer");
    if (viewBtn) {
      const c = mockCustomers.find((x) => x.id === Number(viewBtn.dataset.id));
      if (c) showToast(`${c.name} \u00B7 ${c.email} \u00B7 ${c.phone}`);
    }
    const editBtn = e.target.closest(".btn-edit-customer");
    if (editBtn) {
      const c = mockCustomers.find((x) => x.id === Number(editBtn.dataset.id));
      if (c) openCustomerModal(c);
    }
  });
}

/* ---------- Availability search ---------- */
function rerunAvailabilitySearch() {
  const results = document.getElementById("availabilityResults");
  if (results && results.innerHTML.trim()) document.getElementById("availabilityForm").requestSubmit();
}

function initAvailabilityForm() {
  const form = document.getElementById("availabilityForm");
  const resultsEl = document.getElementById("availabilityResults");
  if (!form) return;

  form.addEventListener("submit", async (e) => {
    e.preventDefault();
    const checkIn = document.getElementById("checkIn").value;
    const checkOut = document.getElementById("checkOut").value;
    const guestCount = Number(document.getElementById("guestCount").value);
    const roomCount = Number(document.getElementById("roomCount").value);

    if (!checkIn || !checkOut) {
      showToast("Please choose both a check-in and a check-out date.", "error");
      return;
    }
    if (new Date(checkOut) <= new Date(checkIn)) {
      showToast("Check-out must be after check-in.", "error");
      return;
    }

    let rooms;
    let nights = null;
    if (backendOnline) {
      try {
        const data = await apiGet(`/api/availability?check_in=${checkIn}&check_out=${checkOut}&guests=${guestCount}`);
        rooms = data.rooms.map(enrichRoom);
        nights = data.nights;
      } catch (err) {
        showToast(err.message, "error");
        return;
      }
    } else {
      rooms = (await getRooms()).filter((r) => r.maxGuests >= guestCount);
    }

    // available first, then fully booked, then unavailable
    const rank = { available: 0, booked: 1, unavailable: 2 };
    rooms = [...rooms].sort((a, b) => rank[a.status] - rank[b.status]);
    const available = rooms.filter((r) => r.status === "available");

    const nightsText = nights ? ` for ${nights} night${nights > 1 ? "s" : ""}` : "";
    const shortage = available.length < roomCount
      ? `<p class="availability-note">You asked for ${roomCount} rooms, but only ${available.length} ${available.length === 1 ? "is" : "are"} free for these dates.</p>`
      : "";

    resultsEl.innerHTML = `
      <p class="availability-summary"><strong>${available.length}</strong> of ${rooms.length} suitable rooms available for ${guestCount} guest${guestCount > 1 ? "s" : ""}${nightsText}.</p>
      ${shortage}
      <div class="room-grid">${rooms.length ? rooms.map(roomCardHTML).join("") : `<div class="empty-state">No rooms fit that guest count yet.</div>`}</div>
    `;
    showToast("Availability updated.");
  });
}

/* ---------- Room filter chips ---------- */
function initRoomFilters() {
  const bar = document.getElementById("roomFilterBar");
  if (!bar) return;
  bar.addEventListener("click", (e) => {
    const chip = e.target.closest(".filter-chip");
    if (!chip) return;
    bar.querySelectorAll(".filter-chip").forEach((c) => c.classList.remove("active"));
    chip.classList.add("active");
    renderRooms(chip.dataset.filter);
  });
}

/* ---------- Booking tabs ---------- */
function initBookingTabs() {
  const bar = document.getElementById("bookingTabs");
  if (!bar) return;
  bar.addEventListener("click", (e) => {
    const tab = e.target.closest(".tab");
    if (!tab) return;
    bar.querySelectorAll(".tab").forEach((t) => t.classList.remove("active"));
    tab.classList.add("active");
    renderBookings(tab.dataset.tab);
  });
}

/* ---------- Recommendation form ---------- */
function initRecommendForm() {
  const form = document.getElementById("recommendForm");
  if (form) form.addEventListener("submit", handleRecommendSubmit);
}

/* ---------- Default date inputs ---------- */
function setDefaultDates() {
  const today = new Date();
  const inThree = new Date(); inThree.setDate(today.getDate() + 3);
  const inSix = new Date(); inSix.setDate(today.getDate() + 6);

  const ci = document.getElementById("checkIn");
  const co = document.getElementById("checkOut");
  if (ci) { ci.value = toLocalISO(inThree); ci.min = toLocalISO(today); }
  if (co) { co.value = toLocalISO(inSix); co.min = toLocalISO(inThree); }

  const bci = document.getElementById("bookCheckIn");
  const bco = document.getElementById("bookCheckOut");
  if (bci) { bci.value = toLocalISO(inThree); bci.min = toLocalISO(today); }
  if (bco) { bco.value = toLocalISO(inSix); bco.min = toLocalISO(today); }
}

/* ---------- Loading + rendering everything ---------- */
function currentRoomFilter() {
  const chip = document.querySelector("#roomFilterBar .filter-chip.active");
  return chip ? chip.dataset.filter : "all";
}
function currentBookingTab() {
  const tab = document.querySelector("#bookingTabs .tab.active");
  return tab ? tab.dataset.tab : "future";
}

function renderAll() {
  renderRooms(currentRoomFilter());
  renderRoomTypes();
  renderFacilities();
  renderFacilityLookup();
  renderRecommendationChecks();
  renderBookings(currentBookingTab());
  renderWeekGuests();
  renderGuestDirectory();
  renderCustomers();
  renderPayments();
  renderDashboard();
}

function updateBackendStatus() {
  const el = document.getElementById("backendStatus");
  if (!el) return;
  el.textContent = backendOnline ? "Connected to live database" : "Offline demo mode \u2014 sample data";
  el.classList.toggle("is-online", backendOnline);
}

// Fetch the latest data (or keep the sample data if offline) and redraw the page
async function refreshAll() {
  await loadAllData();
  updateBackendStatus();
  renderAll();
}

/* ---------- Init ---------- */
document.addEventListener("DOMContentLoaded", async () => {
  initMobileNav();
  initScrollSpy();
  initSlideshow();
  initModals();
  initRoomActionDelegation();
  initBookingForm();
  initCustomerForm();
  initAvailabilityForm();
  initRoomFilters();
  initBookingTabs();
  initRecommendForm();
  setDefaultDates();

  await refreshAll();
  if (!backendOnline) {
    showToast("Backend not reachable \u2014 showing sample data. Start the server to use the live database.", "error");
  }
});
