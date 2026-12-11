/* Feu tricolore de supervision des tunnels et proxys — BA22
 *
 * Trois points (vert, orange, rouge) : seul celui de l'état courant est allumé.
 *   - page de pointage  : mode "kiosque" → simple voyant, non cliquable
 *   - page admin        : mode "admin"   → clic = panneau de détail par sonde
 *
 * Une seule interrogation de Kuma alimente un ou plusieurs voyants :
 *   <script>
 *     window.SUPERVISION_CONFIG = {
 *       cibles: [
 *         { container: "#supervisionKiosque", mode: "kiosque" },
 *         { container: "#supervisionAdmin",   mode: "admin" }
 *       ],
 *       url: SUPABASE_URL + "/functions/v1/kuma-status",   // ou "demo" pour tester
 *       anonKey: SUPABASE_ANON_KEY,
 *       kumaPage: "https://status.geronimo22.ynh.fr/status/ba22"  // lien dans le détail (admin)
 *     };
 *   </script>
 *   <script src="supervision.js"></script>
 * (Ancienne forme acceptée : { mode, container } pour un seul voyant.)
 */
(function () {
  "use strict";
  const CFG = Object.assign({
    mode: "kiosque",
    container: "#supervision",
    url: "",
    anonKey: "",
    kumaPage: "",
    interval: 60000,       // rafraîchissement : 1 min
    staleMinutes: 10,      // au-delà, une sonde sans nouvelle mesure passe en orange
    taille: 24,            // diamètre des points en pixels
  }, window.SUPERVISION_CONFIG || {});
  const cibles = (CFG.cibles && CFG.cibles.length ? CFG.cibles : [{ container: CFG.container, mode: CFG.mode }])
    .map((c) => {
      let el = document.querySelector(c.container);
      if (!el) { el = document.createElement("div"); el.className = "sup-float"; document.body.appendChild(el); }
      return { el, admin: c.mode === "admin", open: false };
    });

  const css = `
  .sup-float{position:fixed;top:10px;right:12px;z-index:9999}
  .sup{position:relative;display:inline-block;font-family:inherit;color:#1f2328}
  .sup-light{display:inline-flex;gap:calc(var(--sup-t)*.45);align-items:center;padding:calc(var(--sup-t)*.35) calc(var(--sup-t)*.55);border-radius:999px;
    background:#24292f;box-shadow:0 1px 3px rgba(0,0,0,.25);border:0;font:inherit}
  .sup.admin .sup-light{cursor:pointer}
  .sup.admin .sup-light:focus-visible{outline:2px solid #0969da;outline-offset:2px}
  .sup-l{width:var(--sup-t);height:var(--sup-t);border-radius:50%;opacity:.18;transition:opacity .3s,box-shadow .3s}
  .sup-l.g{background:#2da44e}.sup-l.o{background:#d4a72c}.sup-l.r{background:#e5534b}
  .sup-l.on{opacity:1}
  .sup-l.g.on{box-shadow:0 0 10px #2da44e}.sup-l.o.on{box-shadow:0 0 10px #d4a72c}
  .sup-l.r.on{box-shadow:0 0 12px #e5534b;animation:supblink 1.2s infinite}
  @keyframes supblink{50%{opacity:.55}}
  .sup-panel{display:none;position:absolute;right:0;top:calc(100% + 6px);width:min(440px,90vw);
    background:#fff;border:1px solid #d0d7de;border-radius:10px;box-shadow:0 8px 24px rgba(0,0,0,.15);
    padding:10px 14px 12px;text-align:left;z-index:10000}
  .sup.open .sup-panel{display:block}
  .sup-head{font-weight:600;font-size:14px;margin-bottom:2px}
  .sup-sub{color:#57606a;font-size:12px}
  .sup-group{font-size:11px;text-transform:uppercase;letter-spacing:.04em;color:#57606a;margin:10px 0 2px}
  .sup-row{display:grid;grid-template-columns:10px 1fr auto;gap:8px;align-items:center;padding:4px 0;font-size:13px;border-bottom:1px dashed #eaeef2}
  .sup-row:last-child{border-bottom:0}
  .sup-dot{width:10px;height:10px;border-radius:50%}
  .sup-msg{color:#cf222e;font-size:12px;display:block}
  .sup-meta{color:#57606a;font-size:11px;white-space:nowrap;text-align:right}
  .sup-foot{margin-top:8px;font-size:12px;display:flex;justify-content:flex-end}
  .sup-foot a{color:#0969da}`;
  const st = document.createElement("style");
  st.textContent = css;
  document.head.appendChild(st);
  document.documentElement.style.setProperty("--sup-t", (parseInt(CFG.taille, 10) || 24) + "px");

  const COLORS = { up: "#1a7f37", down: "#cf222e", pending: "#bf8700", maint: "#0969da", none: "#8c959f", stale: "#bf8700" };
  const LABEL = { down: "EN PANNE", pending: "incertain", maint: "maintenance", none: "pas de mesure", stale: "mesure ancienne", up: "" };
  const esc = (s) => String(s ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));

  function ago(iso) {
    if (!iso) return "jamais";
    const min = Math.round((Date.now() - new Date(iso).getTime()) / 60000);
    if (min < 1) return "à l'instant";
    if (min < 60) return `il y a ${min} min`;
    const h = Math.floor(min / 60);
    return h < 48 ? `il y a ${h} h` : `il y a ${Math.floor(h / 24)} j`;
  }

  // Délai sans nouvelle mesure au-delà duquel une sonde est suspecte :
  // 2 intervalles + 2 min de marge, et jamais moins que staleMinutes.
  function seuilMs(m) {
    const parIntervalle = m.interval ? (m.interval * 2 + 120) * 1000 : 0;
    return Math.max(CFG.staleMinutes * 60000, parIntervalle);
  }
  function rythme(sec) {
    if (!sec) return "";
    if (sec < 90) return `toutes les ${sec} s`;
    if (sec < 5400) return `toutes les ${Math.round(sec / 60)} min`;
    const h = sec / 3600;
    return `toutes les ${Number.isInteger(h) ? h : h.toFixed(1).replace(".", ",")} h`;
  }

  function stateOf(m) {
    if (m.status === 0) return "down";
    if (m.status === 3) return "maint";
    if (m.status === 2) return "pending";
    if (m.status == null || !m.time) return "none";
    if (Date.now() - new Date(m.time).getTime() > seuilMs(m)) return "stale";
    return "up";
  }

  // Calcule l'état global (g / o / r / null) + le contenu du détail
  function analyse(data, fetchError) {
    if (fetchError) return { light: null, head: "Supervision : impossible de joindre Supabase", body: `<div class="sup-sub">${esc(fetchError)}</div>` };
    if (!data) return { light: null, head: "Chargement…", body: "" };
    if (!data.ok) return {
      light: "o", head: "Uptime Kuma ne répond pas (serveur maison ?)",
      body: `<div class="sup-sub">${esc(data.error)} · vérifié ${ago(data.checkedAt)}</div>`,
    };
    const ms = data.monitors.map((m) => ({ ...m, st: stateOf(m) }));
    const down = ms.filter((m) => m.st === "down");
    const doubt = ms.filter((m) => ["pending", "stale", "none"].includes(m.st));
    let light, head;
    if (!ms.length) { light = "o"; head = "Aucune sonde sur la page de statut Kuma"; }
    else if (down.length) { light = "r"; head = `${down.length} en panne : ${down.map((m) => esc(m.name)).join(", ")}`; }
    else if (doubt.length) { light = "o"; head = `À surveiller : ${doubt.map((m) => esc(m.name)).join(", ")}`; }
    else { light = "g"; head = `Tout fonctionne (${ms.length}/${ms.length})`; }

    let body = `<div class="sup-sub">vérifié ${ago(data.checkedAt)} · actualisation chaque minute</div>`;
    const groups = {};
    ms.forEach((m) => (groups[m.group] = groups[m.group] || []).push(m));
    for (const [g, list] of Object.entries(groups)) {
      body += `<div class="sup-group">${esc(g)}</div>`;
      for (const m of list) {
        const up = m.uptime24 != null ? `${(m.uptime24 * 100).toFixed(m.uptime24 >= 0.999 ? 0 : 1)} % / 24 h · ` : "";
        const msg = m.st !== "up" && m.st !== "maint"
          ? `<span class="sup-msg">${esc(LABEL[m.st])}${m.msg ? " — " + esc(m.msg) : ""}</span>` : "";
        body += `<div class="sup-row"><span class="sup-dot" style="background:${COLORS[m.st]}"></span>
          <span>${esc(m.name)}${msg}</span>
          <span class="sup-meta">${up}${ago(m.time)}${m.ping != null && m.st === "up" ? ` · ${m.ping} ms` : ""}${m.interval ? `<br>${rythme(m.interval)}` : ""}</span></div>`;
      }
    }
    return { light, head, body };
  }

  function render(data, fetchError) {
    const a = analyse(data, fetchError);
    const lights = ["g", "o", "r"].map((c) => `<span class="sup-l ${c}${a.light === c ? " on" : ""}"></span>`).join("");
    const label = { g: "Supervision : tout fonctionne", o: "Supervision : à surveiller", r: "Supervision : panne" }[a.light] || "Supervision : état inconnu";
    const link = CFG.kumaPage ? `<div class="sup-foot"><a href="${esc(CFG.kumaPage)}" target="_blank" rel="noopener">Ouvrir Uptime Kuma ↗</a></div>` : "";

    cibles.forEach((c) => {
      if (!c.admin) {
        // Kiosque : voyant seul, pas d'interaction, pas de détail
        c.el.innerHTML = `<div class="sup"><span class="sup-light" role="img" aria-label="${label}">${lights}</span></div>`;
        return;
      }
      c.el.innerHTML = `<div class="sup admin${c.open ? " open" : ""}">
        <button type="button" class="sup-light" aria-label="${label}" aria-expanded="${c.open}" title="${esc(a.head.replace(/<[^>]+>/g, ""))}">${lights}</button>
        <div class="sup-panel"><div class="sup-head">${a.head}</div>${a.body}${link}</div></div>`;
      const btn = c.el.querySelector(".sup-light");
      btn.onclick = (e) => {
        e.stopPropagation();
        c.open = !c.open;
        c.el.firstElementChild.classList.toggle("open", c.open);
        btn.setAttribute("aria-expanded", c.open);
      };
    });
  }

  // admin : fermer le détail en cliquant ailleurs ou avec Échap
  const fermer = (c) => { c.open = false; c.el.firstElementChild?.classList.remove("open"); };
  if (cibles.some((c) => c.admin)) {
    document.addEventListener("click", (e) => cibles.forEach((c) => { if (c.admin && c.open && !c.el.contains(e.target)) fermer(c); }));
    document.addEventListener("keydown", (e) => { if (e.key === "Escape") cibles.forEach((c) => c.admin && c.open && fermer(c)); });
  }

  function demoData() {
    const now = Date.now(), iso = (m) => new Date(now - m * 60000).toISOString();
    const scenario = (location.hash.match(/demo=(\w+)/) || [])[1] || "ko";
    const ms = [
      { id: 1, interval: 60, group: "Tunnels ngrok", name: "Tunnel DPD prod", status: 1, msg: "", time: iso(0.5), ping: 84, uptime24: 1 },
      { id: 2, interval: 60, group: "Tunnels ngrok", name: "Tunnel DPD test", status: 1, msg: "", time: iso(0.7), ping: 91, uptime24: 0.996 },
      { id: 3, interval: 300, group: "Proxys DPD (pm2)", name: "Proxy DPD prod :3000", status: 1, msg: "", time: iso(0.4), ping: 120, uptime24: 1 },
      { id: 4, interval: 300, group: "Proxys DPD (pm2)", name: "Proxy DPD test :3001", status: 1, msg: "", time: iso(0.6), ping: 133, uptime24: 0.98 },
      { id: 5, group: "Sites", name: "www.esl22.fr", status: 1, msg: "", time: iso(300), ping: 45, uptime24: 1, interval: 6 * 3600 },
    ];
    if (scenario === "ko") Object.assign(ms[0], { status: 0, msg: "ERR_NGROK_3200 — endpoint offline", uptime24: 0.912 });
    if (scenario === "warn") Object.assign(ms[3], { time: iso(25) });
    if (scenario === "kuma") return { ok: false, checkedAt: iso(0), error: "Kuma a répondu HTTP 502 / 502" };
    return { ok: true, checkedAt: iso(0), monitors: ms };
  }

  async function refresh() {
    if (CFG.url === "demo") return render(demoData());
    try {
      const res = await fetch(CFG.url, {
        method: "GET",
        // clé anon « historique » (JWT, commence par eyJ) → aussi en Authorization ;
        // clé publishable (sb_publishable_…) → en-tête apikey seulement
        headers: CFG.anonKey.startsWith("eyJ")
          ? { apikey: CFG.anonKey, Authorization: `Bearer ${CFG.anonKey}` }
          : { apikey: CFG.anonKey },
        cache: "no-store",
      });
      if (!res.ok) throw new Error(`HTTP ${res.status}`);
      render(await res.json());
    } catch (e) {
      render(null, e.message || String(e));
    }
  }

  render(null);
  refresh();
  setInterval(refresh, CFG.interval);
  if (CFG.url === "demo") window.addEventListener("hashchange", refresh);
})();
