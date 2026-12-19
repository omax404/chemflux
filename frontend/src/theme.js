/** Light or dark for the whole app. */
import { t } from "./i18n.js";

export function initTheme() {
  const button = document.getElementById("btn-theme");
  const syncLabel = () => {
    const isDark = document.documentElement.dataset.theme === "dark";
    button.textContent = isDark ? t("theme-light") : t("theme-dark");
  };
  const apply = (theme) => {
    document.documentElement.dataset.theme = theme;
    syncLabel();
    try { localStorage.setItem("chemflux-theme", theme); } catch { /* storage unavailable */ }
  };
  let saved = null;
  try { saved = localStorage.getItem("chemflux-theme"); } catch { /* storage unavailable */ }
  apply(new URLSearchParams(location.hash.slice(1)).get("theme") || saved || "light");
  button.addEventListener("click", () => apply(document.documentElement.dataset.theme === "dark" ? "light" : "dark"));
  window.addEventListener("chemflux-lang-change", syncLabel);
}
