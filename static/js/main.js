
// ──────────────────────────────────────────────────────────────────────
// Utilities
// ──────────────────────────────────────────────────────────────────────
function esc(v) {
  return String(v ?? "")
    .replace(/&/g,"&amp;").replace(/</g,"&lt;").replace(/>/g,"&gt;")
    .replace(/"/g,"&quot;").replace(/'/g,"&#039;");
}

async function apiPost(url, body) {
  const res = await fetch(url, {
    method:  "POST",
    headers: { "Content-Type": "application/json", Accept: "application/json" },
    body:    JSON.stringify(body),
  });
  const data = await res.json().catch(() => ({}));
  if (!res.ok) throw new Error(data.error || "Request failed");
  return data;
}

let _toastTimer;
function showToast(msg, type = "info") {
  let t = document.getElementById("toast");
  if (!t) {
    t = document.createElement("div");
    t.id = "toast";
    Object.assign(t.style, {
      position:"fixed", bottom:"24px", left:"50%",
      transform:"translateX(-50%)",
      background:"#1A1A1A",
      border:"0.5px solid rgba(201,168,76,0.4)",
      color:"#F0EDE6",
      padding:"10px 22px",
      borderRadius:"12px",
      fontSize:"13px",
      zIndex:"9999",
      transition:"opacity 0.3s",
      minWidth:"240px",
      textAlign:"center",
      fontFamily:"'Outfit',sans-serif",
    });
    document.body.appendChild(t);
  }
  t.textContent = msg;
  t.style.opacity = "1";
  if (type === "error") t.style.borderColor = "rgba(231,76,60,0.5)";
  else t.style.borderColor = "rgba(201,168,76,0.4)";
  clearTimeout(_toastTimer);
  _toastTimer = setTimeout(() => { t.style.opacity = "0"; }, 3000);
}

// ──────────────────────────────────────────────────────────────────────
// Page navigation
// ──────────────────────────────────────────────────────────────────────
window.switchPage = function (page) {
  document.querySelectorAll(".page").forEach(p => p.classList.remove("active"));
  const target = document.getElementById("page-" + page);
  if (target) target.classList.add("active");

  const NAV_LABELS = { dashboard:"Dashboard", events:"Events", invites:"Invites", scanner:"Scanner" };
  document.querySelectorAll(".nav-btn").forEach(btn => {
    btn.classList.toggle("active", btn.textContent.trim() === (NAV_LABELS[page] || ""));
  });
};

window.setSidebarActive = function (el) {
  document.querySelectorAll(".sidebar-item").forEach(i => i.classList.remove("active"));
  if (el) el.classList.add("active");
};

// ──────────────────────────────────────────────────────────────────────
// Modal open / close
// ──────────────────────────────────────────────────────────────────────
window.openModal = function (id) {
  const el = document.getElementById(id);
  if (el) el.style.display = "flex";
};

window.closeModal = function (id) {
  const el = document.getElementById(id);
  if (el) el.style.display = "none";
};

// Close on backdrop click
document.addEventListener("click", e => {
  if (e.target?.classList.contains("modal-overlay")) e.target.style.display = "none";
});

// ──────────────────────────────────────────────────────────────────────
// Mobile menu
// ──────────────────────────────────────────────────────────────────────
window.toggleMobileMenu = function () {
  const menu = document.getElementById("mobile-menu");
  if (!menu) return;
  const open = menu.classList.toggle("active");
  document.body.classList.toggle("menu-open", open);
};

// ──────────────────────────────────────────────────────────────────────
// Invite tab filter — filters pre-rendered rows by data-status attribute
// ──────────────────────────────────────────────────────────────────────
window.filterInvites = function (status, tabEl) {
  document.querySelectorAll(".tabs .tab").forEach(t => t.classList.remove("active"));
  if (tabEl) tabEl.classList.add("active");

  document.querySelectorAll("#invites-tbody tr[data-status]").forEach(row => {
    row.style.display = (status === "all" || row.dataset.status === status) ? "" : "none";
  });
};

// ──────────────────────────────────────────────────────────────────────
// Event detail modal — reads from embedded JSON
// ──────────────────────────────────────────────────────────────────────
let _eventsData = [];
document.addEventListener("DOMContentLoaded", () => {
  try {
    const raw = document.getElementById("events-json")?.textContent;
    if (raw) _eventsData = JSON.parse(raw);
  } catch (_) { _eventsData = []; }
});

window.openEventDetail = function (id) {
  const ev = _eventsData.find(e => e.id === id);
  if (!ev) return;
  const pct = ev.acceptance_pct || 0;
  document.getElementById("detail-title").textContent = ev.name;
  document.getElementById("detail-body").innerHTML = `
    <div style="display:grid;grid-template-columns:1fr 1fr;gap:8px;margin-bottom:1rem">
      <div class="stat-card"><div class="stat-label">Date</div>
        <div style="font-size:14px;font-weight:500;color:var(--iv-white)">${esc(ev.date||'—')}</div></div>
      <div class="stat-card"><div class="stat-label">Venue</div>
        <div style="font-size:13px;font-weight:500;color:var(--iv-white)">${esc(ev.venue||'—')}</div></div>
      <div class="stat-card"><div class="stat-label">Capacity</div>
        <div class="stat-value" style="font-size:24px">${ev.capacity||'—'}</div></div>
      <div class="stat-card"><div class="stat-label">Max Seats/Invite</div>
        <div class="stat-value" style="font-size:24px">${ev.seats||'—'}</div></div>
    </div>
    <div class="card" style="margin-bottom:1rem">
      <div style="display:flex;justify-content:space-between;margin-bottom:8px">
        <span style="font-size:12px;color:var(--iv-muted)">Acceptance rate</span>
        <span style="font-size:12px;color:var(--iv-gold)">${pct}%</span>
      </div>
      <div class="progress-bar"><div class="progress-fill" style="width:${pct}%"></div></div>
      <div style="display:flex;justify-content:space-between;margin-top:12px;font-size:12px">
        <span>Invited: <b style="color:var(--iv-white)">${ev.inv_total}</b></span>
        <span>Accepted: <b style="color:var(--iv-success)">${ev.inv_accepted}</b></span>
        <span>In: <b style="color:var(--iv-gold)">${ev.inv_confirmed}</b></span>
        <span>Declined: <b style="color:var(--iv-danger)">${ev.inv_declined}</b></span>
      </div>
    </div>
    <div style="display:flex;gap:8px">
      <button class="btn btn-gold" style="flex:1"
              onclick="openAddGuestForEvent(${ev.id},'${esc(ev.name)}');closeModal('modal-event-detail')">
        + Invite Guest
      </button>
      <button class="btn btn-outline" onclick="closeModal('modal-event-detail')">Close</button>
    </div>`;
  openModal("modal-event-detail");
};

// ──────────────────────────────────────────────────────────────────────
// Add Guest helpers
// ──────────────────────────────────────────────────────────────────────
function openAddGuestForEvent(eventId, eventName) {
  /* ── Pre-select event if called from event card ── */
  var sel = document.getElementById('g-event');
  if (sel && eventId) sel.value = eventId;
 
  /* ── Reset all fields to clean state ── */
  var waBox    = document.getElementById('g-send-wa');
  var emailBox = document.getElementById('g-send-email');
  if (waBox)    waBox.checked    = false;
  if (emailBox) emailBox.checked = false;
 
  var nameEl   = document.getElementById('g-name');
  var seatsEl  = document.getElementById('g-seats');
  var phoneEl  = document.getElementById('g-phone');
  var emailEl  = document.getElementById('g-email');
  if (nameEl)  nameEl.value  = '';
  if (seatsEl) seatsEl.value = '';
  if (phoneEl) phoneEl.value = '';
  if (emailEl) emailEl.value = '';
 
  /* ── Reset wrappers and button via toggleGuestModalFields ── */
  toggleGuestModalFields();
 
  openModal('modal-add-guest');
}

window.submitAddGuest = async function () {
  const btn = document.getElementById('send-invite-btn');
  btn.disabled = true;

  // 1. Gather core form variables
  const eventId = document.getElementById('g-event').value;
  const name    = document.getElementById('g-name').value;
  const seats   = document.getElementById('g-seats').value;
  
  const sendWhatsApp = document.getElementById('g-send-wa').checked;
  const sendEmail    = document.getElementById('g-send-email').checked;

  const phone = document.getElementById('g-country-code').value + document.getElementById('g-phone').value;
  const email = document.getElementById('g-email').value;

  // 2. Build the array of calls dynamically
  let calls = [];
  
  if (sendWhatsApp) {
    calls.push({
      send_via: "whatsapp", // Exactly what the backend expects
      phone: phone,
      email: null
    });
  }
  
  if (sendEmail) {
    calls.push({
      send_via: "email",    // Exactly what the backend expects
      email: email,
      phone: null
    });
  }

  // Sanity check
  if (calls.length === 0) {
    alert("Please select at least one delivery method.");
    btn.disabled = false;
    return;
  }

  let errors = [];
  let warnings = [];

  // 3. Dispatch requests sequentially
  function runNext(i) {
    if (i >= calls.length) {
      if (btn) { btn.disabled = false; toggleGuestModalFields(); }
      if (errors.length)   { alert(errors.join('\n')); return; }
      if (warnings.length) { alert(warnings.join('\n')); }
      closeModal('modal-add-guest');
      location.reload();
      return;
    }

    // Merge core variables with the specific channel variables
    const payload = Object.assign(
      { event_id: eventId, name: name, seats: seats },
      calls[i]
    );

    console.log('[IVACCESS] Firing call', i + 1, 'of', calls.length, '→', JSON.stringify(payload));

    // Ensure your apiFetch includes the 'Content-Type': 'application/json' header 
    // if it isn't configured globally.
    apiFetch('/invites/add', { 
        method: 'POST', 
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(payload) 
    })
      .then(function (r) {
        console.log('[IVACCESS] HTTP', r.status, 'for', calls[i].send_via);
        return r.json();
      })
      .then(function (d) {
        console.log('[IVACCESS] Response:', JSON.stringify(d));
        if (d.error)   errors.push(d.error);
        if (d.warning) warnings.push(d.warning);
        runNext(i + 1);
      })
      .catch(function (err) {
        console.error('[IVACCESS] Fetch error on', calls[i].send_via, err);
        errors.push('Network error on ' + calls[i].send_via + ' delivery.');
        runNext(i + 1);
      });
  }

  // Start the loop
  runNext(0);
};

// ──────────────────────────────────────────────────────────────────────
// Invite actions (all reload page on success)
// ──────────────────────────────────────────────────────────────────────
window.sendWhatsApp = async function (id) {
  try {
    const res = await apiPost(`/invites/${id}/send-whatsapp`, {});
    showToast(res.message || "Sent.");
    if (res.reload) setTimeout(() => location.reload(), 800);
  } catch (err) { showToast(err.message, "error"); }
};

window.sendQR = async function (id) {
  try {
    const res = await apiPost(`/invites/${id}/send-qr`, {});
    showToast(res.message || "QR sent.");
    if (res.reload) setTimeout(() => location.reload(), 800);
  } catch (err) { showToast(err.message, "error"); }
};

window.resendInvite = async function (id) {
  try {
    const res = await apiPost(`/invites/${id}/resend`, {});
    showToast(res.message || "Resent.");
    if (res.reload) setTimeout(() => location.reload(), 800);
  } catch (err) { showToast(err.message, "error"); }
};

// ──────────────────────────────────────────────────────────────────────
// QR view modal
// ──────────────────────────────────────────────────────────────────────
window.viewQRCode = function (code, name, eventName, seats) {
  document.getElementById("qr-modal-title").textContent = `${name} — ${eventName}`;
  document.getElementById("qr-modal-body").innerHTML = `
    <div style="margin-bottom:12px;color:var(--iv-muted);font-size:13px;">
      ${seats} seat(s) allocated
    </div>
    <div class="qr-block" style="margin:0 auto 1rem;display:inline-block;">
      <img src="/scanner/qr/${esc(code)}" alt="QR Code" width="160" height="160"
           style="display:block;border-radius:4px;">
    </div>
    <div style="background:rgba(201,168,76,0.1);border-radius:8px;padding:8px 14px;
                font-size:12px;color:var(--iv-gold);font-family:'DM Mono',monospace;
                letter-spacing:1px;">${esc(code)}</div>`;
  openModal("modal-qr-view");
};

// ──────────────────────────────────────────────────────────────────────
// Add User (AJAX — admin only)
// ──────────────────────────────────────────────────────────────────────
window.submitAddUser = async function () {
  const fullName = document.getElementById("u-full-name")?.value.trim();
  const username = document.getElementById("u-username")?.value.trim();
  const email    = document.getElementById("u-email")?.value.trim();
  const password = document.getElementById("u-password")?.value;
  const role     = document.getElementById("u-role")?.value;

  if (!fullName || !username || !email || !password || !role) {
    showToast("Please fill in all fields.", "error"); return;
  }
  try {
    const res = await apiPost("/dashboard/users/add", { full_name: fullName, username, email, password, role });
    showToast(res.message || "User created.");
    closeModal("modal-add-user");
    if (res.reload) setTimeout(() => location.reload(), 800);
  } catch (err) { showToast(err.message, "error"); }
};

// ──────────────────────────────────────────────────────────────────────
// Scanner — manual verify
// ──────────────────────────────────────────────────────────────────────
window.triggerScan = function () {
  // In production wire this to a camera library (e.g. html5-qrcode)
  showToast("Camera scanner not yet connected — use manual code below.");
};

window.manualVerify = async function () {
  const code = (document.getElementById("manual-code")?.value || "").trim();
  if (!code) return;

  try {
    const res  = await apiPost("/scanner/verify", { code });
    const icon = document.getElementById("scan-status-icon");
    const ttl  = document.getElementById("scan-status-title");
    const info = document.getElementById("scan-guest-info");
    const disp = document.getElementById("scan-code-display");

    if (res.status === "valid") {
      icon.style.borderColor      = "var(--iv-success)";
      icon.style.background       = "rgba(46,204,113,0.15)";
      ttl.style.color             = "var(--iv-success)";
      ttl.textContent             = "Valid Invite ✓";
      const tableLine = res.table_name
      ? `<br><span style="color:var(--iv-gold)">Table: ${esc(res.table_name)}</span>`
      : "";
      info.innerHTML = `
      <b style="color:var(--iv-white)">${esc(res.name)}</b> — ${esc(res.event)}<br>
      ${res.seats} seat(s)
      ${tableLine}
      `;
      disp.textContent            = code;



      // Prepend to recent check-ins list
      const list = document.getElementById("checkin-list");
      if (list) {
        const row = document.createElement("div");
        row.className = "invite-item";
        row.innerHTML = `
  <div class="invite-avatar">${esc(res.name.slice(0,2).toUpperCase())}</div>
  <div>
    <div class="invite-name">${esc(res.name)}</div>
    <div class="invite-phone">${esc(res.event)} · ${res.seats} seat(s)${
      res.table_name ? ` · Table ${esc(res.table_name)}` : ""
    } · <span style="color:var(--iv-success)">Checked in</span></div>
  </div>
  <div style="margin-left:auto;font-size:11px;color:var(--iv-muted)">
    ${new Date().toLocaleTimeString("en-GB",{hour:"2-digit",minute:"2-digit"})}
  </div>`;
        list.prepend(row);
      }
    } else if (res.status === "used") {
      icon.style.borderColor = "var(--iv-warning)";
      icon.style.background  = "rgba(243,156,18,0.15)";
      ttl.style.color        = "var(--iv-warning)";
      ttl.textContent        = "Already Used";
      info.textContent       = res.message || "This invite has already been used.";
      disp.textContent       = code;
    } else {
      icon.style.borderColor = "var(--iv-danger)";
      icon.style.background  = "rgba(231,76,60,0.15)";
      ttl.style.color        = "var(--iv-danger)";
      ttl.textContent        = "Invalid Invite";
      info.textContent       = res.message || "Code not recognised.";
      disp.textContent       = code;
    }

    document.getElementById("manual-code").value = "";
    openModal("modal-scan-confirm");
  } catch (err) {
    showToast("Verification failed: " + err.message, "error");
  }
};

// ──────────────────────────────────────────────────────────────────────
// Socket.io — reload page on server push
// ──────────────────────────────────────────────────────────────────────
document.addEventListener("DOMContentLoaded", () => {
  if (typeof io !== "function") return;
  const socket = io({
  transports: ['polling'] // 🔥 disables websocket completely
});
  // On any data-change event, just reload — Jinja re-renders fresh state
  ["dashboard_update", "events_update", "invites_update", "checkin_update"].forEach(ev => {
    socket.on(ev, () => location.reload());
  });
});

async function purchaseAddon(quantity) {
  const res = await fetch("/billing/buy-invites", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ quantity })
  });

  const data = await res.json();

  if (res.ok) {
    alert(data.message || "Invite add-on purchased successfully.");
    location.reload();
  } else {
    alert(data.error || "Failed to purchase add-on.");
  }
}
let html5QrCode = null;
let scannerRunning = false;

