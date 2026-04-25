/**
 * frontend/js/main.js
 * ─────────────────────────────────────────────────────────────────────────────
 * LaunchLab – core application logic
 * Handles: navigation, API calls, chart rendering, localStorage, chat, theme
 * ─────────────────────────────────────────────────────────────────────────────
 */

/* ── API base URL (adjust if running Flask on a different port) ────────────── */
const API = window.location.origin;   // same origin – Flask serves everything

/* ── App state ─────────────────────────────────────────────────────────────── */
let savedIdeas  = JSON.parse(localStorage.getItem("ll_ideas") || "[]");
let currentIdea = null;
let charts      = {};   // chart instances keyed by canvas id

/* ═══════════════════════════════════════════════════════════════════════════
   NAVIGATION
═══════════════════════════════════════════════════════════════════════════ */
function showPage(name) {
  document.querySelectorAll(".page").forEach(p => p.classList.remove("active"));
  document.querySelectorAll(".nav-links a").forEach(a => a.classList.remove("active"));
  document.getElementById("page-" + name).classList.add("active");
  document.getElementById("nav-" + name).classList.add("active");
}

/* ═══════════════════════════════════════════════════════════════════════════
   THEME TOGGLE
═══════════════════════════════════════════════════════════════════════════ */
function toggleTheme() {
  const isDark = !document.body.classList.toggle("light");
  document.getElementById("themeBtn").textContent = isDark ? "☀️" : "🌙";
  localStorage.setItem("ll_theme", isDark ? "dark" : "light");
  // Re-render charts to match new theme
  Object.values(charts).forEach(c => { if (c) c.update(); });
}

function initTheme() {
  const saved = localStorage.getItem("ll_theme");
  if (saved === "light") {
    document.body.classList.add("light");
    document.getElementById("themeBtn").textContent = "🌙";
  }
}

/* ═══════════════════════════════════════════════════════════════════════════
   TOAST
═══════════════════════════════════════════════════════════════════════════ */
function showToast(msg) {
  const t = document.getElementById("toast");
  t.textContent = msg; t.classList.add("show");
  setTimeout(() => t.classList.remove("show"), 2800);
}

/* ═══════════════════════════════════════════════════════════════════════════
   SAVED IDEAS
═══════════════════════════════════════════════════════════════════════════ */
function openSavedPanel()  { document.getElementById("savedPanel").classList.add("open"); document.getElementById("overlay").classList.add("show"); renderSaved(); }
function closeSavedPanel() { document.getElementById("savedPanel").classList.remove("open"); document.getElementById("overlay").classList.remove("show"); }

function saveCurrentIdea() {
  if (!currentIdea) { showToast("⚠️  Generate an idea first!"); return; }
  savedIdeas.unshift({ ...currentIdea, savedAt: new Date().toLocaleDateString() });
  localStorage.setItem("ll_ideas", JSON.stringify(savedIdeas));
  showToast("✅  Idea saved!");
}

function renderSaved() {
  const el = document.getElementById("savedList");
  if (!savedIdeas.length) {
    el.innerHTML = `<div class="empty-state"><div class="es-icon">💡</div>No saved ideas yet.<br>Generate &amp; save your first!</div>`;
    return;
  }
  el.innerHTML = savedIdeas.map((idea, i) => `
    <div class="saved-idea" onclick="loadSaved(${i})">
      <div class="si-name">${idea.name || "Unnamed Idea"}</div>
      <div class="si-meta">${idea.savedAt || ""}</div>
    </div>`).join("");
}

function loadSaved(i) {
  currentIdea = savedIdeas[i];
  renderGeneratorResults(currentIdea);
  closeSavedPanel();
  showPage("home");
}

/* ═══════════════════════════════════════════════════════════════════════════
   LOADER HELPERS
═══════════════════════════════════════════════════════════════════════════ */
const LOADER_MESSAGES = [
  "Scanning market opportunities…",
  "Building revenue model…",
  "Crafting MVP roadmap…",
  "Selecting tech stack…",
  "Finalising your concept…"
];

function startLoader(loaderId, btnId) {
  document.getElementById(loaderId).classList.add("show");
  document.getElementById(btnId).disabled = true;
  let i = 0;
  const lbl = document.querySelector(`#${loaderId} .loader-label`);
  if (lbl) {
    lbl.textContent = LOADER_MESSAGES[0];
    return setInterval(() => { if (lbl) lbl.textContent = LOADER_MESSAGES[++i % LOADER_MESSAGES.length]; }, 1300);
  }
  return null;
}

