
window.escapeHtml = function (value) {
  return String(value ?? "")
    .replaceAll("&",  "&amp;")
    .replaceAll("<",  "&lt;")
    .replaceAll(">",  "&gt;")
    .replaceAll('"',  "&quot;")
    .replaceAll("'",  "&#039;");
};

window.getInitials = function (name) {
  return String(name || "")
    .split(" ")
    .filter(Boolean)
    .map(part => part[0])
    .join("")
    .slice(0, 2)
    .toUpperCase();
};

// ---------------------------------------------------------------------------
// Modal helpers — single consistent strategy: style.display
// ---------------------------------------------------------------------------
window.openModal = function (id) {
  const el = document.getElementById(id);
  if (el) el.style.display = "flex";
};

window.closeModal = function (id) {
  const el = document.getElementById(id);
  if (el) el.style.display = "none";
};

// Close any modal when its backdrop is clicked
document.addEventListener("click", function (e) {
  if (e.target && e.target.classList.contains("modal-overlay")) {
    e.target.style.display = "none";
  }
});

// ---------------------------------------------------------------------------
// Navigation
// ---------------------------------------------------------------------------
window.switchPage = function (page) {
  document.querySelectorAll(".page").forEach(p => p.classList.remove("active"));
  const target = document.getElementById("page-" + page);
  if (target) target.classList.add("active");

  // Highlight correct top-nav button
  const navMap = { dashboard: "Dashboard", events: "Events", invites: "Invites", scanner: "Scanner" };
  document.querySelectorAll(".nav-btn").forEach(btn => {
    btn.classList.toggle("active", btn.textContent.trim() === (navMap[page] || ""));
  });

  // Lazy-load data for the activated page
  const loaders = {
    dashboard: loadDashboard,
    events:    loadEvents,
    invites:   () => loadInvites(appState.currentFilter),
    scanner:   loadRecentCheckins,
    guests:    loadGuests,
    reports:   loadReports,
    users:     loadUsers,
  };
  if (loaders[page]) loaders[page]();
};

window.setSidebarActive = function (el) {
  document.querySelectorAll(".sidebar-item").forEach(i => i.classList.remove("active"));
  if (el) el.classList.add("active");
};

// ---------------------------------------------------------------------------
// Toast notifications
// ---------------------------------------------------------------------------
let _toastTimer = null;

window.showToast = function (msg) {
  let t = document.getElementById("toast");
  if (!t) {
    t = document.createElement("div");
    t.id = "toast";
    t.style.cssText = [
      "position:fixed", "bottom:24px", "left:50%", "transform:translateX(-50%)",
      "background:#1A1A1A", "border:0.5px solid rgba(201,168,76,0.4)",
      "color:#F5F5F0", "padding:10px 20px", "border-radius:10px",
      "font-size:13px", "z-index:9999", "transition:opacity 0.3s",
      "min-width:240px", "text-align:center"
    ].join(";");
    document.body.appendChild(t);
  }
  t.textContent    = msg;
  t.style.opacity  = "1";
  clearTimeout(_toastTimer);
  _toastTimer = setTimeout(() => { t.style.opacity = "0"; }, 2800);
};

// ---------------------------------------------------------------------------
// HTTP helpers
// ---------------------------------------------------------------------------
window.apiGet = async function (url) {
  const res = await fetch(url, { headers: { Accept: "application/json" } });
  if (!res.ok) throw new Error(await res.text());
  return res.json();
};

window.apiSend = async function (url, payload = {}, method = "POST") {
  const res = await fetch(url, {
    method,
    headers: { "Content-Type": "application/json", Accept: "application/json" },
    body: JSON.stringify(payload),
  });
  if (!res.ok) throw new Error(await res.text());
  return res.json();
};