async function startQrScanner() {
  try {
    if (scannerRunning) return;

    if (!window.Html5Qrcode) {
      alert("QR scanner library failed to load.");
      return;
    }

    html5QrCode = new Html5Qrcode("qr-reader");
    const devices = await Html5Qrcode.getCameras();

    if (!devices || devices.length === 0) {
      alert("No camera found on this device.");
      return;
    }

    // Prefer back camera on phones if available
    const preferredCamera =
      devices.find(d =>
        /back|rear|environment/i.test(d.label || "")
      ) || devices[0];

    await html5QrCode.start(
      { deviceId: { exact: preferredCamera.id } },
      {
        fps: 10,
        qrbox: { width: 250, height: 250 }
      },
      async (decodedText) => {
        await verifyScannedCode(decodedText);
      }
    );

    scannerRunning = true;
  } catch (err) {
    console.error(err);
    alert("Camera Started");
  }
}

async function stopQrScanner() {
  try {
    if (html5QrCode && scannerRunning) {
      await html5QrCode.stop();
      await html5QrCode.clear();
      scannerRunning = false;
    }
  } catch (err) {
    console.error(err);
  }
}

async function verifyScannedCode(code) {
  try {
    const res = await fetch("/scanner/verify_code", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ code })
    });

    const data = await res.json();

    if (res.ok) {
      showScanResult("Valid Invite", data.name, data.event, data.code, true);
    } else {
      showScanResult("Scan Failed", data.message || "Invalid code", "", code, false);
    }
  } catch (err) {
    console.error(err);
    showScanResult("Error", "Could not verify code.", "", code, false);
  }
}