function stopLoader(loaderId, btnId, intervalId) {
  document.getElementById(loaderId).classList.remove("show");
  document.getElementById(btnId).disabled = false;
  if (intervalId) clearInterval(intervalId);
}

/* ═══════════════════════════════════════════════════════════════════════════
   CHART DEFAULTS
═══════════════════════════════════════════════════════════════════════════ */
function chartDefaults() {
  const light = document.body.classList.contains("light");
  return {
    gridColor:  light ? "rgba(0,0,0,0.06)"  : "rgba(255,255,255,0.07)",
    textColor:  light ? "#475569" : "#94a3b8",
    borderColor:light ? "rgba(0,0,0,0.08)"  : "rgba(255,255,255,0.1)",
  };
}

function destroyChart(id) {
  if (charts[id]) { charts[id].destroy(); charts[id] = null; }
}

/* ═══════════════════════════════════════════════════════════════════════════
   API HELPER
═══════════════════════════════════════════════════════════════════════════ */
async function apiPost(endpoint, payload) {
  const res = await fetch(API + endpoint, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload)
  });
  const json = await res.json();
  if (!json.success) throw new Error(json.error || "API error");
  return json.data;
}

/* ════════════════════════════════════════════════════════════════════════════
   PAGE 1 – GENERATOR
════════════════════════════════════════════════════════════════════════════ */
async function generateIdea() {
  const interests = document.getElementById("gen-interests").value.trim();
  const budget    = document.getElementById("gen-budget").value;
  const skills    = document.getElementById("gen-skills").value.trim();
  const market    = document.getElementById("gen-market").value;
  if (!interests || !skills) { showToast("⚠️  Fill in interests and skills first."); return; }

  document.getElementById("gen-results").classList.remove("show");
  const tid = startLoader("gen-loader", "gen-btn");
  try {
    const data = await apiPost("/api/generate", { interests, budget, skills, market });
    currentIdea = data;
    renderGeneratorResults(data);
    document.getElementById("gen-results").classList.add("show");
  } catch(e) { showToast("❌  " + e.message); }
  finally    { stopLoader("gen-loader", "gen-btn", tid); }
}

function renderGeneratorResults(d) {
  document.getElementById("res-name").textContent    = d.name      || "—";
  document.getElementById("res-tagline").textContent = d.tagline   || "";
  document.getElementById("res-desc").textContent    = d.description || "";
  document.getElementById("res-audience").textContent= d.targetAudience || "";
  document.getElementById("res-revenue").textContent = d.revenueModel   || "";
  document.getElementById("res-market-size").textContent = d.marketSize || "";
  document.getElementById("res-time").textContent    = d.timeToMarket   || "";

  // MVP Steps
  document.getElementById("res-mvp").innerHTML = (d.mvpSteps || []).map((s, i) =>
    `<div class="step"><div class="step-num">${i+1}</div><div class="step-txt">${s}</div></div>`).join("");

  // Tech Stack
  const palette = ["g","p","o","g","p","o","g","p"];
  document.getElementById("res-tech").innerHTML = (d.techStack || []).map((t, i) =>
    `<span class="tag ${palette[i % palette.length]}">${t}</span>`).join("");

  document.getElementById("gen-results").classList.add("show");
}

/* ════════════════════════════════════════════════════════════════════════════
   PAGE 2 – ANALYSIS
════════════════════════════════════════════════════════════════════════════ */
async function analyzeIdea() {
  const idea     = document.getElementById("ana-idea").value.trim();
  const industry = document.getElementById("ana-industry").value;
  const stage    = document.getElementById("ana-stage").value;
  if (!idea) { showToast("⚠️  Please describe your idea."); return; }

  document.getElementById("ana-results").classList.remove("show");
  const tid = startLoader("ana-loader", "ana-btn");
  try {
    const data = await apiPost("/api/analyze", { idea, industry, stage });
    renderAnalysisResults(data);
    document.getElementById("ana-results").classList.add("show");
  } catch(e) { showToast("❌  " + e.message); }
  finally    { stopLoader("ana-loader", "ana-btn", tid); }
}

