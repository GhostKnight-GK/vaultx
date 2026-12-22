// Shared behaviour: menus, password visibility, the landing-page preview.
document.querySelectorAll("[data-toggle]").forEach((button) => {
  const panel = document.getElementById(button.dataset.toggle);
  const set = (open) => {
    panel.classList.toggle("open", open);
    button.setAttribute("aria-expanded", String(open));
  };
  button.addEventListener("click", () => set(!panel.classList.contains("open")));
  document.addEventListener("keydown", (event) => {
    if (event.key === "Escape" && panel.classList.contains("open")) { set(false); button.focus(); }
  });
  document.addEventListener("click", (event) => {
    if (!button.contains(event.target) && (!panel.contains(event.target) || event.target.closest("a"))) set(false);
  });
});

document.querySelectorAll("[data-reveal]").forEach((button) => {
  button.addEventListener("click", () => {
    const input = document.getElementById(button.dataset.reveal);
    const show = input.type === "password";
    input.type = show ? "text" : "password";
    button.textContent = show ? "Hide" : "Show";
    button.setAttribute("aria-pressed", String(show));
  });
});

const viewToggle = document.getElementById("view-toggle");
viewToggle?.addEventListener("click", () => {
  const original = viewToggle.getAttribute("aria-pressed") !== "true";
  viewToggle.setAttribute("aria-pressed", String(original));
  viewToggle.textContent = original ? "Show what is stored" : "Show what the recipient sees";
  document.querySelector('[data-view="original"]').hidden = !original;
  document.querySelector('[data-view="stored"]').hidden = original;
  document.getElementById("view-caption").textContent = original
    ? "Illustration: what the recipient gets back."
    : "Illustration: all the server ever holds.";
});
