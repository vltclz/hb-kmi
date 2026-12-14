/* HB Kmi — Mobile-First SPA */
let STATE = null;
let ACTIVE_TAB = "hitster";
let ACTIVE_PC_ROUND = 1;
let HITSTER_FILTER = "";
let BONUS_DELTA = 1;
let SORTABLE_INST = null;
let PIN_BUF = "";

const $ = (id) => document.getElementById(id);

function esc(str) {
  return String(str ?? "")
    .replaceAll("&", "&amp;")
    .replaceAll("<", "&lt;")
    .replaceAll(">", "&gt;")
    .replaceAll('"', "&quot;");
}

function toast(msg) {
  const el = $("toast");
  el.textContent = msg;
  el.classList.remove("hidden");
  clearTimeout(el._t);
  el._t = setTimeout(() => el.classList.add("hidden"), 2200);
}

async function api(url, opts = {}) {
  const res = await fetch(url, {
    headers: { "Content-Type": "application/json", ...(opts.headers || {}) },
    ...opts,
  });
  if (res.status === 401) {
    showPinScreen();
    throw new Error("Non authentifié");
  }
  const data = await res.json().catch(() => ({}));
  if (!res.ok) {
    toast(data.detail || "Erreur");
    throw new Error(data.detail || "Erreur API");
  }
  return data;
}

/* --- PIN Auth --- */
function showPinScreen() {
  $("app-shell").classList.add("hidden");
  $("pin-screen").classList.remove("hidden");
  PIN_BUF = "";
  updatePinDots();
}

function showAppShell() {
  $("pin-screen").classList.add("hidden");
  $("app-shell").classList.remove("hidden");
}

function updatePinDots() {
  const spans = $("pin-dots").querySelectorAll("span");
  spans.forEach((s, i) => s.classList.toggle("filled", i < PIN_BUF.length));
}

async function submitPin() {
  $("pin-error").textContent = "";
  try {
    const res = await fetch("/api/auth/login", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ pin: PIN_BUF }),
    });
    if (!res.ok) {
      $("pin-error").textContent = "Mauvais code PIN";
      PIN_BUF = "";
      updatePinDots();
      return;
    }
    showAppShell();
    await loadState();
  } catch {
    $("pin-error").textContent = "Erreur réseau";
  }
}

function setupPinPad() {
  $("pin-pad").addEventListener("click", (e) => {
    const btn = e.target.closest("button");
    if (!btn) return;
    if (btn.dataset.digit !== undefined && PIN_BUF.length < 4) {
      PIN_BUF += btn.dataset.digit;
      updatePinDots();
      if (PIN_BUF.length === 4) submitPin();
    } else if (btn.dataset.action === "clear") {
      PIN_BUF = "";
      updatePinDots();
    } else if (btn.dataset.action === "back") {
      PIN_BUF = PIN_BUF.slice(0, -1);
      updatePinDots();
    }
  });
  window.addEventListener("keydown", (e) => {
    if ($("pin-screen").classList.contains("hidden")) return;
    if (/^[0-9]$/.test(e.key) && PIN_BUF.length < 4) {
      PIN_BUF += e.key;
      updatePinDots();
      if (PIN_BUF.length === 4) submitPin();
    } else if (e.key === "Backspace") {
      PIN_BUF = PIN_BUF.slice(0, -1);
      updatePinDots();
    }
  });
}

/* --- Navigation & State --- */
async function loadState() {
  STATE = await api("/api/state");
  render();
}

function setTab(tab) {
  ACTIVE_TAB = tab;
  document.querySelectorAll(".tab-btn").forEach((b) => {
    b.classList.toggle("active", b.dataset.tab === tab);
  });
  document.querySelectorAll(".tab-panel").forEach((p) => p.classList.add("hidden"));
  $(`tab-${tab}`).classList.remove("hidden");
  render();
}

function render() {
  if (!STATE) return;
  if (ACTIVE_TAB === "hitster") renderHitster();
  else if (ACTIVE_TAB === "pc") renderPointsCommuns();
  else if (ACTIVE_TAB === "kahoot") renderKahoot();
  else if (ACTIVE_TAB === "chaise") renderChaise();
  else if (ACTIVE_TAB === "bonus") renderBonus();
  else if (ACTIVE_TAB === "leaderboard") renderLeaderboard();
}

