(function () {
  if (!window.PARTNER_YT_MODE) return;

  const POLL_MS = 1500;
  let pollTimer = null;

  function el(id) {
    return document.getElementById(id);
  }

  function setStatus(text, kind) {
    const node = el("partner-yt-status");
    if (!node) return;
    node.textContent = text || "";
    node.className = "partner-yt-control__status";
    if (kind) node.classList.add("partner-yt-control__status--" + kind);
  }

  function setBusy(busy) {
    const btn = el("partner-yt-run");
    const input = el("partner-yt-keyword");
    const select = el("partner-yt-provider");
    if (btn) btn.disabled = busy;
    if (input) input.disabled = busy;
    if (select) select.disabled = busy;
  }

  async function fetchStatus() {
    const res = await fetch("/partner/api/yt/status");
    return res.json();
  }

  async function pollUntilDone() {
    try {
      const data = await fetchStatus();
      if (data.running) {
        setStatus("실행 중: " + (data.keyword || "…"), "busy");
        setBusy(true);
        return;
      }
      clearInterval(pollTimer);
      pollTimer = null;
      setBusy(false);
      if (data.status === "completed") {
        setStatus("#" + data.project_id + " 완료", "ok");
      } else if (data.status === "needs_new_idea") {
        setStatus("#" + data.project_id + " 아이디어 재요청", "busy");
      } else if (data.ok === false) {
        setStatus(data.error || data.message || "실패", "err");
      } else {
        setStatus(data.message || data.status || "완료", "ok");
      }
    } catch (e) {
      clearInterval(pollTimer);
      pollTimer = null;
      setBusy(false);
      setStatus("상태 조회 실패", "err");
    }
  }

  async function onRun() {
    const keyword = (el("partner-yt-keyword")?.value || "").trim();
    const provider = el("partner-yt-provider")?.value || "mock";
    if (!keyword) {
      setStatus("키워드를 입력하세요", "err");
      return;
    }
    setBusy(true);
    setStatus("시작 중…", "busy");
    try {
      const res = await fetch("/partner/api/yt/run", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ keyword, provider }),
      });
      const data = await res.json();
      if (!data.ok) {
        setBusy(false);
        setStatus(data.error || "시작 실패", "err");
        return;
      }
      setStatus(data.message || "실행 중…", "busy");
      if (pollTimer) clearInterval(pollTimer);
      pollTimer = setInterval(pollUntilDone, POLL_MS);
      pollUntilDone();
    } catch (e) {
      setBusy(false);
      setStatus("API 연결 실패", "err");
    }
  }

  function applyYtUi(lang, pack) {
    const yt = (pack && pack.yt_ui) || {};
    const runBtn = el("partner-yt-run");
    const input = el("partner-yt-keyword");
    if (runBtn && yt.run) runBtn.textContent = yt.run;
    if (input && yt.keyword_ph) input.placeholder = yt.keyword_ph;
  }

  window.partnerApplyYtUi = applyYtUi;

  function mount() {
    if (el("partner-yt-control")) return;
    const controls = document.querySelector(".topbar__controls");
    if (!controls) return;

    const wrap = document.createElement("div");
    wrap.id = "partner-yt-control";
    wrap.className = "partner-yt-control";
    wrap.innerHTML =
      '<span class="partner-yt-control__label">YT RUN</span>' +
      '<input id="partner-yt-keyword" class="partner-yt-control__input" type="text" placeholder="키워드" maxlength="120" autocomplete="off">' +
      '<select id="partner-yt-provider" class="partner-yt-control__select" title="LLM">' +
      '<option value="mock">mock</option>' +
      '<option value="openai">openai</option>' +
      '<option value="anthropic">anthropic</option>' +
      '</select>' +
      '<button type="button" id="partner-yt-run" class="partner-yt-control__run">Run</button>' +
      '<span id="partner-yt-status" class="partner-yt-control__status"></span>';

    const conn = el("conn-status");
    if (conn && conn.parentNode === controls) {
      conn.after(wrap);
    } else {
      controls.prepend(wrap);
    }

    el("partner-yt-run").addEventListener("click", onRun);
    el("partner-yt-keyword").addEventListener("keydown", (e) => {
      if (e.key === "Enter") onRun();
    });

    fetch("/partner/api/yt/info")
      .then((r) => r.json())
      .then((info) => {
        const label = wrap.querySelector(".partner-yt-control__label");
        if (label && info.channel) {
          label.textContent = info.channel;
          label.title = "YouTube — keyword + Run";
        }
      })
      .catch(() => {});

    fetch("/partner/api/locales")
      .then((r) => r.json())
      .then((packs) => {
        const lang = localStorage.getItem("partner_lang") || window.PARTNER_DEFAULT_LANG || "ko-mixed";
        applyYtUi(lang, packs[lang]);
      })
      .catch(() => {});

    fetchStatus().then((data) => {
      if (data.running) {
        setBusy(true);
        setStatus("실행 중: " + (data.keyword || ""), "busy");
        pollTimer = setInterval(pollUntilDone, POLL_MS);
      }
    }).catch(() => {});
  }

  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", mount);
  } else {
    mount();
  }
})();
