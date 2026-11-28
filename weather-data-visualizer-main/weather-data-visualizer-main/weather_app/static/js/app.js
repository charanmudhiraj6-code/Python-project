const $ = (selector) => document.querySelector(selector);
const dashboardState = { period: "30d", search: "", condition: "", records: [], page: 0 };
let searchTimer;

function escapeHtml(value) {
  return String(value).replace(/[&<>"']/g, (character) => ({
    "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;",
  })[character]);
}

function formatNumber(value, digits = 1) {
  return value == null ? "—" : Number(value).toLocaleString(undefined, {
    maximumFractionDigits: digits,
    minimumFractionDigits: Number.isInteger(Number(value)) ? 0 : 1,
  });
}

function queryString() {
  const params = new URLSearchParams({ period: dashboardState.period });
  if (dashboardState.search) params.set("search", dashboardState.search);
  if (dashboardState.condition) params.set("condition", dashboardState.condition);
  return params.toString();
}

function setBusy(isBusy) {
  document.body.classList.toggle("is-loading", isBusy);
}

function showError(message) {
  const box = $("#app-error");
  box.textContent = message;
  box.hidden = !message;
}

function renderMetrics(summary) {
  $("#average-temp").textContent = formatNumber(summary.average_temperature_c);
  $("#total-rain").textContent = formatNumber(summary.total_rainfall_mm);
  $("#record-count").textContent = formatNumber(summary.record_count, 0);
  $("#average-humidity").textContent = formatNumber(summary.average_humidity_pct);
  $("#temp-trend").textContent = `${summary.temperature_trend || "No"} trend`;
  $("#rainy-days").textContent = `${summary.rainy_days} rainy days`;
}

function conditionClass(condition) {
  const classes = {
    clear: "clear", cloudy: "cloudy", rain: "rain", storm: "storm",
    snow: "snow", fog: "fog", windy: "windy",
  };
  return classes[String(condition).toLowerCase()] || "cloudy";
}

function renderRows(records) {
  const body = $("#records-body");
  const pageSize = 10;
  const pageCount = Math.ceil(records.length / pageSize);
  dashboardState.page = Math.min(dashboardState.page, Math.max(pageCount - 1, 0));
  if (!records.length) {
    body.innerHTML = '<tr><td class="empty-state" colspan="6">No weather records match these filters. Add a record or adjust your search.</td></tr>';
  } else {
    const start = dashboardState.page * pageSize;
    body.innerHTML = records.slice(start, start + pageSize).map((record) => `
      <tr>
        <td class="date-cell">${escapeHtml(record.date)}</td>
        <td><span class="location-dot"></span>${escapeHtml(record.city)}</td>
        <td class="temperature-cell">${formatNumber(record.temperature_c)}°</td>
        <td>${formatNumber(record.rainfall_mm)} <span class="muted-unit">mm</span></td>
        <td>${escapeHtml(record.humidity_pct)}<span class="muted-unit">%</span></td>
        <td><span class="condition-pill ${conditionClass(record.condition)}"><span></span>${escapeHtml(record.condition)}</span></td>
      </tr>`).join("");
  }
  $("#table-pagination").hidden = pageCount <= 1;
  $("#page-status").textContent = `Page ${dashboardState.page + 1} of ${pageCount}`;
  $("#previous-page").disabled = dashboardState.page === 0;
  $("#next-page").disabled = dashboardState.page >= pageCount - 1;
  $("#table-count").textContent = records.length
    ? `Showing ${dashboardState.page * pageSize + 1}–${Math.min((dashboardState.page + 1) * pageSize, records.length)} of ${records.length} ${records.length === 1 ? "record" : "records"}`
    : "No records found";
}

function renderAlerts(warnings) {
  const list = $("#alerts-list");
  $("#alert-count").textContent = warnings.length;
  if (!warnings.length) {
    list.innerHTML = '<div class="no-alerts"><span>✓</span><strong>All clear</strong><small>No weather thresholds were breached in this period.</small></div>';
    return;
  }
  list.innerHTML = warnings.slice(0, 4).map((warning) => `
    <article class="alert-item">
      <span class="alert-mark">${warning.kind === "Heavy rainfall" ? "↘" : warning.kind === "High humidity" ? "◌" : "!"}</span>
      <span class="alert-copy"><strong>${escapeHtml(warning.kind)}</strong><small>${escapeHtml(warning.city)} · ${escapeHtml(warning.date)}</small><small>${escapeHtml(warning.detail)}</small></span>
    </article>`).join("");
  if (warnings.length > 4) {
    list.insertAdjacentHTML("beforeend", `<div class="more-alerts">+ ${warnings.length - 4} more weather alerts</div>`);
  }
}

function refreshCharts() {
  const suffix = `?${queryString()}&v=${Date.now()}`;
  $("#temperature-chart").src = `/api/charts/temperature.png${suffix}`;
  $("#rainfall-chart").src = `/api/charts/rainfall.png${suffix}`;
}

async function loadDashboard() {
  showError("");
  setBusy(true);
  try {
    const response = await fetch(`/api/dashboard?${queryString()}`);
    const payload = await response.json();
    if (!response.ok) throw new Error(payload.error || "Could not load weather data.");
    dashboardState.records = payload.records;
    renderMetrics(payload.summary);
    renderRows(payload.records);
    renderAlerts(payload.summary.warnings);
    refreshCharts();
    $("#storage-notice").textContent = payload.warnings.length
      ? payload.warnings.join(" ")
      : "";
    $("#storage-notice").hidden = !payload.warnings.length;
    document.querySelectorAll(".export-option").forEach((link) => {
      link.href = `${link.pathname}?${queryString()}`;
    });
  } catch (error) {
    showError(error.message);
  } finally {
    setBusy(false);
  }
}