function renderAnalysisResults(d) {
  const mkList = (id, items) => {
    document.getElementById(id).innerHTML = (items || []).map(s => `<li>${s}</li>`).join("");
  };
  mkList("ana-strengths",   d.strengths);
  mkList("ana-weaknesses",  d.weaknesses);
  mkList("ana-market",      d.marketDemand);
  mkList("ana-competitors", d.competitors);

  document.getElementById("ana-suggestions").innerHTML = (d.suggestions || []).map((s, i) =>
    `<div class="step"><div class="step-num">${i+1}</div><div class="step-txt">${s}</div></div>`).join("");

  // Overall score
  const score = d.overallScore || 65;
  document.getElementById("ana-score-num").textContent = score;
  const verdict = score >= 75 ? "Strong idea – push forward!" : score >= 50 ? "Solid potential – refine the gaps" : "Needs significant rework";
  document.getElementById("ana-verdict").textContent = verdict;
}

/* ════════════════════════════════════════════════════════════════════════════
   PAGE 3 – LOCATION RISK
════════════════════════════════════════════════════════════════════════════ */
async function analyzeLocation() {
  const idea     = document.getElementById("loc-idea").value.trim();
  const city     = document.getElementById("loc-city").value.trim();
  const industry = document.getElementById("loc-industry").value;
  const model    = document.getElementById("loc-model").value;
  if (!idea || !city) { showToast("⚠️  Enter idea and city."); return; }

  document.getElementById("loc-results").classList.remove("show");
  const tid = startLoader("loc-loader", "loc-btn");
  try {
    const data = await apiPost("/api/location", { idea, city, industry, model });
    renderLocationResults(data, city);
    document.getElementById("loc-results").classList.add("show");
  } catch(e) { showToast("❌  " + e.message); }
  finally    { stopLoader("loc-loader", "loc-btn", tid); }
}

function renderLocationResults(d, city) {
  // Risk badge
  const badge = document.getElementById("loc-risk-badge");
  badge.className = `risk-badge risk-${d.riskLevel}`;
  const icons = { Low:"✅", Medium:"⚡", High:"🔴" };
  badge.innerHTML = `${icons[d.riskLevel] || "⚡"} ${d.riskLevel} Risk`;
  document.getElementById("loc-risk-reason").textContent = d.riskReason || "";
  document.getElementById("loc-overall-score").textContent = d.overallScore || "";

  // City stats
  const cs = d.cityStats || {};
  document.getElementById("cs-pop").textContent     = cs.population   || "—";
  document.getElementById("cs-gdp").textContent     = cs.gdpPerCapita || "—";
  document.getElementById("cs-inet").textContent    = cs.internetPen  || "—";
  document.getElementById("cs-sidx").textContent    = cs.startupIndex || "—";

  // Metric bars
  const scores = d.scores || {};
  document.getElementById("loc-metrics").innerHTML = Object.entries(scores).map(([k, v]) => {
    const label = k.replace(/([A-Z])/g, " $1").trim();
    const pct   = Math.min(100, Math.max(0, v));
    const color = pct >= 70 ? "linear-gradient(90deg,var(--purple),var(--accent))"
                : pct >= 40 ? "linear-gradient(90deg,#f59e0b,#fbbf24)"
                : "linear-gradient(90deg,#ef4444,#f87171)";
    return `<div class="metric-row">
      <div class="metric-lbl">${label}</div>
      <div class="prog-bar"><div class="prog-fill" style="width:${pct}%;background:${color}"></div></div>
      <div class="metric-val">${v}</div>
    </div>`;
  }).join("");

  // Charts
  renderLocationCharts(scores, d.competitors || [], city);
}

