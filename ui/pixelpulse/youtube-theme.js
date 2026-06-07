(function () {
  if (!window.PARTNER_YT_MODE) return;

  const SETTINGS_KEY = "pixelpulse-settings";
  const YT_SETTINGS_FLAG = "partner-yt-visual-v1";

  function applyCanvasSettings() {
    if (localStorage.getItem(YT_SETTINGS_FLAG)) return;
    try {
      const raw = localStorage.getItem(SETTINGS_KEY);
      const cur = raw ? JSON.parse(raw) : {};
      const next = {
        ...cur,
        fontScale: 1.5,
        roomSizing: "adaptive",
        showConnectors: true,
        zoomLevel: Math.max(cur.zoomLevel || 0, 1.15),
        theme: cur.theme || "dark",
      };
      localStorage.setItem(SETTINGS_KEY, JSON.stringify(next));
      localStorage.setItem(YT_SETTINGS_FLAG, "1");
    } catch (_) {
      /* ignore */
    }
  }

  applyCanvasSettings();
  document.documentElement.classList.add("partner-yt-root");
  if (document.body) {
    document.body.classList.add("partner-yt-mode");
  } else {
    document.addEventListener("DOMContentLoaded", () => {
      document.body.classList.add("partner-yt-mode");
    });
  }

  function applyBrandTitle() {
    const title = window.PARTNER_APP_TITLE;
    if (!title) return;
    const el = document.querySelector(".topbar__title");
    if (el && el.textContent !== title) el.textContent = title;
    document.title = title;
  }

  applyBrandTitle();
  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", applyBrandTitle);
  }
  setInterval(applyBrandTitle, 1500);

  let appConfig = null;
  let activeTeam = null;
  let agentStates = {};

  function displayName(agentId, config) {
    const names = (config && config.agent_display_names) || {};
    return names[agentId] || agentId.replace(/_/g, " ").replace(/\b\w/g, (c) => c.toUpperCase());
  }

  function buildOrgMap(config) {
    if (document.getElementById("partner-yt-orgmap")) return;
    const canvasWrap = document.querySelector(".canvas-wrap");
    if (!canvasWrap || !config || !config.teams) return;

    const pipeline = config.pipeline_stages || Object.keys(config.teams);
    const map = document.createElement("div");
    map.id = "partner-yt-orgmap";
    map.setAttribute("aria-label", "YouTube org pipeline");

    pipeline.forEach((teamId) => {
      const team = config.teams[teamId];
      if (!team) return;

      const lane = document.createElement("div");
      lane.className = "yt-org-lane";
      lane.dataset.team = teamId;
      lane.style.setProperty("--lane-color", team.color || "#888");

      const phase = document.createElement("div");
      phase.className = "yt-org-phase";
      phase.textContent = team.phase || teamId;

      const title = document.createElement("div");
      title.className = "yt-org-team";
      title.textContent = team.label || teamId;

      const agentsEl = document.createElement("div");
      agentsEl.className = "yt-org-agents";

      (team.agents || []).forEach((agentId) => {
        const row = document.createElement("div");
        row.className = "yt-org-agent";
        row.dataset.agent = agentId;

        const dot = document.createElement("span");
        dot.className = "yt-org-agent__dot";

        const textWrap = document.createElement("div");
        const nameEl = document.createElement("div");
        nameEl.textContent = displayName(agentId, config);
        textWrap.appendChild(nameEl);

        const role = (config.agent_roles && config.agent_roles[agentId]) || "";
        if (role) {
          const roleEl = document.createElement("span");
          roleEl.className = "yt-org-agent__role";
          roleEl.textContent = role.length > 42 ? role.slice(0, 42) + "…" : role;
          textWrap.appendChild(roleEl);
        }

        row.appendChild(dot);
        row.appendChild(textWrap);
        agentsEl.appendChild(row);
      });

      lane.appendChild(phase);
      lane.appendChild(title);
      lane.appendChild(agentsEl);
      map.appendChild(lane);
    });

    canvasWrap.insertBefore(map, canvasWrap.firstChild);
    repositionCostPill();
  }

  function repositionCostPill() {
    const map = document.getElementById("partner-yt-orgmap");
    const pill = document.getElementById("cost-pill");
    if (!map || !pill) return;
    const mapRect = map.getBoundingClientRect();
    const wrap = map.parentElement;
    if (!wrap) return;
    const wrapRect = wrap.getBoundingClientRect();
    const mapBottom = mapRect.bottom - wrapRect.top;
    pill.style.top = "";
    pill.style.bottom = "";
    if (window.innerWidth <= 1100) {
      pill.style.top = Math.max(mapBottom + 6, 8) + "px";
      pill.style.right = "12px";
      pill.style.left = "auto";
    } else {
      pill.style.top = "10px";
      pill.style.right = "12px";
      pill.style.left = "auto";
    }
  }

  function syncOrgMapFromEvents() {
    const activeStage = document.querySelector(".stage.stage--active .stage__label");
    if (activeStage) {
      activeTeam = activeStage.textContent.trim().replace(/\s+/g, "_").toLowerCase();
    }
    document.querySelectorAll(".yt-org-lane").forEach((lane) => {
      lane.classList.toggle("is-active", lane.dataset.team === activeTeam);
    });
    document.querySelectorAll(".activity-agent[data-agent]").forEach((el) => {
      const id = el.dataset.agent;
      const st = (el.querySelector(".activity-agent__status")?.textContent || "idle").trim();
      agentStates[id] = st;
    });
    document.querySelectorAll(".yt-org-agent").forEach((row) => {
      const id = row.dataset.agent;
      const st = agentStates[id] || "idle";
      row.classList.toggle("is-active", st === "active" || st === "waiting");
      row.classList.toggle("is-error", st === "error");
    });
  }

  function enhanceActivityPanel(config) {
    document.querySelectorAll(".activity-agent[data-agent]").forEach((el) => {
      const id = el.dataset.agent;
      const nameEl = el.querySelector(".activity-agent__name") || el;
      const label = displayName(id, config);
      if (nameEl.textContent !== label && !nameEl.dataset.ytNamed) {
        nameEl.textContent = label;
        nameEl.dataset.ytNamed = "1";
      }
    });
  }

  function watchPipeline(config) {
    const obs = new MutationObserver(() => {
      syncOrgMapFromEvents();
      enhanceActivityPanel(config);
    });

    const root = document.querySelector(".dashboard") || document.body;
    obs.observe(root, { subtree: true, childList: true, characterData: true, attributes: true });

    setInterval(() => syncOrgMapFromEvents(), 800);
  }

  async function boot() {
    try {
      const res = await fetch("/api/config");
      appConfig = await res.json();
    } catch (e) {
      return;
    }
    buildOrgMap(appConfig);
    enhanceActivityPanel(appConfig);
    watchPipeline(appConfig);
    syncOrgMapFromEvents();
    window.addEventListener("resize", repositionCostPill);

    setInterval(() => enhanceActivityPanel(appConfig), 2000);
  }

  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", () => setTimeout(boot, 400));
  } else {
    setTimeout(boot, 400);
  }
})();
