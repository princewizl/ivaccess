
window.API = {
  // Dashboard
  dashboardSummary:  "/dashboard/summary",
  dashboardActivity: "/dashboard/activity",
  dashboardUpcoming: "/dashboard/upcoming",

  // Users  (admin-only endpoints)
  users:   "/dashboard/users/get",
  addUser: "/dashboard/users/add",          // ← new AJAX endpoint, no page reload

  // Events
  events:      "/events",
  eventDetail: (id) => `/events/${id}`,

  // Invites
  invites:             "/invites",
  inviteSendWhatsApp:  (id) => `/invites/${id}/send-whatsapp`,
  inviteSendQR:        (id) => `/invites/${id}/send-qr`,
  inviteResend:        (id) => `/invites/${id}/resend`,

  // Guests
  guests: "/guests",

  // Reports
  reportsSummary: "/reports/summary",
  reportsEvents:  "/reports/events",

  // Scanner
  scannerRecent:  "/scanner/recent",
  scannerVerify:  "/scanner/verify",
  scannerCheckin: "/scanner/checkin",
};

window.appState = {
  currentFilter: "all",
  scanTarget:    null,
  socketsReady:  false,
};
