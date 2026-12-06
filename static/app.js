// UI helpers for HostelCare
document.addEventListener("DOMContentLoaded", () => {
  // Today's date in the top bar
  const today = document.getElementById("today");
  if (today) today.textContent = new Date().toLocaleDateString(undefined,
    { weekday: "long", day: "numeric", month: "long", year: "numeric" });

  // Dark / light theme toggle (remembered in the browser)
  const themeBtn = document.getElementById("themeBtn");
  if (themeBtn) themeBtn.addEventListener("click", () => {
    const root = document.documentElement;
    const next = root.getAttribute("data-theme") === "dark" ? "light" : "dark";
    root.setAttribute("data-theme", next);
    try { localStorage.setItem("theme", next); } catch (e) {}
  });

  // Mobile sidebar: open with menu button, close when tapping the page
  const sidebar = document.getElementById("sidebar");
  const menuBtn = document.getElementById("menuBtn");
  if (menuBtn && sidebar) {
    menuBtn.addEventListener("click", e => { e.stopPropagation(); sidebar.classList.toggle("open"); });
    document.querySelector(".content").addEventListener("click", () => sidebar.classList.remove("open"));
  }

  // Show "which common area" field only when location = common
  const loc = document.getElementById("location");
  const area = document.getElementById("common-area");
  if (loc && area) {
    const sync = () => area.classList.toggle("hidden", loc.value !== "common");
    loc.addEventListener("change", sync);
    sync();
  }

  // Image preview before upload
  const img = document.getElementById("imgInput");
  const prev = document.getElementById("preview");
  if (img && prev) {
    img.addEventListener("change", () => {
      const f = img.files[0];
      if (!f) return prev.classList.add("hidden");
      prev.src = URL.createObjectURL(f);
      prev.classList.remove("hidden");
    });
  }

  // Auto-hide flash messages after 5 s
  setTimeout(() => document.querySelectorAll(".alert").forEach(a => {
    a.style.transition = "opacity .4s"; a.style.opacity = 0;
    setTimeout(() => a.remove(), 400);
  }), 5000);

  // Stop row-click navigation when a link/button inside the row is clicked
  document.querySelectorAll(".table a, .table button").forEach(el =>
    el.addEventListener("click", e => e.stopPropagation()));
});