function showScanResult(title, guestName, eventName, code, success) {
  const resultBox = document.getElementById("scan-result");
  if (!resultBox) return;

  resultBox.style.display = "block";
  resultBox.innerHTML = `
    <div style="font-weight:600;margin-bottom:6px;">${title}</div>
    <div>${guestName ? "Guest: " + guestName : ""}</div>
    <div>${eventName ? "Event: " + eventName : ""}</div>
    <div style="margin-top:8px;color:var(--iv-muted);font-size:12px;">${code}</div>
  `;

  if (success) {
    resultBox.style.border = "1px solid rgba(46, 204, 113, 0.4)";
  } else {
    resultBox.style.border = "1px solid rgba(231, 76, 60, 0.4)";
  }
}

async function manualVerify() {
  const input = document.getElementById("manual-code");
  const code = (input?.value || "").trim();
  if (!code) return;

  await verifyScannedCode(code);
}
/* ─────────────────────────────────────────────
   user page functions
───────────────────────────────────────────── */
function filterUsers(q) {
  q = q.toLowerCase();
  document.querySelectorAll('#users-table .user-row').forEach(function (row) {
    var match = row.dataset.name.includes(q) ||
                row.dataset.username.includes(q) ||
                row.dataset.email.includes(q);
    row.style.display = match ? '' : 'none';
  });
}