function renderLocationCharts(scores, competitors, city) {
  const cd = chartDefaults();

  // Radar
  destroyChart("locRadar");
  const rCtx = document.getElementById("locRadar").getContext("2d");
  charts["locRadar"] = new Chart(rCtx, {
    type: "radar",
    data: {
      labels: Object.keys(scores).map(k => k.replace(/([A-Z])/g," $1").trim()),
      datasets: [{
        label: city,
        data: Object.values(scores),
        backgroundColor: "rgba(0,229,180,0.15)",
        borderColor: "#00e5b4",
        pointBackgroundColor: "#00e5b4",
        pointRadius: 4
      }]
    },
    options: {
      scales: { r: { min:0, max:100,
        grid: { color: cd.gridColor },
        ticks: { display:false },
        angleLines: { color: cd.gridColor },
        pointLabels: { color: cd.textColor, font:{ size:11 } }
      }},
      plugins: { legend: { display:false } }
    }
  });

  // Bar – competitor landscape
  destroyChart("locBar");
  const bCtx = document.getElementById("locBar").getContext("2d");
  charts["locBar"] = new Chart(bCtx, {
    type: "bar",
    data: {
      labels: (competitors || []).map(c => c.name),
      datasets: [{
        label: "Market Position",
        data:  (competitors || []).map(c => c.score),
        backgroundColor: ["rgba(0,229,180,0.7)","rgba(248,113,113,0.55)","rgba(124,92,252,0.55)","rgba(251,191,36,0.55)"],
        borderRadius: 6
      }]
    },
    options: {
      scales: {
        x: { grid:{ color: cd.gridColor }, ticks:{ color: cd.textColor } },
        y: { min:0, max:100, grid:{ color: cd.gridColor }, ticks:{ color: cd.textColor } }
      },
      plugins: { legend:{ display:false } }
    }
  });
}

/* ════════════════════════════════════════════════════════════════════════════
   PAGE 4 – SUCCESS PREDICTION
════════════════════════════════════════════════════════════════════════════ */
async function predictSuccess() {
  const get = id => parseFloat(document.getElementById(id).value) || 5;
  const payload = {
    idea:               document.getElementById("pred-idea").value.trim(),
    problem_clarity:    get("pred-problem"),
    product_uniqueness: get("pred-unique"),
    market_size:        get("pred-market"),
    team_experience:    get("pred-team"),
    funding_access:     get("pred-funding"),
    competition_level:  get("pred-comp"),
    execution_speed:    get("pred-exec"),
    customer_traction:  get("pred-traction"),
  };

  document.getElementById("pred-results").classList.remove("show");
  const tid = startLoader("pred-loader", "pred-btn");
  try {
    const data = await apiPost("/api/predict", payload);
    renderPredictionResults(data, payload);
    document.getElementById("pred-results").classList.add("show");
  } catch(e) { showToast("❌  " + e.message); }
  finally    { stopLoader("pred-loader", "pred-btn", tid); }
}

function renderPredictionResults(d, input) {
  const prob = d.successProb;

  // Big score number
  document.getElementById("pred-score").textContent   = prob + "%";
  document.getElementById("pred-verdict").textContent = d.verdict || "";

  // Animate score circle
  const circumference = 314;
  const offset = circumference - (circumference * prob / 100);
  const fill = document.getElementById("scoreFill");
  if (fill) setTimeout(() => fill.style.strokeDashoffset = offset, 100);

  // Dimension bars
  const featureLabels = {
    problem_clarity:"Problem Clarity", product_uniqueness:"Uniqueness",
    market_size:"Market Size", team_experience:"Team Experience",
    funding_access:"Funding Access", competition_level:"Competition (inv.)",
    execution_speed:"Execution Speed", customer_traction:"Customer Traction"
  };
  const features = d.features || {};
  document.getElementById("pred-metrics").innerHTML = Object.entries(featureLabels).map(([k, label]) => {
    const raw = features[k] || 5;
    // For competition, invert for display
    const displayPct = k === "competition_level" ? (10 - raw) * 10 : raw * 10;
    return `<div class="metric-row">
      <div class="metric-lbl">${label}</div>
      <div class="prog-bar"><div class="prog-fill" style="width:${displayPct}%"></div></div>
      <div class="metric-val">${raw}/10</div>
    </div>`;
  }).join("");

  // Risks
  document.getElementById("pred-risks").innerHTML = (d.risks || []).map(r =>
    `<div style="padding:6px 0;border-bottom:1px solid var(--border);font-size:13px;color:var(--text2)">${r}</div>`
  ).join("");

  // Commentary
  document.getElementById("pred-commentary").textContent = d.commentary || "—";

  // Charts
  renderPredictionCharts(d, features);
}

