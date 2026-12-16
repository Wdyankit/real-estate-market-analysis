(function () {
  const DATA = window.DASHBOARD_DATA;
  if (!DATA) {
    document.getElementById("meta-records").textContent = "Missing dashboard_data.js";
    return;
  }

  const state = {
    neighborhood: "ALL",
    propertyType: "ALL",
    status: "ALL",
    year: "ALL",
    excludeOutliers: true,
    undervaluedOnly: false,
    search: "",
    selectedListingId: null,
  };

  const els = {
    nb: document.getElementById("filter-neighborhood"),
    pt: document.getElementById("filter-type"),
    status: document.getElementById("filter-status"),
    year: document.getElementById("filter-year"),
    outToggle: document.getElementById("toggle-exclude-outliers"),
    underToggle: document.getElementById("toggle-undervalued"),
    resetBtn: document.getElementById("btn-reset-filters"),
    search: document.getElementById("cma-search"),
    tooltip: document.getElementById("chart-tooltip"),
  };

  const fmtMoney = (v) =>
    v == null || isNaN(v)
      ? "--"
      : "₹" + Math.round(v).toLocaleString("en-IN");
  const fmtMoneyCr = (v) => {
    if (v == null || isNaN(v)) return "--";
    if (Math.abs(v) >= 1e7) return "₹" + (v / 1e7).toFixed(2) + " Cr";
    if (Math.abs(v) >= 1e5) return "₹" + (v / 1e5).toFixed(2) + " L";
    return fmtMoney(v);
  };
  const fmtPct = (v) => (v == null || isNaN(v) ? "--" : Number(v).toFixed(2) + "%");
  const median = (arr) => {
    if (!arr.length) return 0;
    const s = [...arr].sort((a, b) => a - b);
    const m = Math.floor(s.length / 2);
    return s.length % 2 ? s[m] : (s[m - 1] + s[m]) / 2;
  };
  const avg = (arr) => (arr.length ? arr.reduce((a, b) => a + b, 0) / arr.length : 0);

  function showTooltip(evt, html) {
    els.tooltip.innerHTML = html;
    els.tooltip.hidden = false;
    const x = Math.min(window.innerWidth - 230, evt.clientX + 14);
    const y = Math.min(window.innerHeight - 120, evt.clientY + 14);
    els.tooltip.style.left = x + "px";
    els.tooltip.style.top = y + "px";
  }

  function hideTooltip() {
    els.tooltip.hidden = true;
  }

  function initControls() {
    const nbs = [...new Set(DATA.listings.map((d) => d.neighborhood_name))].sort();
    nbs.forEach((n) => {
      const opt = document.createElement("option");
      opt.value = n;
      opt.textContent = n;
      els.nb.appendChild(opt);
    });

    const pts = [...new Set(DATA.listings.map((d) => d.property_type_name))].sort();
    pts.forEach((p) => {
      const opt = document.createElement("option");
      opt.value = p;
      opt.textContent = p;
      els.pt.appendChild(opt);
    });

    const cleanMetrics = DATA.model_metrics.cv_metrics_after_outlier_normalization;
    document.getElementById("meta-records").textContent =
      `${DATA.quality_audit.clean_records_loaded.toLocaleString()} Clean Records (${DATA.quality_audit.raw_records_extracted.toLocaleString()} Raw)`;
    document.getElementById("meta-r2").textContent =
      `Hedonic R²: ${cleanMetrics.r2.toFixed(3)} (MAPE ${cleanMetrics.mape_pct}%)`;

    document.querySelectorAll(".tab-btn").forEach((btn) => {
      btn.addEventListener("click", () => {
        document.querySelectorAll(".tab-btn").forEach((b) => {
          b.classList.remove("active");
          b.setAttribute("aria-selected", "false");
        });
        document.querySelectorAll(".tab-panel").forEach((p) => p.classList.remove("active"));
        btn.classList.add("active");
        btn.setAttribute("aria-selected", "true");
        document.getElementById("tab-" + btn.dataset.tab).classList.add("active");
      });
    });

    els.nb.addEventListener("change", () => { state.neighborhood = els.nb.value; render(); });
    els.pt.addEventListener("change", () => { state.propertyType = els.pt.value; render(); });
    els.status.addEventListener("change", () => { state.status = els.status.value; render(); });
    els.year.addEventListener("change", () => { state.year = els.year.value; render(); });
    els.outToggle.addEventListener("change", () => { state.excludeOutliers = els.outToggle.checked; render(); });
    els.underToggle.addEventListener("change", () => { state.undervaluedOnly = els.underToggle.checked; render(); });
    els.search.addEventListener("input", () => { state.search = els.search.value.trim().toLowerCase(); renderCmaTable(); });

    els.resetBtn.addEventListener("click", () => {
      state.neighborhood = "ALL";
      state.propertyType = "ALL";
      state.status = "ALL";
      state.year = "ALL";
      state.excludeOutliers = true;
      state.undervaluedOnly = false;
      state.search = "";
      els.nb.value = "ALL";
      els.pt.value = "ALL";
      els.status.value = "ALL";
      els.year.value = "ALL";
      els.outToggle.checked = true;
      els.underToggle.checked = false;
      els.search.value = "";
      render();
    });
  }

  function getFilteredListings() {
    const cmaSet = new Set(
      DATA.cma_opportunities
        .filter((c) => c.blended_discount_pct >= 5 && c.deal_tier !== "Anomaly (Verify Price)")
        .map((c) => c.listing_id)
    );
    return DATA.listings.filter((d) => {
      if (state.neighborhood !== "ALL" && d.neighborhood_name !== state.neighborhood) return false;
      if (state.propertyType !== "ALL" && d.property_type_name !== state.propertyType) return false;
      if (state.status !== "ALL" && d.listing_status !== state.status) return false;
      if (state.year !== "ALL" && d.activity_year !== state.year) return false;
      if (state.excludeOutliers && d.is_outlier === 1) return false;
      if (state.undervaluedOnly && !cmaSet.has(d.listing_id)) return false;
      return true;
    });
  }

  function getFilteredCma() {
    return DATA.cma_opportunities.filter((c) => {
      if (state.neighborhood !== "ALL" && c.neighborhood_name !== state.neighborhood) return false;
      if (state.propertyType !== "ALL" && c.property_type_name !== state.propertyType) return false;
      if (state.excludeOutliers && c.deal_tier === "Anomaly (Verify Price)") return false;
      if (state.undervaluedOnly && c.blended_discount_pct < 5) return false;
      if (state.search) {
        const hay = `${c.listing_id} ${c.address} ${c.neighborhood_name} ${c.property_type_name} ${c.deal_tier}`.toLowerCase();
        if (!hay.includes(state.search)) return false;
      }
      return true;
    });
  }

  function renderKpis(listings, cmaList) {
    const ppsfField = state.excludeOutliers ? "price_per_sqft_normalized" : "price_per_sqft_raw";
    const priceField = state.excludeOutliers ? "price_normalized" : "effective_price";

    const sold = listings.filter((d) => d.listing_status === "Sold");
    const medPpsf = median(listings.map((d) => d[ppsfField]));
    const rawMedPpsf = median(listings.map((d) => d.price_per_sqft_raw));
    const totalVol = sold.reduce((acc, d) => acc + d[priceField], 0);
    const avgDom = avg(listings.map((d) => d.days_on_market));
    const avgStl = avg(sold.filter((d) => d.sale_to_list_ratio).map((d) => d.sale_to_list_ratio));

    const validCma = cmaList.filter((c) => c.deal_tier !== "Anomaly (Verify Price)");
    const undervaluedDeals = validCma.filter((c) => c.blended_discount_pct >= 5);
    const upside = validCma
      .filter((c) => c.potential_equity_upside > 0)
      .reduce((acc, c) => acc + c.potential_equity_upside, 0);
    const avgCap = validCma.length
      ? avg(validCma.map((c) => c.estimated_net_cap_rate_pct))
      : avg(listings.map((d) => d.net_cap_rate_pct));
    const avgGross = validCma.length
      ? avg(validCma.map((c) => c.estimated_gross_yield_pct))
      : avg(listings.map((d) => d.gross_rental_yield_pct));

    document.getElementById("kpi-ppsf").textContent = `₹${Math.round(medPpsf).toLocaleString("en-IN")}`;
    document.getElementById("kpi-ppsf-sub").textContent =
      `Raw Median: ₹${Math.round(rawMedPpsf).toLocaleString("en-IN")} | ${listings.length} listings`;

    document.getElementById("kpi-volume").textContent = fmtMoneyCr(totalVol);
    document.getElementById("kpi-volume-sub").textContent = `${sold.length} closed transactions`;

    document.getElementById("kpi-dom").textContent = `${avgDom.toFixed(1)} days`;
    document.getElementById("kpi-dom-sub").textContent =
      sold.length ? `Sale-to-List: ${(avgStl * 100).toFixed(1)}%` : "No closed sales in filter";

    document.getElementById("kpi-deals").textContent = `${undervaluedDeals.length}`;
    document.getElementById("kpi-deals-sub").textContent =
      `${validCma.length ? ((undervaluedDeals.length / validCma.length) * 100).toFixed(0) : 0}% of ${validCma.length} active CMA`;

    document.getElementById("kpi-caprate").textContent = fmtPct(avgCap);
    document.getElementById("kpi-caprate-sub").textContent = `Gross Yield: ${fmtPct(avgGross)}`;

    document.getElementById("kpi-upside").textContent = fmtMoneyCr(upside);
    document.getElementById("kpi-upside-sub").textContent = "Total active fair-value spread";
  }

  function renderMonthlyTrends(listings) {
    const container = document.getElementById("chart-monthly-trends");
    const byMonth = {};
    const ppsfField = state.excludeOutliers ? "price_per_sqft_normalized" : "price_per_sqft_raw";
    const priceField = state.excludeOutliers ? "price_normalized" : "effective_price";

    listings.forEach((d) => {
      const m = d.activity_month;
      if (!byMonth[m]) byMonth[m] = { month: m, volume: 0, ppsf: [], sold: 0 };
      byMonth[m].ppsf.push(d[ppsfField]);
      if (d.listing_status === "Sold") {
        byMonth[m].volume += d[priceField];
        byMonth[m].sold += 1;
      }
    });

    const rows = Object.values(byMonth)
      .sort((a, b) => a.month.localeCompare(b.month))
      .map((r) => ({ ...r, avgPpsf: avg(r.ppsf) }));

    if (!rows.length) {
      container.innerHTML = "<p class='inspector-empty'>No monthly records match current filters.</p>";
      return;
    }

    const W = 720, H = 285, padL = 62, padR = 58, padT = 20, padB = 40;
    const plotW = W - padL - padR;
    const plotH = H - padT - padB;
    const maxVol = Math.max(...rows.map((r) => r.volume), 1);
    const minPpsf = Math.min(...rows.map((r) => r.avgPpsf)) * 0.9;
    const maxPpsf = Math.max(...rows.map((r) => r.avgPpsf)) * 1.08;
    const barW = Math.max(4, plotW / rows.length - 3);

    const xPos = (i) => padL + (i + 0.5) * (plotW / rows.length);
    const yVol = (v) => padT + plotH - (v / maxVol) * plotH;
    const yPpsf = (p) => padT + plotH - ((p - minPpsf) / Math.max(maxPpsf - minPpsf, 1)) * plotH;

    let svg = `<svg viewBox="0 0 ${W} ${H}">`;
    // Grid lines
    for (let i = 0; i <= 4; i++) {
      const y = padT + (plotH * i) / 4;
      const volLbl = ((maxVol * (4 - i)) / 4 / 1e7).toFixed(0) + " Cr";
      const ppsfLbl = "₹" + Math.round(maxPpsf - ((maxPpsf - minPpsf) * i) / 4).toLocaleString("en-IN");
      svg += `<line x1="${padL}" y1="${y}" x2="${W - padR}" y2="${y}" stroke="#23304c" stroke-dasharray="3 3" />`;
      svg += `<text x="${padL - 8}" y="${y + 4}" text-anchor="end" fill="#94a3b8" font-size="10">${volLbl}</text>`;
      svg += `<text x="${W - padR + 8}" y="${y + 4}" text-anchor="start" fill="#38bdf8" font-size="10">${ppsfLbl}</text>`;
    }

    // Bars
    rows.forEach((r, i) => {
      const x = xPos(i) - barW / 2;
      const y = yVol(r.volume);
      const h = padT + plotH - y;
      svg += `<rect class="trend-bar" data-idx="${i}" x="${x}" y="${y}" width="${barW}" height="${Math.max(h, 1)}" rx="2" fill="#0ea5e9" opacity="0.45" />`;
      if (i % Math.max(1, Math.ceil(rows.length / 9)) === 0) {
        svg += `<text x="${xPos(i)}" y="${H - 14}" text-anchor="middle" fill="#94a3b8" font-size="10">${r.month}</text>`;
      }
    });

    // PPSF Line
    const pts = rows.map((r, i) => `${xPos(i).toFixed(1)},${yPpsf(r.avgPpsf).toFixed(1)}`).join(" ");
    svg += `<polyline fill="none" stroke="#38bdf8" stroke-width="2.5" points="${pts}" />`;
    rows.forEach((r, i) => {
      svg += `<circle class="trend-pt" data-idx="${i}" cx="${xPos(i)}" cy="${yPpsf(r.avgPpsf)}" r="3.5" fill="#10b981" stroke="#0b1120" stroke-width="1.2" />`;
    });
    svg += "</svg>";
    container.innerHTML = svg;

    container.querySelectorAll(".trend-bar, .trend-pt").forEach((el) => {
      el.addEventListener("mousemove", (evt) => {
        const r = rows[Number(el.dataset.idx)];
        showTooltip(evt, `<strong>${r.month}</strong><br/>Sales Vol: ${fmtMoneyCr(r.volume)} (${r.sold} sold)<br/>Avg ₹/SqFt: ₹${Math.round(r.avgPpsf).toLocaleString("en-IN")}`);
      });
      el.addEventListener("mouseleave", hideTooltip);
    });
  }

  function renderNeighborhoodBars(listings) {
    const container = document.getElementById("chart-neighborhood-ppsf");
    const ppsfField = state.excludeOutliers ? "price_per_sqft_normalized" : "price_per_sqft_raw";
    const byNb = {};
    listings.forEach((d) => {
      if (!byNb[d.neighborhood_name]) byNb[d.neighborhood_name] = { name: d.neighborhood_name, ppsf: [], count: 0 };
      byNb[d.neighborhood_name].ppsf.push(d[ppsfField]);
      byNb[d.neighborhood_name].count += 1;
    });
    const rows = Object.values(byNb)
      .map((r) => ({ name: r.name, med: median(r.ppsf), count: r.count }))
      .sort((a, b) => b.med - a.med);

    if (!rows.length) {
      container.innerHTML = "<p class='inspector-empty'>No neighborhoods match filters.</p>";
      return;
    }

    const W = 500, rowH = 27, padL = 128, padR = 68, padT = 8;
    const H = padT + rows.length * rowH + 10;
    const maxVal = Math.max(...rows.map((r) => r.med), 1);
    const barMaxW = W - padL - padR;

    let svg = `<svg viewBox="0 0 ${W} ${H}">`;
    rows.forEach((r, i) => {
      const y = padT + i * rowH;
      const bw = (r.med / maxVal) * barMaxW;
      const isSelected = state.neighborhood === r.name;
      const fill = isSelected ? "#10b981" : "#38bdf8";
      svg += `<g class="nb-bar-row" data-nb="${r.name}" style="cursor:pointer">`;
      svg += `<text x="${padL - 8}" y="${y + 15}" text-anchor="end" fill="${isSelected ? "#10b981" : "#cbd5e1"}" font-size="11">${r.name}</text>`;
      svg += `<rect x="${padL}" y="${y + 4}" width="${bw}" height="16" rx="4" fill="${fill}" opacity="${isSelected ? 1 : 0.8}" />`;
      svg += `<text x="${padL + bw + 6}" y="${y + 15}" fill="#f1f5f9" font-size="11">₹${Math.round(r.med).toLocaleString("en-IN")}</text>`;
      svg += "</g>";
    });
    svg += "</svg>";
    container.innerHTML = svg;

    container.querySelectorAll(".nb-bar-row").forEach((g) => {
      const nb = g.dataset.nb;
      const row = rows.find((r) => r.name === nb);
      g.addEventListener("click", () => {
        state.neighborhood = state.neighborhood === nb ? "ALL" : nb;
        els.nb.value = state.neighborhood;
        render();
      });
      g.addEventListener("mousemove", (evt) => {
        showTooltip(evt, `<strong>${nb}</strong><br/>Median ₹/SqFt: ₹${Math.round(row.med).toLocaleString("en-IN")}<br/>Listings: ${row.count} (click to filter)`);
      });
      g.addEventListener("mouseleave", hideTooltip);
    });
  }

  function renderPropertyTypeBreakdown(listings) {
    const container = document.getElementById("property-type-breakdown");
    const ppsfField = state.excludeOutliers ? "price_per_sqft_normalized" : "price_per_sqft_raw";
    const total = Math.max(listings.length, 1);
    const groups = {};
    listings.forEach((d) => {
      if (!groups[d.property_type_name]) groups[d.property_type_name] = [];
      groups[d.property_type_name].push(d);
    });
    const rows = Object.entries(groups)
      .map(([name, items]) => ({
        name,
        count: items.length,
        share: (items.length / total) * 100,
        medPpsf: median(items.map((x) => x[ppsfField])),
        avgCap: avg(items.map((x) => x.net_cap_rate_pct)),
      }))
      .sort((a, b) => b.count - a.count);

    container.innerHTML = rows
      .map(
        (r) => `
      <div class="breakdown-item">
        <div class="breakdown-top">
          <span>${r.name}</span>
          <span>${r.count} listings (${r.share.toFixed(1)}%)</span>
        </div>
        <div class="progress-track">
          <div class="progress-fill" style="width:${r.share.toFixed(1)}%"></div>
        </div>
        <div class="breakdown-meta">
          <span>Median ₹/SqFt: ₹${Math.round(r.medPpsf).toLocaleString("en-IN")}</span>
          <span>Avg Net Cap Rate: ${r.avgCap.toFixed(2)}%</span>
        </div>
      </div>`
      )
      .join("");
  }

  function renderQualityAudit() {
    const dq = DATA.quality_audit;
    const rawM = DATA.model_metrics.cv_metrics_raw_with_outliers;
    const cleanM = DATA.model_metrics.cv_metrics_after_outlier_normalization;

    document.getElementById("quality-audit-panel").innerHTML = `
      <div class="audit-box">
        <div class="label">Records Processed</div>
        <div class="val">${dq.clean_records_loaded.toLocaleString()} Clean</div>
        <div class="detail">From ${dq.raw_records_extracted.toLocaleString()} raw (${dq.duplicates_removed} dups removed)</div>
      </div>
      <div class="audit-box">
        <div class="label">Missing Values Resolved</div>
        <div class="val accent-sky">${dq.total_missing_fields_resolved.toLocaleString()} Fields</div>
        <div class="detail">Across ${dq.rows_with_imputations} records via group medians</div>
      </div>
      <div class="audit-box">
        <div class="label">Outliers Normalized</div>
        <div class="val accent-amber">${dq.outliers_detected_and_normalized} Flagged</div>
        <div class="detail">Skew reduced ${dq.ppsf_stats_before_normalization.skew} &rarr; ${dq.ppsf_stats_after_normalization.skew}</div>
      </div>
      <div class="audit-box">
        <div class="label">Hedonic Model R² Lift</div>
        <div class="val accent-green">${rawM.r2.toFixed(3)} &rarr; ${cleanM.r2.toFixed(3)}</div>
        <div class="detail">MAPE improved ${rawM.mape_pct}% &rarr; ${cleanM.mape_pct}%</div>
      </div>
    `;
  }

  function renderQuadrantAndSubmarkets() {
    const subs = DATA.submarkets;
    const container = document.getElementById("chart-quadrant");
    const W = 680, H = 320, padL = 54, padR = 26, padT = 24, padB = 42;
    const plotW = W - padL - padR;
    const plotH = H - padT - padB;

    const minX = Math.min(...subs.map((s) => s.avg_cma_discount_pct)) - 1.5;
    const maxX = Math.max(...subs.map((s) => s.avg_cma_discount_pct)) + 1.5;
    const minY = Math.min(...subs.map((s) => s.avg_net_cap_rate_pct)) - 0.5;
    const maxY = Math.max(...subs.map((s) => s.avg_net_cap_rate_pct)) + 0.6;
    const maxVol = Math.max(...subs.map((s) => s.closed_sales_volume), 1);

    const xPos = (v) => padL + ((v - minX) / Math.max(maxX - minX, 1)) * plotW;
    const yPos = (v) => padT + plotH - ((v - minY) / Math.max(maxY - minY, 1)) * plotH;

    const medCap = median(subs.map((s) => s.avg_net_cap_rate_pct));
    const medDisc = Math.max(median(subs.map((s) => s.avg_cma_discount_pct)), 2.0);

    const quadColor = {
      "High-Yield Undervalued": "#10b981",
      "High-Yield Core": "#38bdf8",
      "Appreciation / Premium": "#818cf8",
      "Overheated / Low Yield": "#f59e0b",
    };

    let svg = `<svg viewBox="0 0 ${W} ${H}">`;
    // Quadrant reference lines
    svg += `<line x1="${xPos(medDisc)}" y1="${padT}" x2="${xPos(medDisc)}" y2="${padT + plotH}" stroke="#334155" stroke-dasharray="4 4" />`;
    svg += `<line x1="${padL}" y1="${yPos(medCap)}" x2="${W - padR}" y2="${yPos(medCap)}" stroke="#334155" stroke-dasharray="4 4" />`;
    svg += `<text x="${W - padR - 6}" y="${padT + 14}" text-anchor="end" fill="#10b981" font-size="10" font-weight="600">HIGH-YIELD UNDERVALUED</text>`;
    svg += `<text x="${padL + plotW / 2}" y="${H - 8}" text-anchor="middle" fill="#94a3b8" font-size="11">Avg CMA Discount vs. Fair Value (%)</text>`;
    svg += `<text x="14" y="${padT + plotH / 2}" transform="rotate(-90 14 ${padT + plotH / 2})" text-anchor="middle" fill="#94a3b8" font-size="11">Avg Net Cap Rate (%)</text>`;

    // Axis ticks
    for (let i = 0; i <= 4; i++) {
      const xv = minX + ((maxX - minX) * i) / 4;
      const yv = minY + ((maxY - minY) * i) / 4;
      svg += `<text x="${xPos(xv)}" y="${padT + plotH + 16}" text-anchor="middle" fill="#64748b" font-size="10">${xv.toFixed(1)}%</text>`;
      svg += `<text x="${padL - 8}" y="${yPos(yv) + 4}" text-anchor="end" fill="#64748b" font-size="10">${yv.toFixed(1)}%</text>`;
    }

    subs.forEach((s) => {
      const cx = xPos(s.avg_cma_discount_pct);
      const cy = yPos(s.avg_net_cap_rate_pct);
      const r = 8 + Math.sqrt(s.closed_sales_volume / maxVol) * 14;
      const col = quadColor[s.market_quadrant] || "#38bdf8";
      const active = state.neighborhood === s.neighborhood_name;
      svg += `<g class="quad-bubble" data-nb="${s.neighborhood_name}" style="cursor:pointer">`;
      svg += `<circle cx="${cx}" cy="${cy}" r="${r}" fill="${col}" fill-opacity="${active ? 0.95 : 0.68}" stroke="#f8fafc" stroke-width="${active ? 2.5 : 1}" />`;
      svg += `<text x="${cx}" y="${cy - r - 4}" text-anchor="middle" fill="#e2e8f0" font-size="10">${s.neighborhood_name}</text>`;
      svg += "</g>";
    });
    svg += "</svg>";
    container.innerHTML = svg;

    container.querySelectorAll(".quad-bubble").forEach((b) => {
      const s = subs.find((x) => x.neighborhood_name === b.dataset.nb);
      b.addEventListener("click", () => {
        state.neighborhood = state.neighborhood === s.neighborhood_name ? "ALL" : s.neighborhood_name;
        els.nb.value = state.neighborhood;
        render();
      });
      b.addEventListener("mousemove", (evt) => {
        showTooltip(
          evt,
          `<strong>${s.neighborhood_name}</strong> (${s.market_quadrant})<br/>Net Cap Rate: ${s.avg_net_cap_rate_pct}%<br/>Avg CMA Disc: ${s.avg_cma_discount_pct}%<br/>Sales Vol: ${fmtMoneyCr(s.closed_sales_volume)}`
        );
      });
      b.addEventListener("mouseleave", hideTooltip);
    });

    const tbody = document.querySelector("#submarket-table tbody");
    tbody.innerHTML = subs
      .map((s) => {
        const cls =
          s.market_quadrant === "High-Yield Undervalued"
            ? "tier-strong"
            : s.market_quadrant === "High-Yield Core"
            ? "tier-value"
            : s.market_quadrant === "Appreciation / Premium"
            ? "tier-fair"
            : "tier-anomaly";
        const sel = state.neighborhood === s.neighborhood_name ? "selected-row" : "";
        return `<tr class="${sel}" data-nb="${s.neighborhood_name}">
          <td><strong>${s.neighborhood_name}</strong></td>
          <td>₹${Math.round(s.median_sold_ppsf).toLocaleString("en-IN")}</td>
          <td>${s.yoy_ppsf_growth_pct.toFixed(1)}%</td>
          <td>${s.avg_net_cap_rate_pct.toFixed(2)}%</td>
          <td>${s.avg_cma_discount_pct.toFixed(1)}%</td>
          <td><strong>${s.submarket_yield_score}</strong></td>
          <td><span class="tier-badge ${cls}">${s.market_quadrant}</span></td>
        </tr>`;
      })
      .join("");

    tbody.querySelectorAll("tr").forEach((tr) => {
      tr.addEventListener("click", () => {
        state.neighborhood = tr.dataset.nb;
        els.nb.value = state.neighborhood;
        render();
      });
    });
  }

  function renderCmaTable() {
    const cmaList = getFilteredCma();
    const tbody = document.querySelector("#cma-table tbody");

    if (!state.selectedListingId || !cmaList.some((c) => c.listing_id === state.selectedListingId)) {
      state.selectedListingId = cmaList.length ? cmaList[0].listing_id : null;
    }

    const tierClass = (t) => {
      if (t.startsWith("Strong")) return "tier-strong";
      if (t.startsWith("Value")) return "tier-value";
      if (t.startsWith("Fair")) return "tier-fair";
      if (t.startsWith("Anomaly")) return "tier-anomaly";
      return "tier-over";
    };

    tbody.innerHTML = cmaList
      .map((c) => {
        const sel = c.listing_id === state.selectedListingId ? "selected-row" : "";
        return `<tr class="${sel}" data-lid="${c.listing_id}">
          <td><strong>${c.listing_id}</strong></td>
          <td>${c.neighborhood_name}</td>
          <td>${c.property_type_name}</td>
          <td>${Math.round(c.sqft).toLocaleString()}</td>
          <td>${fmtMoney(c.list_price)}</td>
          <td>${fmtMoney(c.blended_fair_value)}</td>
          <td class="${c.blended_discount_pct >= 5 ? "accent-green" : ""}">${c.blended_discount_pct.toFixed(1)}%</td>
          <td>${c.estimated_net_cap_rate_pct.toFixed(2)}%</td>
          <td><strong>${c.opportunity_score.toFixed(1)}</strong></td>
          <td><span class="tier-badge ${tierClass(c.deal_tier)}">${c.deal_tier}</span></td>
        </tr>`;
      })
      .join("");

    tbody.querySelectorAll("tr").forEach((tr) => {
      tr.addEventListener("click", () => {
        state.selectedListingId = tr.dataset.lid;
        renderCmaTable();
      });
    });

    renderInspector(cmaList);
  }

  function renderInspector(cmaList) {
    const body = document.getElementById("inspector-body");
    const item = cmaList.find((c) => c.listing_id === state.selectedListingId);
    if (!item) {
      body.className = "inspector-empty";
      body.textContent = "No active listings match the current filters.";
      return;
    }

    body.className = "";
    const compsHtml = (item.comps || [])
      .map(
        (cp) => `
      <div class="comp-item">
        <div class="comp-item-top">
          <span>${cp.comp_id} · ${cp.address}</span>
          <span class="accent-sky">₹${Math.round(cp.ppsf).toLocaleString("en-IN")}/sqft</span>
        </div>
        <div class="breakdown-meta">
          <span>Sold ${cp.close_date} · ${cp.bedrooms}bd · ${cp.sqft.toLocaleString()} sqft</span>
          <span>${fmtMoney(cp.sale_price)}</span>
        </div>
      </div>`
      )
      .join("");

    body.innerHTML = `
      <div class="inspector-header-box">
        <div class="inspector-title">
          <span>${item.listing_id} · ${item.address}</span>
          <span class="accent-green">${item.opportunity_score.toFixed(1)} / 100</span>
        </div>
        <div class="card-desc">${item.neighborhood_name} · ${item.property_type_name} · ${item.bedrooms} bd / ${item.bathrooms} ba · ${Math.round(item.sqft).toLocaleString()} sqft</div>
      </div>

      <div class="inspector-metrics">
        <div class="mini-metric"><span>List Price</span><strong>${fmtMoney(item.list_price)}</strong></div>
        <div class="mini-metric"><span>Blended Fair Value</span><strong class="accent-sky">${fmtMoney(item.blended_fair_value)}</strong></div>
        <div class="mini-metric"><span>CMA Comps Value</span><strong>${fmtMoney(item.cma_comp_value)}</strong></div>
        <div class="mini-metric"><span>Hedonic Model Value</span><strong>${fmtMoney(item.hedonic_fair_value)}</strong></div>
        <div class="mini-metric"><span>Equity Upside</span><strong class="accent-green">${fmtMoney(item.potential_equity_upside)} (${item.blended_discount_pct.toFixed(1)}%)</strong></div>
        <div class="mini-metric"><span>Est. Rent / Cap Rate</span><strong>${fmtMoney(item.estimated_monthly_rent)}/mo · ${item.estimated_net_cap_rate_pct.toFixed(2)}%</strong></div>
      </div>

      <h3 style="font-size:0.86rem;margin:10px 0 8px;color:#cbd5e1;">Top ${item.comps ? item.comps.length : 0} Automated Sold Comparables</h3>
      ${compsHtml || "<p class='card-desc'>No comparable sales detail stored.</p>"}
    `;
  }

  function render() {
    const listings = getFilteredListings();
    const cmaList = getFilteredCma();
    renderKpis(listings, cmaList);
    renderMonthlyTrends(listings);
    renderNeighborhoodBars(listings);
    renderPropertyTypeBreakdown(listings);
    renderQualityAudit();
    renderQuadrantAndSubmarkets();
    renderCmaTable();
  }

  initControls();
  render();
})();