/* ─────────────────────────────────────────────
   Edit User modal
───────────────────────────────────────────── */
function openEditUser(data) {
  var err = document.getElementById('eu-error');
  err.style.display = 'none';
  err.textContent   = '';

  document.getElementById('eu-id').value            = data.id            || '';
  document.getElementById('eu-full-name').value     = data.full_name     || '';
  document.getElementById('eu-username').value      = data.username      || '';
  document.getElementById('eu-email').value         = data.email         || '';
  document.getElementById('eu-phone').value         = data.phone         || '';
  document.getElementById('eu-role').value          = data.role          || 'client';
  document.getElementById('eu-status').value        = data.is_active     ? '1' : '0';
  document.getElementById('eu-password').value      = '';
  document.getElementById('eu-credits-total').value = data.credits_total != null ? data.credits_total : '';
  document.getElementById('eu-credits-used').value  = data.credits_used  != null ? data.credits_used  : '';
  document.getElementById('eu-extra-invites').value = data.extra_invites != null ? data.extra_invites : '';
  document.getElementById('eu-sub-plan').value      = data.plan_id       != null ? data.plan_id       : '';
  document.getElementById('eu-sub-status').value    = data.sub_status    || 'active';

  document.getElementById('eu-save-btn').disabled    = false;
  document.getElementById('eu-save-btn').textContent = 'Save Changes';

  document.getElementById('modal-edit-user').style.display = 'flex';
  document.body.style.overflow = 'hidden';
}