function renderPredictionCharts(d, features) {
  const cd = chartDefaults();
  const feats = features || {};

  // Radar
  destroyChart("predRadar");
  const rCtx = document.getElementById("predRadar").getContext("2d");
  charts["predRadar"] = new Chart(rCtx, {
    type: "radar",
    data: {
      labels: ["Problem", "Uniqueness", "Market", "Team", "Funding", "Comp.Resist.", "Execution", "Traction"],
      datasets: [
        {
          label: "Your Startup",
          data: [
            feats.problem_clarity, feats.product_uniqueness, feats.market_size,
            feats.team_experience, feats.funding_access, 10 - feats.competition_level,
            feats.execution_speed, feats.customer_traction
          ],
          backgroundColor: "rgba(124,92,252,0.2)",
          borderColor: "#7c5cfc", pointBackgroundColor: "#7c5cfc", pointRadius: 4
        },
        {
          label: "Benchmark (7)",
          data: [7,7,7,7,7,7,7,7],
          backgroundColor: "rgba(0,229,180,0.06)",
          borderColor: "rgba(0,229,180,0.4)",
          borderDash: [4,4], pointRadius: 0
        }
      ]
    },
    options: {
      scales: { r: { min:0, max:10,
        grid: { color: cd.gridColor },
        ticks: { display: false },
        angleLines: { color: cd.gridColor },
        pointLabels: { color: cd.textColor, font:{ size:10 } }
      }},
      plugins: { legend: { labels: { color: cd.textColor, boxWidth:10, font:{size:11} } } }
    }
  });

  // Growth line
  const gp = d.growthProjection || {};
  destroyChart("predLine");
  const lCtx = document.getElementById("predLine").getContext("2d");
  charts["predLine"] = new Chart(lCtx, {
    type: "line",
    data: {
      labels: gp.labels || ["Now","Yr1","Yr2","Yr3","Yr4","Yr5"],
      datasets: [
        { label:"Optimistic",   data: gp.optimistic   || [], borderColor:"#00e5b4", backgroundColor:"rgba(0,229,180,0.07)",   fill:true, tension:0.4, pointRadius:3 },
        { label:"Base Case",    data: gp.base         || [], borderColor:"#7c5cfc", backgroundColor:"rgba(124,92,252,0.1)",  fill:true, tension:0.4, pointRadius:3 },
        { label:"Conservative", data: gp.conservative || [], borderColor:"#ff6b35", backgroundColor:"rgba(255,107,53,0.07)", fill:true, tension:0.4, pointRadius:3, borderDash:[4,4] }
      ]
    },
    options: {
      scales: {
        x: { grid:{ color: cd.gridColor }, ticks:{ color: cd.textColor } },
        y: { grid:{ color: cd.gridColor }, ticks:{ color: cd.textColor, callback: v => "$"+(v/1000).toFixed(0)+"k" } }
      },
      plugins: { legend:{ labels:{ color: cd.textColor, boxWidth:10, font:{size:11} } } }
    }
  });
}

/* ════════════════════════════════════════════════════════════════════════════
   CHAT ASSISTANT
════════════════════════════════════════════════════════════════════════════ */
function toggleChat() { document.getElementById("chatWindow").classList.toggle("open"); }

async function sendChat() {
  const input = document.getElementById("chatInput");
  const msg   = input.value.trim();
  if (!msg) return;
  input.value = "";
  appendMsg("user", msg);
  const thinkEl = appendMsg("bot", "…");

  try {
    const data = await apiPost("/api/chat", { message: msg });
    thinkEl.querySelector(".msg-bubble").textContent = data.reply || "—";
  } catch(e) {
    thinkEl.querySelector(".msg-bubble").textContent = "Oops! Something went wrong.";
  }
  document.getElementById("chatMsgs").scrollTop = 9999;
}

function appendMsg(role, text) {
  const wrap = document.getElementById("chatMsgs");
  const div  = document.createElement("div");
  div.className = `msg ${role}`;
  div.innerHTML = `<div class="msg-bubble">${text}</div>`;
  wrap.appendChild(div);
  wrap.scrollTop = 9999;
  return div;
}

/* ── Enter key for chat ─────────────────────────────────────────────────── */
document.addEventListener("DOMContentLoaded", () => {
  initTheme();
  Chart.defaults.font.family = "'DM Sans', sans-serif";

  document.getElementById("chatInput")?.addEventListener("keydown", e => {
    if (e.key === "Enter") sendChat();
  });
});
