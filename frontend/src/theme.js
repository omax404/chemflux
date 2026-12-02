/** Light or dark for the whole app. The structure editor stays on white. */
export function initTheme() {
  const button = document.getElementById("btn-theme");
  const apply = (theme) => {
    document.documentElement.dataset.theme = theme;
    button.textContent = theme === "dark" ? "Thème clair" : "Thème sombre";
    try { localStorage.setItem("chemflux-theme", theme); } catch { /* storage unavailable */ }
  };
  let saved = null;
  try { saved = localStorage.getItem("chemflux-theme"); } catch { /* storage unavailable */ }
  apply(new URLSearchParams(location.hash.slice(1)).get("theme") || saved || "light");
  button.addEventListener("click", () => apply(document.documentElement.dataset.theme === "dark" ? "light" : "dark"));
}
