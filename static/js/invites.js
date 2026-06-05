window.renderInvites = function (invites) {
  const tbody = document.getElementById("invites-tbody");
  if (!tbody) return;

  const filtered = appState.currentFilter === "all"
    ? invites
    : invites.filter(i => i.status === appState.currentFilter);

  if (!filtered.length) {
    tbody.innerHTML = `<tr><td colspan="6" style="color:var(--iv-muted);padding:18px 12px;">No invites found.</td></tr>`;
    return;
  }

  const statusMap = {
    pending: "pill-pending",
    sent: "pill-sent",
    accepted: "pill-accepted",
    declined: "pill-declined",
    confirmed: "pill-confirmed"
  };

  tbody.innerHTML = filtered.map(inv => `
    <tr>
      <td>
        <div style="display:flex;align-items:center;gap:8px;">
          <div class="invite-avatar" style="width:30px;height:30px;font-size:11px">${getInitials(inv.name)}</div>
          ${escapeHtml(inv.name)}
        </div>
      </td>
      <td style="color:var(--iv-muted)">${escapeHtml(inv.event || "")}</td>
      <td>${inv.seats ?? 1}</td>
      <td style="font-size:12px;color:var(--iv-muted)">${escapeHtml(inv.phone || "")}</td>
      <td><span class="pill ${statusMap[inv.status] || "pill-pending"}">${escapeHtml(inv.status || "")}</span></td>
      <td>
        <div style="display:flex;gap:4px;flex-wrap:wrap">
          ${inv.status === "pending" ? `<button class="btn btn-wa btn-sm" onclick="sendWhatsApp(${inv.id})">Send</button>` : ""}
          ${inv.status === "accepted" ? `<button class="btn btn-gold btn-sm" onclick="sendQR(${inv.id})">Send QR</button>` : ""}
          ${inv.status === "confirmed" ? `<button class="btn btn-success btn-sm" style="font-size:11px;padding:4px 8px">✓ Done</button>` : ""}
          ${inv.status === "declined" ? `<button class="btn btn-outline btn-sm" onclick="resendInvite(${inv.id})">Resend</button>` : ""}
          <button class="btn btn-ghost btn-sm" onclick="viewInviteCode('${escapeHtml(inv.code)}','${escapeHtml(inv.name)}','${escapeHtml(inv.event || "")}',${inv.seats ?? 1})">QR</button>
        </div>
      </td>
    </tr>
  `).join("");
};

window.filterInvites = async function (filter, el) {
  appState.currentFilter = filter;
  document.querySelectorAll(".tab").forEach(t => t.classList.remove("active"));
  if (el) el.classList.add("active");
  await loadInvites(filter);
};

window.populateEventSelect = async function (selectedId) {
  const sel = document.getElementById("g-event");
  if (!sel) return;

  const data = await apiGet(API.events);
  const events = data.items || data;

  sel.innerHTML = '<option value="">-- Select Event --</option>' + events.map(e =>
    `<option value="${e.id}" ${Number(e.id) === Number(selectedId) ? "selected" : ""}>${escapeHtml(e.name)}</option>`
  ).join("");
};

window.loadInvites = async function (filter = "all") {
  try {
    const data = await apiGet(API.invites + `?status=${encodeURIComponent(filter)}`);
    const invites = data.items || data;
    renderInvites(invites);

    const summary = data.summary || {};
    if (summary.total_invites !== undefined) {
      document.getElementById("sidebar-invites-count").textContent = summary.pending ?? 0;
      document.getElementById("invites-sent").textContent = summary.sent ?? 0;
    }
  } catch (err) {
    console.error(err);
    showToast("Unable to load invites.");
  }
};

window.sendInvite = async function () {
  const name = document.getElementById("g-name").value.trim();
  const phone = document.getElementById("g-phone").value.trim();
  const evId = parseInt(document.getElementById("g-event").value || "0", 10);
  const seats = parseInt(document.getElementById("g-seats").value || "1", 10);

  if (!name || !phone || !evId) {
    showToast("Please fill in all fields.");
    return;
  }

  try {
    await apiSend(API.invites_create, {
      name,
      phone,
      event_id: evId,
      seats
    });

    closeModal("modal-add-guest");
    ["g-name", "g-phone", "g-seats"].forEach(id => {
      const el = document.getElementById(id);
      if (el) el.value = "";
    });

    showToast("WhatsApp invite sent to " + name);
    await loadInvites(appState.currentFilter);
    await loadDashboard();
    await loadGuests();
  } catch (err) {
    console.error(err);
    showToast("Failed to send invite.");
  }
};

window.sendWhatsApp = async function (id) {
  try {
    await apiSend(API.inviteSendWhatsApp(id));
    showToast("WhatsApp acceptance request sent.");
    await loadInvites(appState.currentFilter);
    await loadDashboard();
  } catch (err) {
    console.error(err);
    showToast("Failed to send WhatsApp message.");
  }
};

window.sendQR = async function (id) {
  try {
    await apiSend(API.inviteSendQR(id));
    showToast("QR invite sent.");
    await loadInvites(appState.currentFilter);
  } catch (err) {
    console.error(err);
    showToast("Failed to send QR invite.");
  }
};

window.resendInvite = async function (id) {
  try {
    await apiSend(API.inviteResend(id));
    showToast("Invite resent.");
    await loadInvites(appState.currentFilter);
  } catch (err) {
    console.error(err);
    showToast("Failed to resend invite.");
  }
};

window.loadGuests = async function () {
  try {
    const data = await apiGet(API.guests);
    const guests = data.items || data;
    const tbody = document.getElementById("guests-tbody");
    if (!tbody) return;

    tbody.innerHTML = guests.map(g => `
      <tr>
        <td>${escapeHtml(g.name)}</td>
        <td>${escapeHtml(g.phone || "")}</td>
        <td>${g.events ?? 0}</td>
        <td><span class="pill ${g.pill_class || "pill-pending"}">${escapeHtml(g.invite_status || "")}</span></td>
        <td style="color:var(--iv-muted)">${escapeHtml(g.last_active || "")}</td>
      </tr>
    `).join("");
  } catch (err) {
    console.error(err);
    showToast("Unable to load guests.");
  }
};