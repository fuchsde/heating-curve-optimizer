class HeatingCurveCard extends HTMLElement {
  setConfig(config) {
    if (!config.x_entity || !config.y_entity) {
      throw new Error("x_entity and y_entity are required");
    }
    this._config = {
      title: config.title || "Heating Curve (Supply vs Outside)",
      x_entity: config.x_entity,
      y_entity: config.y_entity,
      x_label: config.x_label || "Outside Temperature (°C)",
      y_label: config.y_label || "Supply Temperature (°C)",
      slope_entity: config.slope_entity || null,
      offset_entity: config.offset_entity || null,
      base_temp: config.base_temp != null ? Number(config.base_temp) : 21,
      reverse_x: config.reverse_x !== false,
      default_range: config.default_range != null ? String(config.default_range) : "14d",
    };
    this._selectedRange = this._config.default_range;
    this._lastFetch = 0;
  }

  getCardSize() {
    return 5;
  }

  static getStubConfig() {
    return {
      title: "Heating Curve (Supply vs Outside)",
      x_entity: "sensor.outside_temperature",
      y_entity: "sensor.supply_temperature",
      default_range: "14d",
    };
  }

  set hass(hass) {
    this._hass = hass;
    if (!this._card) {
      this._buildCard();
    }

    const slope = this._readNum(this._config.slope_entity);
    const offset = this._readNum(this._config.offset_entity);
    const paramsChanged = slope !== this._lastSlope || offset !== this._lastOffset;

    const now = Date.now();
    if (!this._lastFetch || now - this._lastFetch > 300000) {
      this._lastFetch = now;
      this._fetchAndRender();
    } else if (paramsChanged && this._lastPts) {
      this._render(this._lastPts, this._lastRangeLabel);
    }
  }

  _readNum(entityId) {
    if (!entityId || !this._hass?.states?.[entityId]) return null;
    const v = parseFloat(this._hass.states[entityId].state);
    return Number.isFinite(v) ? v : null;
  }

  _buildCard() {
    this._card = document.createElement("ha-card");
    this._card.style.padding = "16px";

    const header = document.createElement("div");
    header.style.cssText =
      "display:flex;justify-content:space-between;align-items:center;margin-bottom:10px;gap:8px;flex-wrap:wrap;";

    const titleEl = document.createElement("div");
    titleEl.textContent = this._config.title;
    titleEl.style.cssText = "font-size:16px;font-weight:500;";
    header.appendChild(titleEl);

    const btnGroup = document.createElement("div");
    btnGroup.style.cssText = "display:flex;gap:4px;";
    this._buttons = {};
    for (const r of ["24h", "7d", "14d", "30d"]) {
      const btn = document.createElement("button");
      btn.textContent = r;
      btn.style.cssText =
        "border:1px solid var(--divider-color,#444);background:transparent;color:var(--primary-text-color);border-radius:6px;padding:3px 8px;font-size:12px;cursor:pointer;";
      btn.onclick = () => {
        this._selectedRange = r;
        this._updateRangeButtons();
        this._lastFetch = Date.now();
        this._fetchAndRender();
      };
      this._buttons[r] = btn;
      btnGroup.appendChild(btn);
    }
    header.appendChild(btnGroup);
    this._card.appendChild(header);

    this._body = document.createElement("div");
    this._body.textContent = "Loading...";
    this._card.appendChild(this._body);
    this.appendChild(this._card);
    this._updateRangeButtons();
  }

  _updateRangeButtons() {
    for (const [r, btn] of Object.entries(this._buttons || {})) {
      const active = r === this._selectedRange;
      btn.style.background = active ? "var(--primary-color,#03a9f4)" : "transparent";
      btn.style.color = active ? "#fff" : "var(--primary-text-color)";
      btn.style.borderColor = active
        ? "var(--primary-color,#03a9f4)"
        : "var(--divider-color,#444)";
    }
  }

  async _fetchAndRender() {
    const hours =
      this._selectedRange === "24h"
        ? 24
        : this._selectedRange === "7d"
        ? 168
        : this._selectedRange === "30d"
        ? 720
        : 336;
    const start = new Date(Date.now() - hours * 3600 * 1000).toISOString();
    const end = new Date().toISOString();
    const ids = `${this._config.x_entity},${this._config.y_entity}`;

    try {
      const res = await this._hass.callApi(
        "GET",
        `history/period/${start}?end_time=${end}&filter_entity_id=${ids}&minimal_response`
      );
      const xSeries = (res[0] || [])
        .map((s) => ({ t: new Date(s.last_changed).getTime(), v: parseFloat(s.state) }))
        .filter((s) => Number.isFinite(s.v));
      const ySeries = (res[1] || [])
        .map((s) => ({ t: new Date(s.last_changed).getTime(), v: parseFloat(s.state) }))
        .filter((s) => Number.isFinite(s.v));

      // Sample hourly buckets
      const pts = [];
      let xi = 0;
      let yi = 0;
      const startMs = new Date(start).getTime();
      const endMs = Date.now();
      for (let t = startMs; t <= endMs; t += 3600 * 1000) {
        while (xi + 1 < xSeries.length && xSeries[xi + 1].t <= t) xi++;
        while (yi + 1 < ySeries.length && ySeries[yi + 1].t <= t) yi++;
        if (xSeries[xi] && ySeries[yi] && xSeries[xi].t <= t && ySeries[yi].t <= t) {
          pts.push({ x: xSeries[xi].v, y: ySeries[yi].v, t });
        }
      }

      this._lastPts = pts;
      this._lastRangeLabel = `${this._selectedRange}, hourly`;
      this._render(pts, this._lastRangeLabel);
    } catch (err) {
      this._body.textContent = `Error loading history: ${err.message || err}`;
    }
  }

  _quantile(sorted, q) {
    const pos = (sorted.length - 1) * q;
    const base = Math.floor(pos);
    const rest = pos - base;
    return sorted[base + 1] !== undefined
      ? sorted[base] + rest * (sorted[base + 1] - sorted[base])
      : sorted[base];
  }

  _render(pts, rangeLabel) {
    const curX = this._readNum(this._config.x_entity);
    const curY = this._readNum(this._config.y_entity);
    const hasCur = curX !== null && curY !== null;

    if (!pts.length && !hasCur) {
      this._body.textContent = "No history data available for selected range.";
      return;
    }

    const slope = this._readNum(this._config.slope_entity);
    const offset = this._readNum(this._config.offset_entity);
    this._lastSlope = slope;
    this._lastOffset = offset;

    // Bin to 0.5 °C steps
    const bins = new Map();
    for (const p of pts) {
      const b = Math.round(p.x * 2) / 2;
      if (!bins.has(b)) bins.set(b, []);
      bins.get(b).push(p.y);
    }

    const allX = [...bins.keys()];
    const allY = pts.map((p) => p.y);
    if (hasCur) {
      allX.push(curX);
      allY.push(curY);
    }

    let minX = Math.floor(Math.min(...allX) - 1);
    let maxX = Math.ceil(Math.max(...allX) + 1);
    if (minX === maxX) {
      minX -= 1;
      maxX += 1;
    }
    let minY = Math.floor(Math.min(...allY) - 2);
    let maxY = Math.ceil(Math.max(...allY) + 2);
    if (minY === maxY) {
      minY -= 2;
      maxY += 2;
    }

    const W = 600;
    const H = 290;
    const padL = 52;
    const padR = 18;
    const padT = 16;
    const padB = 34;
    const plotW = W - padL - padR;
    const plotH = H - padT - padB;

    const sx = (x) =>
      this._config.reverse_x
        ? padL + ((maxX - x) / (maxX - minX)) * plotW
        : padL + ((x - minX) / (maxX - minX)) * plotW;
    const sy = (y) => padT + ((maxY - y) / (maxY - minY)) * plotH;

    // Grid
    let grid = "";
    const xTicks = 5;
    for (let i = 0; i <= xTicks; i++) {
      const val = this._config.reverse_x
        ? maxX - ((maxX - minX) * i) / xTicks
        : minX + ((maxX - minX) * i) / xTicks;
      const gx = padL + (plotW * i) / xTicks;
      grid += `<line x1="${gx}" y1="${padT}" x2="${gx}" y2="${padT + plotH}" stroke="var(--divider-color,#333)" stroke-dasharray="2,3"/>`;
      grid += `<text x="${gx}" y="${padT + plotH + 14}" text-anchor="middle" fill="var(--secondary-text-color,#888)" font-size="11">${val.toFixed(0)}°</text>`;
    }
    const yTicks = 5;
    for (let i = 0; i <= yTicks; i++) {
      const val = minY + ((maxY - minY) * i) / yTicks;
      const gy = sy(val);
      grid += `<line x1="${padL}" y1="${gy}" x2="${padL + plotW}" y2="${gy}" stroke="var(--divider-color,#333)" stroke-dasharray="2,3"/>`;
      grid += `<text x="${padL - 6}" y="${gy + 4}" text-anchor="end" fill="var(--secondary-text-color,#888)" font-size="11">${val.toFixed(0)}°</text>`;
    }

    // Trend line
    let trend = "";
    if (pts.length >= 2) {
      const n = pts.length;
      const sumX = pts.reduce((a, p) => a + p.x, 0);
      const sumY = pts.reduce((a, p) => a + p.y, 0);
      const sumXY = pts.reduce((a, p) => a + p.x * p.y, 0);
      const sumXX = pts.reduce((a, p) => a + p.x * p.x, 0);
      const denom = n * sumXX - sumX * sumX;
      if (Math.abs(denom) > 1e-6) {
        const m = (n * sumXY - sumX * sumY) / denom;
        const b = (sumY - m * sumX) / n;
        trend = `<line x1="${sx(minX).toFixed(1)}" y1="${sy(m * minX + b).toFixed(1)}" x2="${sx(maxX).toFixed(1)}" y2="${sy(m * maxX + b).toFixed(1)}" stroke="#ff7043" stroke-width="1.5" stroke-dasharray="5,4" clip-path="url(#hc-plot-clip)"/>`;
      }
    }

    // Calculated curve
    let calcLine = "";
    let calcLegend = "";
    if (slope !== null && offset !== null) {
      const tBase = this._config.base_temp + offset;
      const calcY = (tOut) => tBase + slope * (tBase - tOut);
      calcLine = `<line x1="${sx(maxX).toFixed(1)}" y1="${sy(calcY(maxX)).toFixed(1)}" x2="${sx(minX).toFixed(1)}" y2="${sy(calcY(minX)).toFixed(1)}" stroke="#26a69a" stroke-width="2" clip-path="url(#hc-plot-clip)"/>`;
      calcLegend = ` · <span style="color:#26a69a">━━</span> Calc (${slope}/${offset >= 0 ? "+" : ""}${offset}°C)`;
    }

    // 0.5 °C Box plots
    const boxW = Math.min(14, Math.max(5, (plotW / Math.max(1, (maxX - minX) * 2)) * 0.65));
    const boxes = [...bins.entries()]
      .sort((a, b) => a[0] - b[0])
      .map(([binX, ys]) => {
        const s = [...ys].sort((a, b) => a - b);
        const min = s[0];
        const max = s[s.length - 1];
        const q25 = this._quantile(s, 0.25);
        const med = this._quantile(s, 0.5);
        const q75 = this._quantile(s, 0.75);
        const cx = sx(binX);
        const boxH = Math.max(2, sy(q25) - sy(q75));
        return `<g>
          <title>Outside: ${binX.toFixed(1)}°C (n=${s.length}) | Median: ${med.toFixed(1)}°C | Q25–Q75: ${q25.toFixed(1)}–${q75.toFixed(1)}°C | Min–Max: ${min.toFixed(1)}–${max.toFixed(1)}°C</title>
          <line x1="${cx.toFixed(1)}" y1="${sy(min).toFixed(1)}" x2="${cx.toFixed(1)}" y2="${sy(max).toFixed(1)}" stroke="#ff7043" stroke-width="1.2" opacity="0.6"/>
          <line x1="${(cx - 3).toFixed(1)}" y1="${sy(min).toFixed(1)}" x2="${(cx + 3).toFixed(1)}" y2="${sy(min).toFixed(1)}" stroke="#ff7043" stroke-width="1.2" opacity="0.6"/>
          <line x1="${(cx - 3).toFixed(1)}" y1="${sy(max).toFixed(1)}" x2="${(cx + 3).toFixed(1)}" y2="${sy(max).toFixed(1)}" stroke="#ff7043" stroke-width="1.2" opacity="0.6"/>
          <rect x="${(cx - boxW / 2).toFixed(1)}" y="${sy(q75).toFixed(1)}" width="${boxW.toFixed(1)}" height="${boxH.toFixed(1)}" fill="#ff7043" fill-opacity="0.3" stroke="#ff7043" stroke-width="1.2"/>
          <line x1="${(cx - boxW / 2).toFixed(1)}" y1="${sy(med).toFixed(1)}" x2="${(cx + boxW / 2).toFixed(1)}" y2="${sy(med).toFixed(1)}" stroke="#ff7043" stroke-width="2.2"/>
        </g>`;
      })
      .join("");

    const curDot = hasCur
      ? `<circle cx="${sx(curX).toFixed(1)}" cy="${sy(curY).toFixed(1)}" r="6" fill="#03a9f4" stroke="#fff" stroke-width="2"><title>Now — Outside: ${curX.toFixed(1)}°C | Supply: ${curY.toFixed(1)}°C</title></circle>`
      : "";
    const curText = hasCur ? `Now: ${curX.toFixed(1)}°C outside → ${curY.toFixed(1)}°C supply` : "";

    this._body.innerHTML = `
      <svg viewBox="0 0 ${W} ${H}" style="width:100%;height:auto;display:block;">
        <defs>
          <clipPath id="hc-plot-clip">
            <rect x="${padL}" y="${padT}" width="${plotW}" height="${plotH}"/>
          </clipPath>
        </defs>
        ${grid}
        <line x1="${padL}" y1="${padT}" x2="${padL}" y2="${padT + plotH}" stroke="var(--secondary-text-color,#888)" stroke-width="1.2"/>
        <line x1="${padL}" y1="${padT + plotH}" x2="${padL + plotW}" y2="${padT + plotH}" stroke="var(--secondary-text-color,#888)" stroke-width="1.2"/>
        ${trend}
        ${calcLine}
        ${boxes}
        ${curDot}
        <text x="${padL + plotW / 2}" y="${H - 4}" text-anchor="middle" fill="var(--primary-text-color,#ccc)" font-size="12">${this._config.x_label}</text>
        <text x="14" y="${padT + plotH / 2}" text-anchor="middle" fill="var(--primary-text-color,#ccc)" font-size="12" transform="rotate(-90 14 ${padT + plotH / 2})">${this._config.y_label}</text>
      </svg>
      <div style="display:flex;justify-content:space-between;font-size:12px;color:var(--secondary-text-color);margin-top:6px;flex-wrap:wrap;gap:6px;">
        <span>${curText}</span>
        <span>${bins.size} bins (${pts.length} pts, ${rangeLabel}) · <span style="color:#ff7043">▮</span> Box (0.5°C) · <span style="color:#ff7043">---</span> Trend${calcLegend} · <span style="color:#03a9f4">●</span> Now</span>
      </div>
    `;
  }
}

if (!customElements.get("heating-curve-card")) {
  customElements.define("heating-curve-card", HeatingCurveCard);
}

window.customCards = window.customCards || [];
if (!window.customCards.some((c) => c.type === "heating-curve-card")) {
  window.customCards.push({
    type: "heating-curve-card",
    name: "Heating Curve Box-Plot Card",
    description: "0.5 °C binned supply vs outside temperature box-plots with calculated heating curve overlay.",
  });
}
