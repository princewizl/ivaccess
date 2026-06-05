window.openCreateEvent = function () {
  const modal = document.getElementById("modal-create-event");
  if (modal) modal.style.display = "flex";
};

window.openAddUser = function () {
  const modal = document.getElementById("modal-add-user");
  if (modal) modal.style.display = "flex";
};

window.openAddGuest = async function () {
  await populateEventSelect();
  const modal = document.getElementById("modal-add-guest");
  if (modal) modal.style.display = "flex";
};

window.openAddGuestForEvent = async function (id) {
  await populateEventSelect(id);
  const modal = document.getElementById("modal-add-guest");
  if (modal) modal.style.display = "flex";
};