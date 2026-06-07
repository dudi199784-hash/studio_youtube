(function () {
  const STORAGE_KEY = "partner_lang";
  const DEFAULT_LANG = window.PARTNER_DEFAULT_LANG || "ko-mixed";

  let packs = null;
  let currentLang = localStorage.getItem(STORAGE_KEY) || DEFAULT_LANG;

  async function loadPacks() {
    if (packs) return packs;
    const res = await fetch("/partner/api/locales");
    packs = await res.json();
    return packs;
  }

  function t(lang, key) {
    const pack = packs && packs[lang];
    if (!pack || !pack.ui) return null;
    return pack.ui[key] || null;
  }

  function applyUi(lang) {
    if (!packs || !packs[lang]) return;
    currentLang = lang;
    localStorage.setItem(STORAGE_KEY, lang);

    const brandTitle = document.querySelector(".topbar__title");
    if (brandTitle) {
      const ytTitle =
        (window.PARTNER_YT_MODE && (packs[lang].app_title || packs[lang].title)) ||
        (window.PARTNER_APP_TITLE && window.PARTNER_YT_MODE ? window.PARTNER_APP_TITLE : null) ||
        t(lang, "app_title");
      if (ytTitle) brandTitle.textContent = ytTitle;
    }

    const mappings = [
      [".topbar__subtitle", "mission_control"],
      ["#demo-btn", "demo"],
      ["#sidebar-toggle", "panel"],
      [".cost-pill__label", "run_cost"],
      ["#bottom-collapse", "logs_toggle"],
    ];
    mappings.forEach(([sel, key]) => {
      const el = document.querySelector(sel);
      const text = t(lang, key);
      if (el && text) el.textContent = text;
    });

    const sidebarKeys = ["pipeline", "agent_activity", "active_runs", "run_history"];
    document.querySelectorAll(".sidebar__section .sidebar__heading").forEach((el, idx) => {
      const text = t(lang, sidebarKeys[idx]);
      if (!text) return;
      const btn = el.querySelector("button");
      el.textContent = text + " ";
      if (btn) el.appendChild(btn);
    });

    const bottomHeaders = document.querySelectorAll(".bottom-panel__header > span:first-child");
    if (bottomHeaders[0] && t(lang, "agent_comms")) bottomHeaders[0].textContent = t(lang, "agent_comms");
    if (bottomHeaders[1] && t(lang, "event_log")) bottomHeaders[1].textContent = t(lang, "event_log");

    const teamBtn = document.querySelector("#team-filter-btn");
    if (teamBtn && t(lang, "teams_btn")) {
      const badge = document.querySelector("#team-filter-badge");
      teamBtn.textContent = t(lang, "teams_btn") + " ";
      if (badge) teamBtn.appendChild(badge);
    }

    document.querySelectorAll("#comms-search, #events-search").forEach((el) => {
      const text = t(lang, "search");
      if (text) el.placeholder = text;
    });

    document.querySelectorAll('select.log-filter__team option[value=""]').forEach((el) => {
      const text = t(lang, "all_teams");
      if (text) el.textContent = text;
    });

    document.title = packs[lang].title || document.title;

    if (window.PARTNER_YT_MODE && typeof window.partnerApplyYtUi === "function") {
      window.partnerApplyYtUi(lang, packs[lang]);
    }
  }

  function injectLangSwitcher() {
    if (document.getElementById("partner-lang-select")) return;
    const controls = document.querySelector(".topbar__controls");
    if (!controls) return;

    const wrap = document.createElement("div");
    wrap.id = "partner-lang-wrap";

    const label = document.createElement("span");
    label.className = "partner-lang-label";
    label.textContent = "LANG";

    const select = document.createElement("select");
    select.id = "partner-lang-select";
    select.className = "btn btn--ghost speed-select";
    select.title = "Language / 언어";

    Object.entries(packs || {}).forEach(([code, pack]) => {
      const opt = document.createElement("option");
      opt.value = code;
      opt.textContent = pack.label;
      if (code === currentLang) opt.selected = true;
      select.appendChild(opt);
    });

    select.addEventListener("change", () => {
      const lang = select.value;
      localStorage.setItem(STORAGE_KEY, lang);
      document.cookie = `partner_lang=${lang}; path=/; max-age=31536000`;
      window.location.href = `/?lang=${lang}`;
    });

    wrap.appendChild(label);
    wrap.appendChild(select);

    const divider = document.createElement("span");
    divider.className = "topbar__divider";

    const themeToggle = document.getElementById("theme-toggle");
    if (themeToggle) {
      controls.insertBefore(divider, themeToggle);
      controls.insertBefore(wrap, divider);
    } else {
      controls.appendChild(wrap);
    }
  }

  async function boot() {
    await loadPacks();
    if (!packs[currentLang]) currentLang = DEFAULT_LANG;
    injectLangSwitcher();
    applyUi(currentLang);
  }

  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", boot);
  } else {
    boot();
  }
})();