function lockedMessage(title) {
  return `
    <div class="card" style="text-align:center; padding: 24px 12px;">
      <div style="font-size:28px; margin-bottom:6px;">🔒</div>
      <div style="font-weight:700; margin-bottom:4px;">${esc(title)} verrouillé</div>
      <div class="muted small">Validez et figez d'abord la frise du Hitster Humain pour créer les 11 équipes.</div>
      <button class="btn btn-primary" style="margin-top:12px;" onclick="setTab('hitster')">Aller au Hitster</button>
    </div>
  `;
}

/* --- TAB 1: HITSTER HUMAIN --- */
function renderHitster() {
  const el = $("tab-hitster");
  const h = STATE.hitster;

  if (SORTABLE_INST) {
    SORTABLE_INST.destroy();
    SORTABLE_INST = null;
  }

  if (!h.frozen) {
    const placed = h.order.length;
    const total = h.total_players;
    const pct = Math.round((placed / total) * 100);
    const filteredPool = h.pool.filter((pid) => {
      if (!HITSTER_FILTER) return true;
      const s = h.songs[pid];
      const q = HITSTER_FILTER.toLowerCase();
      return s.player.toLowerCase().includes(q) || s.artist.toLowerCase().includes(q) || s.title.toLowerCase().includes(q);
    });

    el.innerHTML = `
      <div class="card">
        <div class="row">
          <div>
            <b>Hitster Humain</b>
            <span class="badge badge-gold" style="margin-left:4px;">${placed}/${total}</span>
          </div>
          <div class="row">
            ${placed < total ? `<button class="btn btn-sm" id="btn-place-all">+ Tous</button>` : ""}
            <button class="btn btn-sm btn-green" id="btn-validate-hitster" ${placed < total ? "disabled" : ""}>Valider &amp; Figer</button>
          </div>
        </div>
        <div class="progress-bar"><div class="progress-fill" style="width:${pct}%"></div></div>
        <div class="muted small">Années masquées anti-triche · Glissez via ≡ pour ordonner (du plus ancien au plus récent).</div>
      </div>

      ${h.pool.length > 0 ? `
      <div class="card">
        <div class="row" style="margin-bottom:5px;">
          <span class="section-title" style="margin:0;">À placer (${h.pool.length})</span>
          <input id="hitster-filter" class="input" style="width:140px; padding:3px 6px;" placeholder="Filtrer..." value="${esc(HITSTER_FILTER)}">
        </div>
        <div class="pool-chips" id="pool-chips">
          ${filteredPool.map((pid) => {
            const s = h.songs[pid];
            return `<button class="pool-chip" data-add="${pid}"><b>${esc(s.player)}</b> · ${esc(s.artist)}</button>`;
          }).join("")}
        </div>
      </div>` : ""}

      <div class="section-title">Frise (${placed} placés · trait doré = fin de trio)</div>
      <div class="timeline-list" id="hitster-timeline">
        ${h.order.map((pid, idx) => {
          const s = h.songs[pid];
          const isTrioEnd = (idx + 1) % 3 === 0;
          return `
            <div class="tl-item ${isTrioEnd ? "trio-end" : ""}" data-id="${pid}">
              <span class="drag-handle">≡</span>
              <span class="tl-idx">${idx + 1}</span>
              <div class="tl-body">
                <div class="tl-player">${esc(s.player)}</div>
                <div class="tl-song">${esc(s.artist)} – ${esc(s.title)}</div>
              </div>
              <button class="tl-remove" data-remove="${pid}" title="Retirer">✕</button>
            </div>
          `;
        }).join("")}
        ${placed === 0 ? `<div class="muted small" style="text-align:center; padding:18px;">Touchez un invité ci-dessus pour l'ajouter à la frise.</div>` : ""}
      </div>
    `;

    const filterInput = $("hitster-filter");
    if (filterInput) {
      filterInput.addEventListener("input", (e) => {
        HITSTER_FILTER = e.target.value;
        renderHitster();
        const f = $("hitster-filter");
        if (f) { f.focus(); f.setSelectionRange(f.value.length, f.value.length); }
      });
    }

    const poolEl = $("pool-chips");
    if (poolEl) {
      poolEl.addEventListener("click", async (e) => {
        const btn = e.target.closest("[data-add]");
        if (!btn) return;
        const nextOrder = [...STATE.hitster.order, btn.dataset.add];
        STATE = await api("/api/hitster/order", { method: "PUT", body: JSON.stringify({ order: nextOrder }) });
        renderHitster();
      });
    }

    const placeAll = $("btn-place-all");
    if (placeAll) {
      placeAll.addEventListener("click", async () => {
        const nextOrder = [...STATE.hitster.order, ...STATE.hitster.pool];
        STATE = await api("/api/hitster/order", { method: "PUT", body: JSON.stringify({ order: nextOrder }) });
        renderHitster();
        toast("Tous les joueurs ajoutés");
      });
    }

    $("btn-validate-hitster").addEventListener("click", async () => {
      if (!confirm("Valider et figer la frise Hitster ? Les dates seront révélées et les 11 équipes créées.")) return;
      STATE = await api("/api/hitster/validate", { method: "POST" });
      render();
      toast("Frise figée · 11 équipes créées !");
    });

    const tl = $("hitster-timeline");
    tl.addEventListener("click", async (e) => {
      const btn = e.target.closest("[data-remove]");
      if (!btn) return;
      const pid = btn.dataset.remove;
      const nextOrder = STATE.hitster.order.filter((id) => id !== pid);
      STATE = await api("/api/hitster/order", { method: "PUT", body: JSON.stringify({ order: nextOrder }) });
      renderHitster();
    });

    if (window.Sortable && placed > 1) {
      SORTABLE_INST = new Sortable(tl, {
        handle: ".drag-handle",
        animation: 150,
        ghostClass: "sortable-ghost",
        chosenClass: "sortable-chosen",
        onEnd: async () => {
          const nextOrder = Array.from(tl.querySelectorAll(".tl-item")).map((n) => n.dataset.id);
          STATE = await api("/api/hitster/order", { method: "PUT", body: JSON.stringify({ order: nextOrder }) });
          renderHitster();
        },
      });
    }
    return;
  }

  // FROZEN VIEW: show teams sorted by Hitster score desc (for Loup-Garou name picking)
  const teamsSorted = [...STATE.teams].sort((a, b) => b.hitster_score - a.hitster_score || a.position - b.position);
  const takenNames = new Set(STATE.teams.map((t) => t.name));

  el.innerHTML = `
    <div class="card">
      <div class="row">
        <div>
          <b>Hitster figé</b>
          <span class="badge badge-green" style="margin-left:4px;">11 équipes</span>
        </div>
        <button class="btn btn-sm btn-danger" id="btn-reset-hitster">Réinitialiser</button>
      </div>
      <div class="muted small" style="margin-top:4px;">
        Classées par score Hitster : les meilleures choisissent leur nom de Loup-Garou en premier.
      </div>
    </div>

    ${teamsSorted.map((t, rankIdx) => {
      const memberLines = t.member_ids.map((pid) => {
        const s = h.songs[pid];
        return `<span><b>${esc(s.player)}</b> · ${esc(s.artist)} – ${esc(s.title)}<span class="date-tag">${esc(s.date_label)}</span></span>`;
      }).join("");
      const isCustom = !STATE.loup_garou_names.includes(t.name);
      return `
        <div class="team-card">
          <div class="row">
            <div>
              <span class="badge badge-blue">#${rankIdx + 1}</span>
              <span class="muted small" style="margin-left:4px;">Trio ${t.position}</span>
            </div>
            <span class="badge ${t.hitster_score >= 3 ? "badge-green" : t.hitster_score > 0 ? "badge-gold" : "badge-red"}">
              ${t.hitster_score} pts · ${esc(t.hitster_reason)}
            </span>
          </div>
          <div class="team-members-dates">${memberLines}</div>
          <div class="row">
            <select class="select team-name-select" data-tid="${t.id}">
              <option value="${esc(t.name)}">${esc(t.name)}${isCustom ? " (perso)" : ""}</option>
              ${STATE.loup_garou_names
                .filter((n) => n !== t.name)
                .map((n) => `<option value="${esc(n)}" ${takenNames.has(n) ? "disabled" : ""}>${esc(n)}${takenNames.has(n) ? " (pris)" : ""}</option>`)
                .join("")}
            </select>
            <button class="btn btn-sm team-custom-btn" data-tid="${t.id}" data-name="${esc(t.name)}" title="Nom personnalisé">✎</button>
          </div>
        </div>
      `;
    }).join("")}
  `;

  $("btn-reset-hitster").addEventListener("click", async () => {
    if (!confirm("ATTENTION : Réinitialiser le Hitster efface TOUTES les équipes et TOUS les scores des autres onglets ! Continuer ?")) return;
    if (!confirm("Dernière confirmation : tout remettre à zéro ?")) return;
    STATE = await api("/api/hitster/reset", { method: "POST" });
    render();
    toast("Hitster et scores réinitialisés");
  });

  el.querySelectorAll(".team-name-select").forEach((sel) => {
    sel.addEventListener("change", async (e) => {
      const tid = e.target.dataset.tid;
      STATE = await api(`/api/teams/${tid}`, { method: "PATCH", body: JSON.stringify({ name: e.target.value }) });
      renderHitster();
      toast("Nom d'équipe mis à jour");
    });
  });

  el.querySelectorAll(".team-custom-btn").forEach((btn) => {
    btn.addEventListener("click", async () => {
      const next = prompt("Nom personnalisé de l'équipe :", btn.dataset.name);
      if (!next || !next.trim()) return;
      STATE = await api(`/api/teams/${btn.dataset.tid}`, { method: "PATCH", body: JSON.stringify({ name: next.trim() }) });
      renderHitster();
      toast("Équipe renommée");
    });
  });
}

/* --- TAB 2: POINTS COMMUNS --- */
function renderPointsCommuns() {
  const el = $("tab-pc");
  if (!STATE.hitster.frozen) {
    el.innerHTML = lockedMessage("Jeu des Points Communs");
    return;
  }

  const pc = STATE.points_communs;
  const round = pc.rounds.find((r) => r.id === ACTIVE_PC_ROUND) || pc.rounds[0];

  el.innerHTML = `
    <div class="round-pills" id="pc-pills">
      ${pc.rounds.map((r) => `
        <button class="round-pill ${r.id === round.id ? "active" : ""} ${r.revealed ? "revealed" : ""}" data-q="${r.id}">
          ${r.id}${r.revealed ? "✓" : ""}
        </button>
      `).join("")}
    </div>

    <div class="card">
      <div class="row" style="margin-bottom:4px;">
        <span class="badge badge-blue">Manche ${round.id}/10</span>
        <div class="row" style="gap:4px;">
          <span class="muted small">Camille :</span>
          <select id="pc-camille-sel" class="select" style="width:auto; padding:2px 5px; font-size:11px;">
            <option value="excluded" ${round.camille_state === "excluded" ? "selected" : ""}>Exclue (34)</option>
            <option value="yes" ${round.camille_state === "yes" ? "selected" : ""}>Oui (+1 / 35)</option>
            <option value="no" ${round.camille_state === "no" ? "selected" : ""}>Non (35)</option>
          </select>
        </div>
      </div>
      <div style="font-weight:700; font-size:14px; margin:4px 0 8px;">${esc(round.label)}</div>

      <div class="guess-grid">
        ${STATE.teams.map((t) => {
          const val = round.guesses[String(t.id)] ?? "";
          const scoreInfo = round.round_scores[String(t.id)];
          const badge = scoreInfo
            ? `<span class="badge ${scoreInfo.round_pts === 3 ? "badge-green" : scoreInfo.round_pts > 0 ? "badge-gold" : ""}">+${scoreInfo.round_pts} (Δ${scoreInfo.diff})</span>`
            : "";
          return `
            <div class="guess-cell">
              <div class="guess-cell-top">
                <span class="tname">${esc(t.name)}</span>
                ${badge}
              </div>
              <input type="number" inputmode="numeric" min="0" max="40" class="guess-input" data-tid="${t.id}" value="${val}" placeholder="0–${round.total_people}">
            </div>
          `;
        }).join("")}
      </div>

      <div class="row" style="margin-top:8px;">
        <button class="btn btn-sm" id="btn-save-guesses">Enregistrer</button>
        <button class="btn btn-sm ${round.revealed ? "" : "btn-green"}" id="btn-toggle-reveal">
          ${round.revealed ? "Masquer la réponse" : "Révéler la réponse"}
        </button>
      </div>

      ${round.revealed ? `
        <div class="reveal-box">
          <div class="row">
            <div>
              <div class="muted small">Vraie réponse (Valentin &amp; Gautier inclus)</div>
              <div class="reveal-total">${round.target} / ${round.total_people}</div>
            </div>
            <span class="badge badge-green">Exact: 3 · 1er: 2 · 2e: 1</span>
          </div>
          <details style="margin-top:6px;">
            <summary class="small" style="cursor:pointer; color:var(--accent-2);">Voir qui a dit Oui (${round.yes_players.length})</summary>
            <div class="small muted" style="margin-top:4px; line-height:1.5;">${round.yes_players.map(esc).join(", ")}</div>
          </details>
        </div>
      ` : ""}
    </div>

    <div class="card">
      <div class="section-title" style="margin-top:0;">Cumul Points Communs → Olympiades (0–10)</div>
      <table class="mini-table">
        <thead><tr><th>Équipe</th><th class="num">Pts manches</th><th class="num">Pts général</th></tr></thead>
        <tbody>
          ${[...STATE.teams]
            .sort((a, b) => (pc.raw_totals[b.id] || 0) - (pc.raw_totals[a.id] || 0))
            .map((t) => `
              <tr>
                <td>${esc(t.name)}</td>
                <td class="num">${pc.raw_totals[String(t.id)] ?? 0}</td>
                <td class="num"><b style="color:var(--accent-2);">${pc.olympiades[String(t.id)] ?? 0}</b></td>
              </tr>
            `).join("")}
        </tbody>
      </table>
    </div>
  `;

  $("pc-pills").addEventListener("click", (e) => {
    const btn = e.target.closest("[data-q]");
    if (!btn) return;
    ACTIVE_PC_ROUND = Number(btn.dataset.q);
    renderPointsCommuns();
  });

  async function saveGuesses(silent = false) {
    const guesses = {};
    el.querySelectorAll(".guess-input").forEach((inp) => {
      const v = inp.value.trim();
      guesses[inp.dataset.tid] = v === "" ? null : Number(v);
    });
    STATE = await api(`/api/points-communs/${round.id}/guesses`, {
      method: "PUT",
      body: JSON.stringify({ guesses }),
    });
    if (!silent) toast("Estimations enregistrées");
  }

  $("btn-save-guesses").addEventListener("click", async () => {
    await saveGuesses(false);
    renderPointsCommuns();
  });

  $("btn-toggle-reveal").addEventListener("click", async () => {
    await saveGuesses(true);
    STATE = await api(`/api/points-communs/${round.id}/reveal`, {
      method: "POST",
      body: JSON.stringify({ revealed: !round.revealed }),
    });
    renderPointsCommuns();
  });

  $("pc-camille-sel").addEventListener("change", async (e) => {
    STATE = await api(`/api/points-communs/${round.id}/camille`, {
      method: "POST",
      body: JSON.stringify({ state: e.target.value }),
    });
    renderPointsCommuns();
  });
}

/* --- TAB 3: KAHOOT --- */
function renderKahoot() {
  const el = $("tab-kahoot");
  if (!STATE.hitster.frozen) {
    el.innerHTML = lockedMessage("Kahoot");
    return;
  }

  const k = STATE.kahoot;
  const playerTeamMap = {};
  STATE.teams.forEach((t) => t.member_ids.forEach((pid) => { playerTeamMap[pid] = t.name; }));
  const allPlayers = Object.values(STATE.hitster.songs).sort((a, b) => a.player.localeCompare(b.player, "fr"));
  const usedPlayers = new Set(Object.values(k.ranks));

  const rankPtsLabel = (r) => {
    if (r === 1) return "10 pts";
    if (r === 2) return "8 pts";
    if (r === 3) return "7 pts";
    if (r <= 7) return "5 pts";
    if (r <= 11) return "4 pts";
    if (r <= 15) return "3 pts";
    return "2 pts";
  };

  el.innerHTML = `
    <div class="card">
      <div class="row">
        <div>
          <b>Kahoot</b>
          <span class="muted small" style="margin-left:4px;">20e+ = 1 pt auto</span>
        </div>
        <div class="row">
          <button class="btn btn-sm ${k.mode === "balanced" ? "btn-primary" : ""}" id="btn-k-bal">Équilibré (0–10)</button>
          <button class="btn btn-sm ${k.mode === "raw" ? "btn-primary" : ""}" id="btn-k-raw">Brut</button>
        </div>
      </div>
    </div>

    <div class="card">
      <div class="section-title" style="margin-top:0;">Classement par équipe</div>
      <table class="mini-table">
        <thead><tr><th>Équipe</th><th class="num">Brut</th><th class="num">Pts général</th></tr></thead>
        <tbody>
          ${[...STATE.teams]
            .sort((a, b) => (k.raw_totals[b.id] || 0) - (k.raw_totals[a.id] || 0))
            .map((t) => `
              <tr>
                <td>${esc(t.name)}</td>
                <td class="num">${k.raw_totals[String(t.id)] ?? 0}</td>
                <td class="num"><b style="color:var(--accent-2);">${k.olympiades[String(t.id)] ?? 0}</b></td>
              </tr>
            `).join("")}
        </tbody>
      </table>
    </div>

    <div class="row" style="margin:6px 0;">
      <span class="section-title" style="margin:0;">Top 19 individuel</span>
      <button class="btn btn-sm btn-danger" id="btn-k-clear">Tout effacer</button>
    </div>
    <div class="rank-grid">
      ${Array.from({ length: 19 }, (_, i) => i + 1).map((r) => {
        const chosen = k.ranks[String(r)] || "";
        return `
          <div class="rank-row">
            <span class="rank-badge">#${r} · ${rankPtsLabel(r)}</span>
            <select class="select kahoot-rank-sel" data-rank="${r}">
              <option value="">— Choisir joueur —</option>
              ${allPlayers.map((p) => {
                const disabled = usedPlayers.has(p.id) && p.id !== chosen;
                return `<option value="${p.id}" ${p.id === chosen ? "selected" : ""} ${disabled ? "disabled" : ""}>${esc(p.player)} (${esc(playerTeamMap[p.id] || "")})</option>`;
              }).join("")}
            </select>
          </div>
        `;
      }).join("")}
    </div>
  `;

  $("btn-k-bal").addEventListener("click", async () => {
    STATE = await api("/api/kahoot/mode", { method: "POST", body: JSON.stringify({ mode: "balanced" }) });
    renderKahoot();
  });
  $("btn-k-raw").addEventListener("click", async () => {
    STATE = await api("/api/kahoot/mode", { method: "POST", body: JSON.stringify({ mode: "raw" }) });
    renderKahoot();
  });
  $("btn-k-clear").addEventListener("click", async () => {
    if (!confirm("Effacer tous les rangs Kahoot ?")) return;
    STATE = await api("/api/kahoot/ranks", { method: "PUT", body: JSON.stringify({ ranks: {} }) });
    renderKahoot();
  });

  el.querySelectorAll(".kahoot-rank-sel").forEach((sel) => {
    sel.addEventListener("change", async () => {
      const ranks = {};
      el.querySelectorAll(".kahoot-rank-sel").forEach((s) => {
        if (s.value) ranks[s.dataset.rank] = s.value;
      });
      STATE = await api("/api/kahoot/ranks", { method: "PUT", body: JSON.stringify({ ranks }) });
      renderKahoot();
    });
  });
}

/* --- TAB 4: CHAISE MUSICALE --- */
function renderChaise() {
  const el = $("tab-chaise");
  if (!STATE.hitster.frozen) {
    el.innerHTML = lockedMessage("Chaise Musicale");
    return;
  }

  const ch = STATE.chaise;
  const elimSet = new Set(ch.eliminated);
  const remaining = STATE.teams.filter((t) => !elimSet.has(t.id));
  const currentRound = Math.min(ch.eliminated.length + 1, 10);
  const teamsById = Object.fromEntries(STATE.teams.map((t) => [t.id, t]));

  el.innerHTML = `
    <div class="card">
      <div class="row">
        <div>
          <b>Chaise Musicale des Objets</b>
          <div class="muted small">Optionnelle · 0 pt tant qu'elle est désactivée</div>
        </div>
        <button class="btn btn-sm ${ch.enabled ? "btn-green" : ""}" id="btn-chaise-toggle">
          ${ch.enabled ? "Activée ✓" : "Désactivée"}
        </button>
      </div>
    </div>

    <div class="card">
      <details ${ch.enabled ? "open" : ""}>
        <summary style="font-weight:700; cursor:pointer;">Liste des 10 objets (Manche en cours : #${currentRound})</summary>
        <div style="margin-top:6px; display:flex; flex-direction:column; gap:3px;">
          ${ch.objects.map((o) => `
            <div class="small" style="padding:3px 6px; border-radius:6px; ${o.round === currentRound && ch.enabled ? "background:rgba(255,123,84,0.18); color:var(--text); font-weight:700;" : "color:var(--muted);"}">
              <b>M${o.round} :</b> ${esc(o.label)}
            </div>
          `).join("")}
        </div>
      </details>
    </div>

    ${ch.enabled ? `
      <div class="card">
        <div class="row" style="margin-bottom:6px;">
          <span class="section-title" style="margin:0;">
            ${remaining.length > 1 ? `Cliquer sur l'équipe éliminée (${remaining.length} en lice)` : `🏆 Vainqueur : ${esc(remaining[0]?.name || "")}`}
          </span>
          <div class="row">
            <button class="btn btn-sm" id="btn-ch-undo" ${ch.eliminated.length === 0 ? "disabled" : ""}>↩ Annuler</button>
            <button class="btn btn-sm btn-danger" id="btn-ch-reset" ${ch.eliminated.length === 0 ? "disabled" : ""}>Reset</button>
          </div>
        </div>

        ${remaining.length > 1 ? `
          <div class="chaise-grid">
            ${remaining.map((t) => `
              <button class="chaise-team-btn" data-elim="${t.id}">
                <div>${esc(t.name)}</div>
                <div class="muted small">${esc(t.members.join(", "))}</div>
              </button>
            `).join("")}
          </div>
        ` : ""}
      </div>

      ${ch.eliminated.length > 0 ? `
        <div class="card">
          <div class="section-title" style="margin-top:0;">Ordre d'élimination &amp; points</div>
          <table class="mini-table">
            <thead><tr><th>Pos.</th><th>Équipe</th><th class="num">Pts</th></tr></thead>
            <tbody>
              ${remaining.length === 1 ? `
                <tr>
                  <td><b style="color:var(--accent-2);">1er</b></td>
                  <td><b>${esc(remaining[0].name)}</b></td>
                  <td class="num"><b style="color:var(--accent-2);">${ch.olympiades[String(remaining[0].id)] ?? 10}</b></td>
                </tr>
              ` : ""}
              ${[...ch.eliminated].reverse().map((tid, i) => {
                const rank = STATE.teams.length - (ch.eliminated.length - 1 - i);
                return `
                  <tr>
                    <td>${rank}e</td>
                    <td>${esc(teamsById[tid]?.name || tid)}</td>
                    <td class="num">${ch.olympiades[String(tid)] ?? 0}</td>
                  </tr>
                `;
              }).join("")}
            </tbody>
          </table>
        </div>
      ` : ""}
    ` : ""}
  `;

  $("btn-chaise-toggle").addEventListener("click", async () => {
    STATE = await api("/api/chaise/toggle", { method: "POST", body: JSON.stringify({ enabled: !ch.enabled }) });
    renderChaise();
  });

  if (ch.enabled) {
    el.querySelectorAll("[data-elim]").forEach((btn) => {
      btn.addEventListener("click", async () => {
        STATE = await api("/api/chaise/eliminate", { method: "POST", body: JSON.stringify({ team_id: Number(btn.dataset.elim) }) });
        renderChaise();
      });
    });
    const undo = $("btn-ch-undo");
    if (undo) undo.addEventListener("click", async () => {
      STATE = await api("/api/chaise/undo", { method: "POST" });
      renderChaise();
    });
    const rst = $("btn-ch-reset");
    if (rst) rst.addEventListener("click", async () => {
      if (!confirm("Réinitialiser la Chaise Musicale ?")) return;
      STATE = await api("/api/chaise/reset", { method: "POST" });
      renderChaise();
    });
  }
}

/* --- TAB 5: BONUS / MALUS --- */
function renderBonus() {
  const el = $("tab-bonus");
  if (!STATE.hitster.frozen) {
    el.innerHTML = lockedMessage("Bonus / Malus");
    return;
  }

  const teamsById = Object.fromEntries(STATE.teams.map((t) => [t.id, t]));
  const deltas = [-3, -2, -1, 1, 2, 3, 5];

  el.innerHTML = `
    <div class="card">
      <div class="section-title" style="margin-top:0;">Ajouter un Bonus / Malus</div>
      <select id="bonus-team" class="select" style="margin-bottom:6px;">
        ${STATE.teams.map((t) => `<option value="${t.id}">${esc(t.name)} (${esc(t.members.join(", "))})</option>`).join("")}
      </select>

      <div class="delta-chips" id="delta-chips">
        ${deltas.map((d) => `
          <button class="delta-chip ${d > 0 ? "pos" : "neg"} ${d === BONUS_DELTA ? "selected" : ""}" data-d="${d}">${d > 0 ? `+${d}` : d}</button>
        `).join("")}
        <input id="bonus-custom" type="number" class="input" style="width:68px; text-align:center;" value="${BONUS_DELTA}">
      </div>

      <div class="row" style="margin-top:6px;">
        <input id="bonus-reason" class="input" placeholder="Raison (ex: Killer, Bingo, Défi...)">
        <button class="btn btn-primary" id="btn-add-bonus">Ajouter</button>
      </div>
      <div class="row-wrap" style="margin-top:6px;">
        ${["Killer", "Bingo", "Défi apéro", "Fair-play", "Triche !"].map((tag) => `
          <button class="btn btn-sm reason-preset" data-tag="${tag}">${tag}</button>
        `).join("")}
      </div>
    </div>

    <div class="card">
      <div class="section-title" style="margin-top:0;">Historique (${STATE.bonus.entries.length})</div>
      ${STATE.bonus.entries.length === 0 ? `<div class="muted small">Aucun bonus/malus pour le moment.</div>` : `
        <table class="mini-table">
          <tbody>
            ${STATE.bonus.entries.map((b) => `
              <tr>
                <td><b>${esc(teamsById[b.team_id]?.name || "?")}</b><br><span class="muted small">${esc(b.reason)}</span></td>
                <td class="num"><span class="badge ${b.delta > 0 ? "badge-green" : "badge-red"}">${b.delta > 0 ? `+${b.delta}` : b.delta}</span></td>
                <td class="num" style="width:28px;"><button class="tl-remove" data-del-bonus="${b.id}">✕</button></td>
              </tr>
            `).join("")}
          </tbody>
        </table>
      `}
    </div>
  `;

  $("delta-chips").addEventListener("click", (e) => {
    const btn = e.target.closest("[data-d]");
    if (!btn) return;
    BONUS_DELTA = Number(btn.dataset.d);
    $("bonus-custom").value = BONUS_DELTA;
    el.querySelectorAll(".delta-chip").forEach((c) => c.classList.toggle("selected", Number(c.dataset.d) === BONUS_DELTA));
  });

  $("bonus-custom").addEventListener("input", (e) => {
    BONUS_DELTA = Number(e.target.value) || 0;
  });

  el.querySelectorAll(".reason-preset").forEach((btn) => {
    btn.addEventListener("click", () => {
      $("bonus-reason").value = btn.dataset.tag;
    });
  });

  $("btn-add-bonus").addEventListener("click", async () => {
    const team_id = Number($("bonus-team").value);
    const delta = Number($("bonus-custom").value);
    const reason = $("bonus-reason").value.trim() || "Bonus";
    if (!delta) { toast("Entrez un nombre ≠ 0"); return; }
    STATE = await api("/api/bonus", { method: "POST", body: JSON.stringify({ team_id, delta, reason }) });
    renderBonus();
    toast(`${delta > 0 ? "+" : ""}${delta} pts ajoutés`);
  });

  el.querySelectorAll("[data-del-bonus]").forEach((btn) => {
    btn.addEventListener("click", async () => {
      STATE = await api(`/api/bonus/${btn.dataset.delBonus}`, { method: "DELETE" });
      renderBonus();
      toast("Entrée supprimée");
    });
  });
}

/* --- TAB 6: LEADERBOARD --- */
function renderLeaderboard() {
  const el = $("tab-leaderboard");
  if (!STATE.hitster.frozen) {
    el.innerHTML = lockedMessage("Classement Général");
    return;
  }

  const isPresent = document.body.classList.contains("present-mode");

  el.innerHTML = `
    <div class="row" style="margin-bottom:8px;">
      <div>
        <b style="font-size:15px;">🏆 Classement Général</b>
        <span class="muted small" style="margin-left:4px;">11 équipes</span>
      </div>
      <button class="btn btn-sm" id="btn-present-mode">${isPresent ? "Quitter Mode Écran" : "Mode Écran"}</button>
    </div>

    ${STATE.leaderboard.map((r) => `
      <div class="lb-row rank-${r.rank}">
        <div class="lb-rank">${r.rank}</div>
        <div class="lb-info">
          <div class="lb-name">${esc(r.name)}</div>
          <div class="lb-members">${esc(r.members.join(" · "))}</div>
          <div class="lb-breakdown">
            <span class="lb-pill">🎵 ${r.hitster}</span>
            <span class="lb-pill">🤝 ${r.points_communs}</span>
            <span class="lb-pill">⚡ ${r.kahoot}</span>
            ${r.chaise !== null ? `<span class="lb-pill">🪑 ${r.chaise}</span>` : ""}
            ${r.bonus !== 0 ? `<span class="lb-pill">🎯 ${r.bonus > 0 ? `+${r.bonus}` : r.bonus}</span>` : ""}
          </div>
        </div>
        <div class="lb-total">${r.total}</div>
      </div>
    `).join("")}
  `;

  $("btn-present-mode").addEventListener("click", () => {
    document.body.classList.toggle("present-mode");
    renderLeaderboard();
  });
}

/* --- Boot --- */
window.addEventListener("DOMContentLoaded", async () => {
  setupPinPad();

  document.querySelectorAll(".tab-btn").forEach((btn) => {
    btn.addEventListener("click", () => setTab(btn.dataset.tab));
  });

  $("btn-refresh").addEventListener("click", async () => {
    await loadState();
    toast("Synchronisé");
  });

  $("btn-logout").addEventListener("click", async () => {
    await fetch("/api/auth/logout", { method: "POST" });
    showPinScreen();
  });

  try {
    const auth = await fetch("/api/auth/status").then((r) => r.json());
    if (auth.authenticated) {
      showAppShell();
      await loadState();
    } else {
      showPinScreen();
    }
  } catch {
    showPinScreen();
  }
});