function openDialog() {
  const form = $("#record-form");
  form.reset();
  form.elements.date.value = new Date().toISOString().slice(0, 10);
  $("#form-errors").hidden = true;
  $("#record-dialog").showModal();
  form.elements.city.focus();
}

function closeDialog() {
  $("#record-dialog").close();
}

async function submitRecord(event) {
  event.preventDefault();
  const form = event.currentTarget;
  const data = Object.fromEntries(new FormData(form).entries());
  const errors = [];
  const fieldLabels = {
    date: "Date",
    city: "City",
    temperature_c: "Temperature",
    rainfall_mm: "Rainfall",
    humidity_pct: "Humidity",
    wind_speed_kmh: "Wind speed",
    condition: "Condition",
  };
  for (const field of form.querySelectorAll("[required]")) {
    const label = fieldLabels[field.name] || field.name;
    if (!field.value.trim()) errors.push(`${label} is required.`);
    else if (!field.checkValidity()) errors.push(`${label} must be a valid value.`);
  }
  const errorBox = $("#form-errors");
  if (errors.length) {
    errorBox.textContent = errors.join(" ");
    errorBox.hidden = false;
    return;
  }
  const button = $("#save-record");
  button.disabled = true;
  try {
    const response = await fetch("/api/records", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(data),
    });
    const payload = await response.json();
    if (!response.ok) throw new Error([payload.error, ...(payload.details || [])].filter(Boolean).join(" "));
    closeDialog();
    await loadDashboard();
  } catch (error) {
    errorBox.textContent = error.message;
    errorBox.hidden = false;
  } finally {
    button.disabled = false;
  }
}

async function importCsv(event) {
  event.preventDefault();
  const file = $("#csv-file").files[0];
  if (!file) return;
  const button = $("#import-button");
  const result = $("#import-result");
  button.disabled = true;
  result.hidden = true;
  const form = new FormData();
  form.append("file", file);
  try {
    const response = await fetch("/api/import", { method: "POST", body: form });
    const payload = await response.json();
    if (!response.ok) throw new Error(payload.error || "Could not import this file.");
    const rowErrors = payload.errors.map((error) =>
      `<li>Row ${escapeHtml(error.row)}: ${escapeHtml(error.errors.join("; "))}</li>`).join("");
    result.innerHTML = `<strong>${payload.imported} valid record${payload.imported === 1 ? "" : "s"} imported.</strong>${rowErrors ? `<details open><summary>${payload.errors.length} row${payload.errors.length === 1 ? "" : "s"} need attention</summary><ul>${rowErrors}</ul></details>` : "<span>Every row passed validation.</span>"}`;
    result.classList.toggle("has-errors", payload.errors.length > 0);
    result.hidden = false;
    $("#csv-file").value = "";
    await loadDashboard();
  } catch (error) {
    result.textContent = error.message;
    result.classList.add("has-errors");
    result.hidden = false;
  } finally {
    button.disabled = false;
  }
}

document.addEventListener("DOMContentLoaded", () => {
  $("#today-label").textContent = new Intl.DateTimeFormat(undefined, {
    weekday: "short", month: "short", day: "numeric",
  }).format(new Date());
  $("#period-select").addEventListener("change", (event) => {
    dashboardState.period = event.target.value;
    dashboardState.page = 0;
    loadDashboard();
  });
  $("#record-search").addEventListener("input", (event) => {
    window.clearTimeout(searchTimer);
    dashboardState.search = event.target.value;
    dashboardState.page = 0;
    searchTimer = window.setTimeout(loadDashboard, 220);
  });
  $("#condition-filter").addEventListener("change", (event) => {
    dashboardState.condition = event.target.value;
    dashboardState.page = 0;
    loadDashboard();
  });
  $("#previous-page").addEventListener("click", () => {
    if (dashboardState.page > 0) {
      dashboardState.page -= 1;
      renderRows(dashboardState.records);
    }
  });
  $("#next-page").addEventListener("click", () => {
    if ((dashboardState.page + 1) * 10 < dashboardState.records.length) {
      dashboardState.page += 1;
      renderRows(dashboardState.records);
    }
  });
  $("#add-record-top").addEventListener("click", openDialog);
  $("#close-dialog").addEventListener("click", closeDialog);
  $("#cancel-dialog").addEventListener("click", closeDialog);
  $("#record-form").addEventListener("submit", submitRecord);
  $("#import-form").addEventListener("submit", importCsv);
  $("#export-quick").addEventListener("click", () => {
    window.location.href = `/api/export/md?${queryString()}`;
  });
  $("#mobile-menu").addEventListener("click", () => $("#sidebar").classList.toggle("mobile-open"));
  document.querySelectorAll(".nav-link").forEach((link) => {
    link.addEventListener("click", () => {
      document.querySelectorAll(".nav-link").forEach((item) => item.classList.remove("active"));
      link.classList.add("active");
      $("#sidebar").classList.remove("mobile-open");
    });
  });
  loadDashboard();
});
