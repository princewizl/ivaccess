window.renderDashboardSummary = function (summary) {
  document.getElementById("total-events").textContent = summary.total_events ?? 0;
  document.getElementById("invites-sent").textContent = summary.invites_sent ?? 0;
  document.getElementById("accepted-count").textContent = summary.accepted ?? 0;
  document.getElementById("checkedin-count").textContent = summary.checked_in ?? 0;

  document.getElementById("total-events-sub").textContent = summary.total_events_text || "Active";
  document.getElementById("accepted-rate").textContent = summary.acceptance_rate_text || "0% rate";

  document.getElementById("sidebar-events-count").textContent = summary.total_events ?? 0;
  document.getElementById("sidebar-invites-count").textContent = summary.pending_invites ?? 0;
};

window.renderRecentActivity = function (items) {
  const wrap = document.getElementById("recent-activity");
  if (!wrap) return;

  if (!items || !items.length) {
    wrap.innerHTML = `<div style="color:var(--iv-muted);font-size:12px;">No activity yet.</div>`;
    return;
  }

  wrap.innerHTML = items.map(item => `
    <div style="display:flex;align-items:center;gap:10px;font-size:12px;">
      <div class="dot ${item.dot_class || ''}" style="${item.dot_style || ''}"></div>
      <div style="flex:1;">
        <b style="color:var(--iv-white)">${escapeHtml(item.name || "")}</b>
        ${escapeHtml(item.message || "")}
      </div>
      <div style="color:var(--iv-muted)">${escapeHtml(item.time || "")}</div>
    </div>
  `).join("");
};

window.renderUpcomingEvents = function (items) {
  const wrap = document.getElementById("upcoming-events");
  if (!wrap) return;

  if (!items || !items.length) {
    wrap.innerHTML = `<div style="color:var(--iv-muted);font-size:12px;">No upcoming events.</div>`;
    return;
  }

  wrap.innerHTML = items.map(ev => `
    <div style="display:flex;align-items:center;gap:8px;">
      <div style="width:3px;height:32px;background:${ev.bar_color || 'var(--iv-gold)'};border-radius:2px;"></div>
      <div>
        <div style="color:var(--iv-white);font-weight:500">${escapeHtml(ev.name)}</div>
        <div style="color:var(--iv-muted)">${escapeHtml(ev.subtitle || "")}</div>
      </div>
      <div style="margin-left:auto"><span class="pill ${ev.pill_class || 'pill-sent'}">${escapeHtml(ev.status || "")}</span></div>
    </div>
  `).join("");
};

window.renderInviteBreakdown = function (summary) {
  const total = Math.max(summary.total_invites || 0, 1);
  const acceptedPct = Math.round(((summary.accepted || 0) / total) * 100);
  const pendingPct = Math.round(((summary.pending || 0) / total) * 100);
  const declinedPct = Math.round(((summary.declined || 0) / total) * 100);
  const confirmedPct = Math.round(((summary.confirmed || 0) / total) * 100);

  document.getElementById("accepted-bar").style.width = acceptedPct + "%";
  document.getElementById("pending-bar").style.width = pendingPct + "%";
  document.getElementById("declined-bar").style.width = declinedPct + "%";
  document.getElementById("confirmed-bar").style.width = confirmedPct + "%";

  document.getElementById("accepted-bar-count").textContent = summary.accepted ?? 0;
  document.getElementById("pending-bar-count").textContent = summary.pending ?? 0;
  document.getElementById("declined-bar-count").textContent = summary.declined ?? 0;
  document.getElementById("confirmed-bar-count").textContent = summary.confirmed ?? 0;
};

window.loadDashboard = async function () {
  try {
    const [summary, activity, upcoming] = await Promise.all([
      apiGet(API.dashboardSummary),
      apiGet(API.dashboardActivity),
      apiGet(API.dashboardUpcoming)
    ]);

    renderDashboardSummary(summary);
    renderInviteBreakdown(summary);
    renderRecentActivity(activity.items || activity);
    renderUpcomingEvents(upcoming.items || upcoming);
  } catch (err) {
    console.error(err);
    showToast("Unable to load dashboard data.");
  }
};

