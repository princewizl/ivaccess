window.viewInviteCode = function (code, name, event, seats) {
  appState.scanTarget = { code, name, event, seats };
  document.getElementById("scan-guest-info").innerHTML = `<b style="color:var(--iv-white)">${escapeHtml(name)}</b> — ${escapeHtml(event)}<br>${seats} seat${seats > 1 ? "s" : ""} allocated`;
  document.getElementById("scan-code-display").textContent = code;
  document.getElementById("modal-scan-confirm").style.display = "flex";
};

window.simulateScan = async function () {
  try {
    const data = await apiGet(API.invites + "?status=accepted");
    const invites = data.items || data;
    if (!invites.length) {
      showToast("No accepted invites to scan");
      return;
    }

    const inv = invites[Math.floor(Math.random() * invites.length)];
    viewInviteCode(inv.code, inv.name, inv.event, inv.seats);
  } catch (err) {
    console.error(err);
    showToast("Unable to load scan candidates.");
  }
};

window.manualVerify = async function () {
  const code = document.getElementById("manual-code").value.trim();
  if (!code) return;

  try {
    const res = await apiSend(API.scannerVerify, { code });
    if (res.status === "invalid") {
      showToast("Invalid or unrecognized invite code.");
    } else if (res.status === "used") {
      showToast("This invite has already been used.");
    } else {
      viewInviteCode(res.code, res.name, res.event, res.seats);
    }
  } catch (err) {
    console.error(err);
    showToast("Verification failed.");
  }

  document.getElementById("manual-code").value = "";
};

window.loadRecentCheckins = async function () {
  try {
    const data = await apiGet(API.scannerRecent);
    const items = data.items || data;
    const cl = document.getElementById("checkin-list");
    if (!cl) return;

    if (!items.length) {
      cl.innerHTML = `<div style="color:var(--iv-muted);font-size:12px;">No recent check-ins.</div>`;
      return;
    }

    cl.innerHTML = items.map(item => `
      <div class="invite-item">
        <div class="invite-avatar">${getInitials(item.name)}</div>
        <div>
          <div class="invite-name">${escapeHtml(item.name)}</div>
          <div class="invite-phone">${escapeHtml(item.event)} · ${item.seats ?? 1} seat(s) · <span style="color:var(--iv-success)">Checked in</span></div>
        </div>
        <div style="margin-left:auto;font-size:11px;color:var(--iv-muted)">${escapeHtml(item.time || "")}</div>
      </div>
    `).join("");
  } catch (err) {
    console.error(err);
    showToast("Unable to load recent check-ins.");
  }
};

window.confirmCheckin = async function () {
  if (!appState.scanTarget) return;

  try {
    await apiSend(API.scannerCheckin, { code: appState.scanTarget.code });
    closeModal("modal-scan-confirm");
    showToast("Guest checked in successfully!");
    await loadRecentCheckins();
    await loadInvites(appState.currentFilter);
    await loadDashboard();
  } catch (err) {
    console.error(err);
    showToast("Check-in failed.");
  }
};