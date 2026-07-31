const els = {
  clock: document.querySelector("#clock"),
  date: document.querySelector("#date"),
  arrivals: document.querySelector("#arrival-list"),
  boardStatus: document.querySelector("#board-status"),
  todayTotal: document.querySelector("#today-total"),
  todayYoutube: document.querySelector("#today-youtube"),
  todayTwitter: document.querySelector("#today-twitter"),
  weekTotal: document.querySelector("#week-total"),
  weekBars: document.querySelector("#week-bars"),
  focusStatus: document.querySelector("#focus-status"),
  focusNote: document.querySelector("#focus-note"),
};

const BOARD_REFRESH_MS = 30000;
const BOARD_REQUEST_TIMEOUT_MS = 15000;
let boardRefreshTimer;

function updateClock() {
  const now = new Date();
  els.clock.textContent = new Intl.DateTimeFormat("en-US", {
    hour: "numeric",
    minute: "2-digit",
  }).format(now);
  els.date.textContent = new Intl.DateTimeFormat("en-US", {
    weekday: "long",
    month: "short",
    day: "numeric",
  }).format(now);
}

function escapeHtml(value) {
  const node = document.createElement("span");
  node.textContent = String(value);
  return node.innerHTML;
}

function formatDeparture(iso) {
  return new Intl.DateTimeFormat("en-US", {
    hour: "numeric",
    minute: "2-digit",
  }).format(new Date(iso));
}

function renderArrivals(payload) {
  const rows = payload.departures || [];
  if (!rows.length) {
    els.arrivals.innerHTML =
      '<div class="empty-state">No scheduled buses in the next three hours.</div>';
    return;
  }
  els.arrivals.innerHTML = rows
    .map((row) => {
      const due = row.minutes_until <= 1;
      return `
        <article class="arrival-row">
          <div class="route">${escapeHtml(row.route)}</div>
          <div class="destination">
            <strong>${escapeHtml(row.destination)}</strong>
            <span>${formatDeparture(row.departure)} · scheduled</span>
          </div>
          <div class="minutes">
            <strong>${due ? "DUE" : escapeHtml(row.minutes_until)}</strong>
            <span>${due ? "now" : "minutes"}</span>
          </div>
        </article>`;
    })
    .join("");
}

function renderFocus(focus) {
  if (!focus || !focus.available) {
    els.todayTotal.textContent = "–";
    els.todayYoutube.textContent = "–";
    els.todayTwitter.textContent = "–";
    els.weekTotal.textContent = "–";
    els.weekBars.innerHTML = "";
    els.focusStatus.className = "status-dot";
    els.focusNote.textContent =
      focus?.reason || "The focus report is not available yet.";
    return;
  }

  const today = focus.today.attempts;
  const period = focus.last_7_days;
  els.todayTotal.textContent = today.total;
  els.todayYoutube.textContent = today.youtube;
  els.todayTwitter.textContent = today.twitter;
  els.weekTotal.textContent = period.attempts.total;
  els.focusStatus.className = `status-dot ${focus.stale ? "stale" : "good"}`;
  els.focusStatus.title = focus.stale ? "Focus report is stale" : "Focus report is current";

  const daily = period.daily || [];
  const maximum = Math.max(1, ...daily.map((day) => day.attempts.total));
  els.weekBars.innerHTML = daily
    .map((day) => {
      const date = new Date(`${day.date}T12:00:00`);
      const label = new Intl.DateTimeFormat("en-US", { weekday: "narrow" }).format(date);
      const height = Math.max(3, Math.round((day.attempts.total / maximum) * 100));
      return `
        <div class="day-bar" title="${day.date}: ${day.attempts.total} attempts">
          <i style="height:${height}%"></i>
          <span>${label}</span>
        </div>`;
    })
    .join("");
  const windowMinutes = focus.method?.quiet_window_minutes || 10;
  els.focusNote.textContent =
    `Blocked DNS activity grouped into ${windowMinutes}-minute windows. ` +
    (focus.stale ? "The latest report is delayed." : "Report is current.");
}

async function refreshBoard() {
  window.clearTimeout(boardRefreshTimer);
  const controller = new AbortController();
  const requestTimeout = window.setTimeout(
    () => controller.abort(),
    BOARD_REQUEST_TIMEOUT_MS,
  );

  try {
    const response = await fetch("/api/board", {
      cache: "no-store",
      signal: controller.signal,
    });
    const payload = await response.json();
    if (!response.ok) {
      throw new Error(payload.error || "Busby data is unavailable");
    }
    renderArrivals(payload);
    renderFocus(payload.focus);
    const updated = new Date(payload.as_of);
    els.boardStatus.className = payload.warning ? "error" : "";
    els.boardStatus.textContent = payload.warning
      ? payload.warning
      : `Updated ${new Intl.DateTimeFormat("en-US", {
          hour: "numeric",
          minute: "2-digit",
          second: "2-digit",
        }).format(updated)} · scheduled GTFS`;
  } catch (error) {
    const message =
      error.name === "AbortError"
        ? "The arrival update timed out."
        : error.message;
    els.arrivals.innerHTML =
      `<div class="empty-state error">${escapeHtml(message)}</div>`;
    els.boardStatus.className = "error";
    els.boardStatus.textContent = "Busby is trying to reconnect…";
  } finally {
    window.clearTimeout(requestTimeout);
    boardRefreshTimer = window.setTimeout(refreshBoard, BOARD_REFRESH_MS);
  }
}

updateClock();
refreshBoard();
setInterval(updateClock, 1000);