window.renderEvents = function (events) {
  const grid = document.getElementById("events-grid");
  if (!grid) return;

  if (!events || !events.length) {
    grid.innerHTML = `<div class="card">No events found.</div>`;
    return;
  }

  grid.innerHTML = events.map(ev => {
    const pct = ev.invited ? Math.round((ev.accepted / ev.invited) * 100) : 0;
    return `<div class="event-card" onclick="showEventDetail(${ev.id})">
      <div class="event-title">${escapeHtml(ev.name)}</div>
      <div class="event-date">📅 ${escapeHtml(ev.date || "")} · ${escapeHtml(ev.time || "")} &nbsp; 📍 ${escapeHtml(ev.venue || "")}</div>
      <div class="progress-bar" style="margin-bottom:8px"><div class="progress-fill" style="width:${pct}%"></div></div>
      <div class="event-meta">
        <div class="event-meta-item">Capacity: <span>${ev.capacity ?? 0}</span></div>
        <div class="event-meta-item">Invited: <span>${ev.invited ?? 0}</span></div>
        <div class="event-meta-item">Accepted: <span>${ev.accepted ?? 0}</span></div>
        <div class="event-meta-item">Confirmed: <span>${ev.confirmed ?? 0}</span></div>
      </div>
      <div style="margin-top:12px;display:flex;gap:6px;">
        <button class="btn btn-outline btn-sm" onclick="event.stopPropagation();openAddGuestForEvent(${ev.id})">+ Invite Guest</button>
        <button class="btn btn-ghost btn-sm" onclick="event.stopPropagation();showEventDetail(${ev.id})">View Details →</button>
      </div>
    </div>`;
  }).join("");
};

window.loadEvents = async function () {
  try {
    const data = await apiGet(API.events);
    const events = data.items || data;
    renderEvents(events);
  } catch (err) {
    console.error(err);
    showToast("Unable to load events.");
  }
};

window.createEvent = async function () {
  const payload = {
    name: document.getElementById("ev-name").value.trim(),
    date: document.getElementById("ev-date").value,
    time: document.getElementById("ev-time").value,
    venue: document.getElementById("ev-venue").value.trim(),
    capacity: parseInt(document.getElementById("ev-cap").value || "0", 10),
    seats: parseInt(document.getElementById("ev-seats").value || "1", 10),
    description: document.getElementById("ev-desc").value.trim(),
    enable_rsvp: document.getElementById("ev-enable-rsvp").checked,
    enable_qr: document.getElementById("ev-enable-qr").checked,
    enable_wishes: document.getElementById("ev-enable-wishes").checked,
    enable_gallery: document.getElementById("ev-enable-gallery").checked,
  };

  if (!payload.name || !payload.date || !payload.venue) {
    showToast("Please fill in all required fields.");
    return;
  }

  try {
    const res = await apiSend(API.eventsCreate, payload); // e.g. POST /events/create
    showToast(`Event created successfully. Web link ready!`);

    // Reset form
    ["ev-name","ev-date","ev-time","ev-venue","ev-cap","ev-seats","ev-desc"].forEach(id => {
      const el = document.getElementById(id);
      if (el) el.value = "";
    });
    document.querySelectorAll('#modal-create-event input[type="checkbox"]').forEach(cb => cb.checked = false);
    document.getElementById("ev-enable-rsvp").checked = true;
    document.getElementById("ev-enable-qr").checked = true;

    closeModal("modal-create-event");
    await loadEvents();
    await loadDashboard();
  } catch (err) {
    console.error(err);
    showToast("Failed to create event: " + (err.message || "server error"));
  }
};


window.showEventDetail = async function (id) {
  try {
    const ev = await apiGet(API.eventDetail(id));
    document.getElementById("detail-title").textContent = ev.name;

    const pct = ev.invited ? Math.round((ev.accepted / ev.invited) * 100) : 0;
    document.getElementById("detail-body").innerHTML = `
      <div style="display:grid;grid-template-columns:1fr 1fr;gap:8px;margin-bottom:1rem">
        <div class="stat-card"><div class="stat-label">Date</div><div style="font-size:14px;font-weight:500;color:var(--iv-white)">${escapeHtml(ev.date || "")}</div></div>
        <div class="stat-card"><div class="stat-label">Venue</div><div style="font-size:13px;font-weight:500;color:var(--iv-white)">${escapeHtml(ev.venue || "")}</div></div>
        <div class="stat-card"><div class="stat-label">Capacity</div><div class="stat-value">${ev.capacity ?? 0}</div></div>
        <div class="stat-card"><div class="stat-label">Max Seats/Invite</div><div class="stat-value">${ev.invites ?? 0}</div></div>
      </div>
      <div class="card" style="margin-bottom:1rem">
        <div style="display:flex;justify-content:space-between;margin-bottom:8px">
          <span style="font-size:12px;color:var(--iv-muted)">Acceptance rate</span>
          <span style="font-size:12px;color:var(--iv-gold)">${pct}%</span>
        </div>
        <div class="progress-bar"><div class="progress-fill" style="width:${pct}%"></div></div>
        <div style="display:flex;justify-content:space-between;margin-top:12px;font-size:12px">
          <span>Invited: <b style="color:var(--iv-white)">${ev.invited ?? 0}</b></span>
          <span>Accepted: <b style="color:var(--iv-success)">${ev.accepted ?? 0}</b></span>
          <span>Confirmed: <b style="color:var(--iv-gold)">${ev.confirmed ?? 0}</b></span>
        </div>
      </div>
      <div style="display:flex;gap:8px">
        <button class="btn btn-gold" style="flex:1" onclick="openAddGuestForEvent(${ev.id});closeModal('modal-event-detail')">+ Invite Guest</button>
        <button class="btn btn-outline" onclick="closeModal('modal-event-detail')">Close</button>
      </div>`;
    document.getElementById("modal-event-detail").style.display = "flex";
  } catch (err) {
    console.error(err);
    showToast("Unable to load event details.");
  }
};