function closeEditUser() {
  document.getElementById('modal-edit-user').style.display = 'none';
  document.body.style.overflow = '';
}

function submitEditUser() {
  var id = document.getElementById('eu-id').value;
  if (!id) return;

  var btn = document.getElementById('eu-save-btn');
  var err = document.getElementById('eu-error');
  err.style.display = 'none';
  btn.disabled      = true;
  btn.textContent   = 'Saving…';

  var payload = {
    full_name:     document.getElementById('eu-full-name').value.trim(),
    username:      document.getElementById('eu-username').value.trim(),
    email:         document.getElementById('eu-email').value.trim(),
    phone:         document.getElementById('eu-phone').value.trim(),
    role:          document.getElementById('eu-role').value,
    is_active:     document.getElementById('eu-status').value === '1',
    password:      document.getElementById('eu-password').value,
    credits_total: document.getElementById('eu-credits-total').value,
    credits_used:  document.getElementById('eu-credits-used').value,
    extra_invites: document.getElementById('eu-extra-invites').value,
    plan_id:       document.getElementById('eu-sub-plan').value,
    sub_status:    document.getElementById('eu-sub-status').value,
  };

  fetch('/api/users/' + id + '/edit', {
    method:  'POST',
    headers: { 'Content-Type': 'application/json' },
    body:    JSON.stringify(payload),
  })
  .then(function (r) { return r.json(); })
  .then(function (d) {
    if (d.ok) {
      closeEditUser();
      location.reload();
    } else {
      err.textContent   = d.error || 'Save failed. Please try again.';
      err.style.display = 'block';
      btn.disabled      = false;
      btn.textContent   = 'Save Changes';
    }
  })
  .catch(function () {
    err.textContent   = 'Network error. Please check your connection.';
    err.style.display = 'block';
    btn.disabled      = false;
    btn.textContent   = 'Save Changes';
  });
}
function openAddCohostForEvent(eventId, eventName) {
  document.getElementById('co-event-id').value       = eventId;
  document.getElementById('co-event-name').textContent = eventName || 'this event';
  document.getElementById('form-add-cohost').action  = '/events/' + eventId + '/cohosts';
  openModal('modal-add-cohost');
}
async function payForInvites(amount) {

    const resp = await fetch('/payments/init', {
        method: 'POST',
        headers: {
            'Content-Type': 'application/json'
        },
        body: JSON.stringify({
            amount: amount,
            title: 'Extra Invite Purchase',
            description: 'Purchase additional invites',
            metadata: {
                type: 'extra_invites'
            }
        })
    });

    const data = await resp.json();

    if (data.ok) {
        window.location.href = data.payment_link;
    } else {
        alert(data.error || 'Payment failed');
    }
}
function openMobileMenu() {
  const menu    = document.getElementById('mobile-menu');
  const overlay = document.getElementById('mobile-overlay');

  menu.classList.remove('closing');
  menu.classList.add('active');
  overlay.classList.add('active');  // CSS transition handles opacity
  document.body.classList.add('menu-open');
}

