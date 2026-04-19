"use strict";

const REFRESH_INTERVAL = 2 * 60 * 1000; // 2 minutes

let currentCity = "all";
let refreshTimer = null;

// ── City filter ──────────────────────────────────────────────
document.getElementById("cityFilters").addEventListener("click", (e) => {
  const btn = e.target.closest(".filter-btn");
  if (!btn) return;
  document.querySelectorAll(".filter-btn").forEach((b) => b.classList.remove("active"));
  btn.classList.add("active");
  currentCity = btn.dataset.city;
  loadOpportunities();
});

// ── Load opportunities ────────────────────────────────────────
async function loadOpportunities() {
  try {
    const res = await fetch(`/api/opportunities?city=${encodeURIComponent(currentCity)}&limit=100`);
    const data = await res.json();
    renderGrid(data.opportunities || []);
    updateLastUpdated();
  } catch (err) {
    console.error("Failed to load opportunities:", err);
    showToast("Could not load opportunities. Retrying soon…");
  }
}

async function loadStats() {
  try {
    const res = await fetch("/api/stats");
    const stats = await res.json();
    renderStats(stats);
  } catch (err) {
    console.error("Failed to load stats:", err);
  }
}

// ── Render ────────────────────────────────────────────────────
function renderGrid(items) {
  const grid = document.getElementById("grid");
  const empty = document.getElementById("emptyState");
  const countBar = document.getElementById("countBar");

  if (!items.length) {
    grid.innerHTML = "";
    empty.style.display = "block";
    countBar.textContent = "";
    return;
  }

  empty.style.display = "none";
  const cityLabel = currentCity === "all" ? "all cities" : currentCity;
  countBar.textContent = `${items.length} opportunit${items.length !== 1 ? "ies" : "y"} in ${cityLabel}`;

  grid.innerHTML = items.map(renderCard).join("");
}

function renderCard(item) {
  const cityClass = `city-${item.city.replace(/\s+/g, "-")}`;
  const cityExists = ["Bangalore","Chennai","Hyderabad","Kochi","Kerala","Pune"].includes(item.city);
  const badgeClass = cityExists ? `city-${item.city}` : "city-default";

  const avatarChar = (item.username || "?")[0].toUpperCase();
  const timeStr = formatTime(item.timestamp || item.scraped_at);
  const relevancePct = Math.round((item.relevance_score || 0) * 100);
  const contentHtml = escapeHtml(item.content);
  const tweetLink = item.url
    ? `<a class="card-link" href="${escapeHtml(item.url)}" target="_blank" rel="noopener">View tweet ↗</a>`
    : "";

  return `
    <div class="card">
      <div class="card-header">
        <div class="card-user">
          <div class="avatar">${avatarChar}</div>
          <span class="username">@${escapeHtml(item.username)}</span>
        </div>
        <span class="city-badge ${badgeClass}">${escapeHtml(item.city)}</span>
      </div>
      <div class="card-content">${contentHtml}</div>
      <div class="card-footer">
        <span class="card-time">${timeStr}</span>
        <div class="relevance-bar">
          <span class="relevance-label">Relevance</span>
          <div class="relevance-track">
            <div class="relevance-fill" style="width:${relevancePct}%"></div>
          </div>
        </div>
        ${tweetLink}
      </div>
    </div>
  `;
}

function renderStats(stats) {
  const chips = document.getElementById("statsChips");
  if (!stats.total) { chips.innerHTML = ""; return; }
  chips.innerHTML = `<span class="stat-chip">Total: ${stats.total}</span>`;
}

// ── Manual scrape ─────────────────────────────────────────────
async function triggerScrape() {
  const btn = document.getElementById("scrapeBtn");
  btn.disabled = true;
  btn.textContent = "Scraping…";
  showToast("Scraping Twitter for new builder launches…");
  try {
    await fetch("/api/scrape", { method: "POST" });
    showToast("Scrape started! Results will appear shortly.");
    setTimeout(() => {
      loadOpportunities();
      loadStats();
    }, 8000);
  } catch (err) {
    showToast("Scrape request failed. Try again.");
  } finally {
    setTimeout(() => {
      btn.disabled = false;
      btn.textContent = "↻ Scrape Now";
    }, 10000);
  }
}

// Make triggerScrape globally accessible (called from HTML onclick)
window.triggerScrape = triggerScrape;

// ── Helpers ───────────────────────────────────────────────────
function updateLastUpdated() {
  const el = document.getElementById("lastUpdated");
  el.textContent = `Updated ${new Date().toLocaleTimeString()}`;
}

function formatTime(ts) {
  if (!ts) return "";
  try {
    const d = new Date(ts);
    if (isNaN(d)) return ts;
    const now = new Date();
    const diff = Math.floor((now - d) / 1000);
    if (diff < 60) return "just now";
    if (diff < 3600) return `${Math.floor(diff / 60)}m ago`;
    if (diff < 86400) return `${Math.floor(diff / 3600)}h ago`;
    return d.toLocaleDateString("en-IN", { day: "numeric", month: "short" });
  } catch {
    return ts;
  }
}

function escapeHtml(str) {
  if (!str) return "";
  return String(str)
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;");
}

function showToast(msg) {
  const toast = document.getElementById("toast");
  toast.textContent = msg;
  toast.classList.add("show");
  setTimeout(() => toast.classList.remove("show"), 3500);
}

// ── Auto-refresh ──────────────────────────────────────────────
function startAutoRefresh() {
  clearInterval(refreshTimer);
  refreshTimer = setInterval(() => {
    loadOpportunities();
    loadStats();
  }, REFRESH_INTERVAL);
}

// ── Init ──────────────────────────────────────────────────────
loadOpportunities();
loadStats();
startAutoRefresh();
