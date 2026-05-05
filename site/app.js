const map = L.map("map", {
  worldCopyJump: true,
}).setView([15, 0], 2);

L.tileLayer("https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png", {
  maxZoom: 8,
  attribution: "&copy; OpenStreetMap contributors",
}).addTo(map);

const statusEl = document.getElementById("status");
const buttons = Array.from(document.querySelectorAll(".mode-btn"));

let allCells = [];
let layerGroup = L.layerGroup().addTo(map);
let activeMode = "sampling_count";

function formatValue(mode, value) {
  if (value === null || value === undefined) {
    return "n/a";
  }
  if (mode === "avg_gc") {
    return value.toFixed(3);
  }
  return String(value);
}

function metricValue(cell, mode) {
  return cell[mode];
}

function modeLabel(mode) {
  if (mode === "sampling_count") return "Sampling";
  if (mode === "gbif_count") return "GBIF";
  return "Avg GC";
}

function heatColor(value, min, max, mode) {
  if (value === null || value === undefined) {
    return "#dcdcdc";
  }

  // Normalize values onto [0,1] so all modes share one color algorithm.
  const range = Math.max(max - min, 1e-9);
  const t = Math.max(0, Math.min(1, (value - min) / range));

  // Blue-green gradient for counts, amber-to-red for GC.
  if (mode === "avg_gc") {
    const r = Math.round(240 - t * 70);
    const g = Math.round(210 - t * 130);
    const b = Math.round(130 - t * 90);
    return `rgb(${r}, ${g}, ${b})`;
  }

  const r = Math.round(225 - t * 150);
  const g = Math.round(244 - t * 95);
  const b = Math.round(235 - t * 120);
  return `rgb(${r}, ${g}, ${b})`;
}

function clearLayer() {
  layerGroup.clearLayers();
}

function render(mode) {
  activeMode = mode;
  clearLayer();

  const populated = allCells.filter((cell) => {
    if (mode === "avg_gc") {
      return cell.avg_gc !== null;
    }
    return (cell.sampling_count || 0) > 0 || (cell.gbif_count || 0) > 0;
  });

  if (populated.length === 0) {
    statusEl.textContent = `No populated cells for ${modeLabel(mode)}.`;
    return;
  }

  const values = populated
    .map((cell) => metricValue(cell, mode))
    .filter((value) => value !== null && value !== undefined);

  const min = Math.min(...values);
  const max = Math.max(...values);

  for (const cell of populated) {
    const value = metricValue(cell, mode);
    const color = heatColor(value, min, max, mode);

    const rect = L.rectangle(
      [
        [cell.lat_min, cell.lon_min],
        [cell.lat_max, cell.lon_max],
      ],
      {
        color: "#3f4b3b",
        weight: 0.2,
        fillColor: color,
        fillOpacity: 0.72,
      },
    );

    rect.bindTooltip(
      `Cell ${cell.id}<br>` +
        `sampling_count: ${cell.sampling_count}<br>` +
        `gbif_count: ${cell.gbif_count}<br>` +
        `avg_gc: ${formatValue("avg_gc", cell.avg_gc)}`,
    );

    rect.addTo(layerGroup);
  }

  statusEl.textContent = `Showing ${populated.length} populated cells | mode: ${modeLabel(mode)} | min=${formatValue(mode, min)} max=${formatValue(mode, max)}`;
}

function setActiveButton(mode) {
  for (const btn of buttons) {
    const isActive = btn.dataset.mode === mode;
    btn.classList.toggle("active", isActive);
  }
}

for (const btn of buttons) {
  btn.addEventListener("click", () => {
    const mode = btn.dataset.mode;
    setActiveButton(mode);
    render(mode);
  });
}

async function init() {
  try {
    const response = await fetch("assets/cells.json");
    if (!response.ok) {
      throw new Error(`Failed to load cells: HTTP ${response.status}`);
    }

    allCells = await response.json();
    render(activeMode);
  } catch (err) {
    statusEl.textContent = `Error: ${err.message}`;
    console.error(err);
  }
}

init();