function closeMobileMenu() {
  const menu    = document.getElementById('mobile-menu');
  const overlay = document.getElementById('mobile-overlay');

  menu.classList.add('closing');
  overlay.style.opacity = '0';

  setTimeout(() => {
    menu.classList.remove('active', 'closing');
    overlay.classList.remove('active');
    overlay.style.opacity = '';
    document.body.classList.remove('menu-open');
  }, 350);
}

let currentInvPage = 1;
const invsPerPage = 10;

function filterInviteRows() {
    const q = (document.getElementById('inv-search').value || '').toLowerCase();
    const evF = (document.getElementById('inv-event-filter').value || '').toLowerCase();
    const tbody = document.getElementById('invites-tbody');
    const rows = Array.from(tbody.querySelectorAll('tr[data-status]'));

    // 1. Filter
    const filtered = rows.filter(row => {
        const name = (row.dataset.name || '').toLowerCase();
        const phone = (row.dataset.phone || '').toLowerCase();
        const eventName = (row.dataset.event || '').toLowerCase();
        const status = row.dataset.status || '';

        const matchTab = _activeTab === 'all' || status === _activeTab;
        const matchQ = !q || name.includes(q) || phone.includes(q);
        const matchEvent = !evF || eventName.includes(evF);
        
        return matchTab && matchQ && matchEvent;
    });

    // 2. Pagination
    const totalPages = Math.ceil(filtered.length / invsPerPage) || 1;
    if (currentInvPage > totalPages) currentInvPage = totalPages;

    const start = (currentInvPage - 1) * invsPerPage;
    const end = start + invsPerPage;
    const paginated = filtered.slice(start, end);

    // 3. Render
    rows.forEach(r => r.style.display = 'none');
    paginated.forEach(r => r.style.display = '');

    // 4. Update UI controls
    document.getElementById('inv-count').textContent = `${filtered.length} filtered`;
    document.getElementById('inv-page-num').textContent = `Page ${currentInvPage} of ${totalPages}`;
    document.getElementById('inv-prev').disabled = currentInvPage === 1;
    document.getElementById('inv-next').disabled = currentInvPage === totalPages;
}

function changeInvPage(step) {
    currentInvPage += step;
    filterInviteRows();
}

// Reset page to 1 when searching
document.getElementById('inv-search').addEventListener('input', () => { currentInvPage = 1; });
document.getElementById('inv-event-filter').addEventListener('change', () => { currentInvPage = 1; });