window.loadReports = async function () {
  try {
    const [summary, events] = await Promise.all([
      apiGet(API.reportsSummary),
      apiGet(API.reportsEvents)
    ]);

    document.getElementById("report-total-guests").textContent = summary.total_guests ?? 0;
    document.getElementById("report-acceptance-rate").textContent = (summary.acceptance_rate ?? 0) + "%";
    document.getElementById("report-checkin-rate").textContent = (summary.checkin_rate ?? 0) + "%";
    document.getElementById("report-avg-seats").textContent = summary.avg_seats ?? 0;

    const tbody = document.getElementById("reports-tbody");
    tbody.innerHTML = (events.items || events).map(ev => `
      <tr>
        <td>${escapeHtml(ev.name)}</td>
        <td>${ev.invited ?? 0}</td>
        <td>${ev.accepted ?? 0}</td>
        <td>${ev.declined ?? 0}</td>
        <td>${ev.checked_in ?? 0}</td>
        <td><span class="pill ${ev.rate_class || 'pill-accepted'}">${escapeHtml(ev.rate || "0%")}</span></td>
      </tr>
    `).join("");
  } catch (err) {
    console.error(err);
    showToast("Unable to load reports.");
  }
};

async function loadGuests() {
  try {
    const res = await fetch("events/guests/get");
    const data = await res.json();

    const tbody = document.getElementById("guests-tbody");
    tbody.innerHTML = "";

    if (!data.guests || !data.guests.length) {
      tbody.innerHTML = `
        <tr><td colspan="6" style="text-align:center;color:var(--iv-muted);padding:1rem;">
          No guests yet.
        </td></tr>`;
      return;
    }

    data.guests.forEach(g => {
      const tr = document.createElement("tr");
      tr.innerHTML = `
        <td>${g.name}</td>
        <td>${g.phone}</td>
        <td>${g.event}</td>
        <td>${g.seats}</td>
        <td><span class="pill pill-${g.status.toLowerCase()}">${g.status}</span></td>
        <td style="display:flex;gap:6px;">
          <button class="btn btn-wa btn-sm" title="Resend WhatsApp Invite"
                  onclick="resendInvite(${g.id}, '${g.phone}')">
            <i class="fa-solid fa-paper-plane"></i> Invite
          </button>
          <button class="btn btn-outline btn-sm" title="View Guest Details"
                  onclick="openGuestDetail(${g.id})">
            View
          </button>
        </td>
      `;
      tbody.appendChild(tr);
    });
  } catch (err) {
    console.error("Failed to load guests:", err);
    showToast("Error fetching guest list.");
  }
}
async function resendInvite(guestId, phone) {
  try {
    const res = await fetch(`/invite/resend/${guestId}`, {
      method: "POST"
    });
    const data = await res.json();
    showToast(data.message || `Invite resent to ${phone}`);
  } catch (err) {
    console.error(err);
    showToast("Failed to resend WhatsApp invite.");
  }
}

async function openGuestDetail(guestId) {
  try {
    const res = await fetch(`/invite/detail/${guestId}`);
    const data = await res.json();

    const detail = document.getElementById("guest-detail-body");
    detail.innerHTML = `
      <div><b>Name:</b> ${data.name}</div>
      <div><b>Phone:</b> ${data.phone}</div>
      <div><b>Event:</b> ${data.event}</div>
      <div><b>Status:</b> 
        <span class="pill pill-${data.status.toLowerCase()}">${data.status}</span>
      </div>
      <div><b>Seats:</b> ${data.seats}</div>
      <div><b>Invite Code:</b> ${data.code || "—"}</div>
      <div><b>Date Added:</b> ${data.created_at}</div>
    `;
    openModal("modal-guest-detail");
  } catch (err) {
    console.error(err);
    showToast("Unable to load guest details.");
  }
}
