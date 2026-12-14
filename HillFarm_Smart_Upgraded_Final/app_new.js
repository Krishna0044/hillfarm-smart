/**
 * HillFarm Smart v2.1 — Full-Stack Backend & UI Integration
 */
(() => {
  "use strict";

  const inferDefaultApi = () => {
    if (window.location && window.location.protocol.startsWith("http")) {
      return window.location.origin;
    }
    return "http://127.0.0.1:8000";
  };

  const CONFIG = {
    DEFAULT_API: inferDefaultApi(),
    POLL_INTERVAL: 15000,
    STORAGE_KEYS: {
      THEME: "hillfarm_theme",
      API_URL: "hillfarm_api_url",
      ACTIVE_FARM: "hillfarm_active_farm",
      AUTH_TOKEN: "hillfarm_auth_token",
      CALIBRATION: "hillfarm_calibration",
      CHAT_SESSION: "hillfarm_chat_session",
    },
  };

  const extState = {
    apiUrl: localStorage.getItem(CONFIG.STORAGE_KEYS.API_URL) || CONFIG.DEFAULT_API,
    theme: localStorage.getItem(CONFIG.STORAGE_KEYS.THEME) || "light",
    backendOnline: false,
    geminiConfigured: false,
    activeFarmId: localStorage.getItem(CONFIG.STORAGE_KEYS.ACTIVE_FARM) || "default",
    authToken: localStorage.getItem(CONFIG.STORAGE_KEYS.AUTH_TOKEN) || "",
    chatSessionId: localStorage.getItem(CONFIG.STORAGE_KEYS.CHAT_SESSION) || "default",
    farms: [],
    notifications: [],
    diseaseHistory: [],
    pumpRunning: false,
    pumpSeconds: 0,
    pumpTimer: null,
    analyticsDays: 7,
    trendChart: null,
    cropChart: null,
    irrigChart: null,
    diseaseCamStream: null,
    isRegisterMode: false,
    lastRecommendedCrop: null,
  };

  const $ = (id) => document.getElementById(id);
  const toast = (msg) => window.hillFarm?.toast?.(msg);

  function escapeHtml(s) {
    return String(s ?? "")
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;");
  }

  async function apiFetch(path, options = {}) {
    const headers = { ...(options.headers || {}) };
    if (extState.authToken) headers["Authorization"] = `Bearer ${extState.authToken}`;
    const res = await fetch(`${extState.apiUrl}${path}`, {
      ...options,
      headers,
      signal: options.signal || AbortSignal.timeout(8000),
    });
    return res;
  }

  // ── THEME ───────────────────────────────────────────────────────────────────
  function applyTheme(theme) {
    if (theme === "dark") {
      document.documentElement.setAttribute("data-theme", "dark");
      if ($("themeToggle")) $("themeToggle").textContent = "☀️";
      if ($("settingsThemeToggle")) $("settingsThemeToggle").textContent = "☀️ Light Mode";
    } else {
      document.documentElement.removeAttribute("data-theme");
      if ($("themeToggle")) $("themeToggle").textContent = "🌙";
      if ($("settingsThemeToggle")) $("settingsThemeToggle").textContent = "🌙 Dark Mode";
    }
  }

  function initTheme() {
    applyTheme(extState.theme);
    [$("themeToggle"), $("settingsThemeToggle")].forEach((btn) => {
      btn?.addEventListener("click", () => {
        extState.theme = extState.theme === "dark" ? "light" : "dark";
        localStorage.setItem(CONFIG.STORAGE_KEYS.THEME, extState.theme);
        applyTheme(extState.theme);
        toast(`${extState.theme === "dark" ? "Dark" : "Light"} mode activated`);
      });
    });
  }

  // ── BACKEND HEALTH ──────────────────────────────────────────────────────────
  async function checkBackendHealth() {
    const dot = $("backendDot");
    const text = $("backendStatusText");
    try {
      const res = await fetch(`${extState.apiUrl}/health`, { signal: AbortSignal.timeout(3000) });
      if (res.ok) {
        const data = await res.json();
        const wasOffline = !extState.backendOnline;
        extState.backendOnline = true;
        extState.geminiConfigured = Boolean(data.gemini_configured);

        if (dot) { dot.className = "status-dot"; dot.style.background = "#4caf7a"; }
        if (text) text.textContent = `Backend Online (v${data.version || "2.1"})`;
        if ($("apiStatusBadge")) {
          $("apiStatusBadge").textContent = "● Connected";
          $("apiStatusBadge").className = "badge badge-green";
        }
        updateGeminiStatusBadges();
        if (wasOffline) {
          syncFarmsFromBackend();
          syncNotificationsFromBackend();
          loadModelAnalytics();
          loadDiseaseHistory();
          loadAssistantHistory();
          loadIrrigationHistory();
        }
        return;
      }
    } catch (_) {}

    extState.backendOnline = false;
    if (dot) { dot.className = "status-dot amber"; dot.style.background = "#d4820a"; }
    if (text) text.textContent = "Backend Offline";
    if ($("apiStatusBadge")) {
      $("apiStatusBadge").textContent = "○ Offline";
      $("apiStatusBadge").className = "badge badge-amber";
    }
  }

  function updateGeminiStatusBadges() {
    const badge = $("assistantStatusBadge");
    const srv = $("geminiServerStatus");
    if (extState.geminiConfigured) {
      if (badge) { badge.textContent = "✨ Gemini 2.5 Flash Connected"; badge.className = "badge badge-green"; }
      if (srv) { srv.textContent = "Configured in .env"; srv.className = "badge badge-green"; }
    } else {
      if (badge) { badge.textContent = "⚠ Awaiting GEMINI_API_KEY (Knowledge Base Active)"; badge.className = "badge badge-amber"; }
      if (srv) { srv.textContent = "Awaiting .env Key"; srv.className = "badge badge-amber"; }
    }
  }

  // ── NOTIFICATIONS ───────────────────────────────────────────────────────────
  async function syncNotificationsFromBackend() {
    if (!extState.backendOnline) return;
    try {
      const res = await apiFetch(`/api/notifications?farm_id=${encodeURIComponent(extState.activeFarmId)}`);
      if (!res.ok) return;
      const data = await res.json();
      const rows = data.notifications || [];
      extState.notifications = rows.map((n) => ({
        id: n.id,
        title: n.title,
        message: n.message,
        severity: n.severity || "info",
        unread: !n.is_read,
        time: n.timestamp ? new Date(n.timestamp).toLocaleString() : "",
      }));
      renderNotifications();
      updateNotifBadges();
    } catch (_) {}
  }

  function updateNotifBadges() {
    const unread = extState.notifications.filter((n) => n.unread).length;
    [$("notifBadge"), $("topNotifBadge")].forEach((b) => {
      if (!b) return;
      b.textContent = unread;
      b.style.display = unread > 0 ? "inline-block" : "none";
      b.classList.toggle("show", unread > 0);
    });
  }

  function renderNotifications(filter = "all") {
    const list = $("notifsList");
    if (!list) return;
    let items = extState.notifications;
    if (filter === "critical") items = items.filter((n) => n.severity === "critical");
    else if (filter === "warning") items = items.filter((n) => n.severity === "warning");
    else if (filter === "unread") items = items.filter((n) => n.unread);

    if (!items.length) {
      list.innerHTML = `<div style="text-align:center; padding:32px; color:var(--muted); font-size:12px;">No notifications in this view.</div>`;
      return;
    }

    list.innerHTML = items.map((n) => {
      const icon = n.severity === "critical" ? "🚨" : n.severity === "warning" ? "⚠️" : "ℹ️";
      return `
        <div class="notif-item ${n.unread ? "unread" : ""} notif-severity-${n.severity}" data-id="${n.id}">
          <div class="notif-icon">${icon}</div>
          <div class="notif-content">
            <div style="display:flex; justify-content:space-between; align-items:center;">
              <div class="notif-title">${escapeHtml(n.title)}</div>
              <span class="badge ${n.severity === "critical" ? "badge-red" : n.severity === "warning" ? "badge-amber" : "badge-blue"}">${escapeHtml(n.severity.toUpperCase())}</span>
            </div>
            <div class="notif-msg">${escapeHtml(n.message)}</div>
            <div class="notif-time">${escapeHtml(n.time)}</div>
          </div>
          <button class="btn btn-outline btn-xs btn-dismiss-notif" data-id="${n.id}" title="Delete">✕</button>
        </div>`;
    }).join("");

    list.querySelectorAll(".notif-item").forEach((el) => {
      el.addEventListener("click", async (e) => {
        if (e.target.closest(".btn-dismiss-notif")) return;
        const id = Number(el.dataset.id);
        const item = extState.notifications.find((x) => x.id === id);
        if (item && item.unread) {
          item.unread = false;
          renderNotifications(filter);
          updateNotifBadges();
          if (extState.backendOnline) apiFetch(`/api/notifications/${id}/read`, { method: "PATCH" }).catch(() => {});
        }
      });
    });

    list.querySelectorAll(".btn-dismiss-notif").forEach((btn) => {
      btn.addEventListener("click", async (e) => {
        e.stopPropagation();
        const id = Number(btn.dataset.id);
        extState.notifications = extState.notifications.filter((x) => x.id !== id);
        renderNotifications(filter);
        updateNotifBadges();
        if (extState.backendOnline) apiFetch(`/api/notifications/${id}`, { method: "DELETE" }).catch(() => {});
      });
    });
  }

  function initNotifications() {
    renderNotifications();
    $("btnMarkAllNotifsRead")?.addEventListener("click", async () => {
      extState.notifications.forEach((n) => (n.unread = false));
      renderNotifications();
      updateNotifBadges();
      if (extState.backendOnline) {
        await apiFetch(`/api/notifications/read-all?farm_id=${encodeURIComponent(extState.activeFarmId)}`, { method: "PATCH" }).catch(() => {});
      }
      toast("All notifications marked as read");
    });

    $("btnClearAllNotifs")?.addEventListener("click", async () => {
      extState.notifications = [];
      renderNotifications();
      updateNotifBadges();
      if (extState.backendOnline) {
        await apiFetch(`/api/notifications/clear?farm_id=${encodeURIComponent(extState.activeFarmId)}`, { method: "DELETE" }).catch(() => {});
      }
      toast("Notifications cleared");
    });

    document.querySelectorAll(".notif-filter-btn").forEach((btn) => {
      btn.addEventListener("click", () => {
        document.querySelectorAll(".notif-filter-btn").forEach((b) => b.classList.remove("active"));
        btn.classList.add("active");
        renderNotifications(btn.dataset.filter);
      });
    });
  }

  // ── FARM MANAGEMENT ─────────────────────────────────────────────────────────
  async function syncFarmsFromBackend() {
    if (!extState.backendOnline) return;
    try {
      const res = await apiFetch("/api/farms");
      if (!res.ok) return;
      const data = await res.json();
      extState.farms = data.farms || [];
      if (extState.farms.length && !extState.farms.some((f) => f.id === extState.activeFarmId)) {
        extState.activeFarmId = extState.farms[0].id;
        localStorage.setItem(CONFIG.STORAGE_KEYS.ACTIVE_FARM, extState.activeFarmId);
      }
      renderFarmsGrid();
      updateActiveFarmDisplay();
    } catch (_) {}
  }

  function updateActiveFarmDisplay() {
    const farm = extState.farms.find((f) => f.id === extState.activeFarmId) || extState.farms[0];
    if (!farm) return;
    if ($("topFarmName")) $("topFarmName").textContent = farm.name.split("—")[0].trim();
    if ($("sidebarFarmTag")) $("sidebarFarmTag").textContent = farm.name;
    if (farm.slope_angle != null) {
      if ($("cropAngle")) $("cropAngle").value = farm.slope_angle;
      if ($("cropAngleOut")) $("cropAngleOut").textContent = `${farm.slope_angle}°`;
      if ($("terrainAngle")) $("terrainAngle").value = farm.slope_angle;
      if ($("terrainAngleOut")) $("terrainAngleOut").textContent = `${farm.slope_angle}°`;
      updateTerrainErosionAndMap(farm.lat || 12.4244, farm.lon || 75.7382, farm.slope_angle);
    }
    if (farm.soil_type && $("soilType")) {
      const opts = Array.from($("soilType").options).map((o) => o.value);
      if (opts.includes(farm.soil_type)) $("soilType").value = farm.soil_type;
    }
  }

  function renderFarmsGrid() {
    const grid = $("farmsGrid");
    if (!grid) return;
    if (!extState.farms.length) {
      grid.innerHTML = `<div class="card panel">No farms loaded yet. Start the backend server to persist plots.</div>`;
      return;
    }
    grid.innerHTML = extState.farms.map((f) => {
      const isActive = f.id === extState.activeFarmId;
      const cropText = f.primary_crop || "Mixed Crops";
      return `
        <div class="farm-card card" style="${isActive ? "border:2px solid var(--leaf);background:linear-gradient(135deg,var(--white),var(--mint2));" : ""}">
          <div class="farm-card-icon">${cropText.toLowerCase().includes("tea") ? "🍃" : cropText.toLowerCase().includes("coffee") ? "☕" : "🏡"}</div>
          <div style="flex:1">
            <div style="display:flex;justify-content:space-between;align-items:flex-start;">
              <h3 style="font-size:14px;font-weight:800;color:var(--ink);">${escapeHtml(f.name)}</h3>
              ${isActive ? '<span class="badge badge-green">ACTIVE PLOT</span>' : ""}
            </div>
            <p style="font-size:11px;color:var(--muted);margin:3px 0 8px;">📍 ${escapeHtml(f.location || "Hill Region")} · Alt: ${f.altitude || 1100}m</p>
            <div class="farm-card-meta">
              <span class="badge badge-gray">📐 ${f.area_ha || 2.0} ha</span>
              <span class="badge ${(f.slope_angle || 0) > 20 ? "badge-amber" : "badge-blue"}">⛰ ${f.slope_angle || 15}° Incline</span>
              <span class="badge badge-gray">🪨 ${escapeHtml(f.soil_type || "Loamy")}</span>
              <span class="badge badge-green">🌱 ${escapeHtml(cropText)}</span>
            </div>
            <div style="display:flex;gap:8px;margin-top:14px;">
              ${!isActive ? `<button class="btn btn-primary btn-sm btn-select-farm" data-id="${escapeHtml(f.id)}">Select as Active</button>` : '<button class="btn btn-secondary btn-sm" disabled>Selected</button>'}
              ${f.id !== "default" ? `<button class="btn btn-outline btn-sm btn-delete-farm" data-id="${escapeHtml(f.id)}" title="Delete Plot">🗑</button>` : ""}
            </div>
          </div>
        </div>`;
    }).join("");

    grid.querySelectorAll(".btn-select-farm").forEach((btn) => {
      btn.addEventListener("click", () => {
        extState.activeFarmId = btn.dataset.id;
        localStorage.setItem(CONFIG.STORAGE_KEYS.ACTIVE_FARM, extState.activeFarmId);
        renderFarmsGrid();
        updateActiveFarmDisplay();
        syncNotificationsFromBackend();
        loadIrrigationHistory();
        toast("Active farm plot switched");
      });
    });

    grid.querySelectorAll(".btn-delete-farm").forEach((btn) => {
      btn.addEventListener("click", async () => {
        const id = btn.dataset.id;
        if (extState.backendOnline) {
          const r = await apiFetch(`/api/farms/${encodeURIComponent(id)}`, { method: "DELETE" });
          if (r.ok) await syncFarmsFromBackend();
        }
      });
    });
  }

  function initFarmManagement() {
    $("btnOpenAddFarmModal")?.addEventListener("click", () => {
      if ($("farmModal")) $("farmModal").style.display = "flex";
    });
    $("btnCloseFarmModal")?.addEventListener("click", () => {
      if ($("farmModal")) $("farmModal").style.display = "none";
    });
    $("btnSaveFarm")?.addEventListener("click", async () => {
      const name = $("farmNameInput")?.value.trim();
      if (!name) return toast("Please enter a farm name");
      const payload = {
        name,
        location: $("farmLocInput")?.value.trim() || "Highland Region",
        area_ha: parseFloat($("farmAreaInput")?.value) || 2.0,
        slope_angle: parseFloat($("farmSlopeInput")?.value) || 15,
        soil_type: $("farmSoilSelect")?.value || "Loamy",
        primary_crop: $("farmCropInput")?.value.trim() || "Mixed Hill Crops",
      };
      if (extState.backendOnline) {
        const res = await apiFetch("/api/farms", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify(payload),
        });
        if (res.ok) {
          const data = await res.json();
          extState.activeFarmId = data.farm_id;
          localStorage.setItem(CONFIG.STORAGE_KEYS.ACTIVE_FARM, extState.activeFarmId);
          await syncFarmsFromBackend();
          if ($("farmModal")) $("farmModal").style.display = "none";
          toast(`Farm "${name}" saved to database`);
        }
      } else {
        toast("Start FastAPI backend to save new farms persistently.");
      }
    });
  }

  // ── ML CROP PREDICTION & MODEL ANALYTICS ────────────────────────────────────
  async function loadModelAnalytics() {
    if (!extState.backendOnline) return;
    try {
      const [infoRes, histRes] = await Promise.all([
        apiFetch("/api/predict/model-info"),
        apiFetch(`/api/predict/history?farm_id=${encodeURIComponent(extState.activeFarmId)}&limit=8`),
      ]);
      if (infoRes.ok) {
        const info = await infoRes.json();
        const best = info.best_model || {};
        if ($("mlModelTitle")) $("mlModelTitle").textContent = `${info.model_name || "ML"} Classifier (${info.num_classes || 10} Hill Crops, ${info.dataset_size || 800} ICAR Rows)`;
        if ($("mlModelSubtitle")) $("mlModelSubtitle").textContent = `Trained ${info.training_date || ""} · F1: ${((best.f1_score || 0) * 100).toFixed(2)}% · 5-Fold CV: ${((best.cv_mean || 0) * 100).toFixed(2)}%`;
        if ($("mlModelAcc")) $("mlModelAcc").textContent = `${((best.accuracy || 0) * 100).toFixed(2)}%`;
        if ($("statModelAcc")) $("statModelAcc").textContent = `${((best.accuracy || 0) * 100).toFixed(2)}%`;

        if ($("mlComparisonTableWrap") && Array.isArray(info.model_comparison)) {
          $("mlComparisonTableWrap").innerHTML = `
            <div style="font-weight:700;margin-bottom:6px;">Model Comparison (Train / Test / 5-Fold CV)</div>
            <table><thead><tr><th>Model</th><th>Test Acc</th><th>Train Acc</th><th>CV Mean</th></tr></thead><tbody>
              ${info.model_comparison.map((m) => `<tr><td><strong>${escapeHtml(m.name)}</strong></td><td>${(m.test_accuracy * 100).toFixed(2)}%</td><td>${(m.train_accuracy * 100).toFixed(2)}%</td><td>${(m.cv_mean * 100).toFixed(2)}%</td></tr>`).join("")}
            </tbody></table>`;
        }

        if ($("mlFeatureImportanceWrap") && info.feature_importance) {
          const entries = Object.entries(info.feature_importance).sort((a, b) => b[1] - a[1]);
          $("mlFeatureImportanceWrap").innerHTML = `<div style="font-weight:700;font-size:11px;margin-bottom:6px;">Feature Importance</div>` +
            entries.map(([k, v]) => `
              <div style="display:flex;align-items:center;gap:8px;font-size:11px;margin:4px 0;">
                <span style="width:95px;color:var(--muted);">${escapeHtml(k)}</span>
                <div class="metric-bar track" style="flex:1;height:6px;"><div class="metric-bar-fill bar-green" style="width:${Math.min(100, v * 250)}%;"></div></div>
                <strong style="width:45px;text-align:right;">${(v * 100).toFixed(1)}%</strong>
              </div>`).join("");
        }
      }
      if (histRes.ok && $("mlCropHistoryWrap")) {
        const h = await histRes.json();
        const rows = h.predictions || [];
        $("mlCropHistoryWrap").innerHTML = rows.length
          ? `<div style="font-weight:700;font-size:11px;margin:10px 0 6px;">Recent Saved Predictions</div>` +
            rows.slice(0, 5).map((r) => `<div style="font-size:11px;color:var(--muted);padding:4px 0;border-bottom:1px solid var(--line);">
              ${new Date(r.timestamp).toLocaleString()} — <strong>${escapeHtml(r.top_crop)}</strong> (pH ${r.ph}, Slope ${r.slope_angle}°, ${escapeHtml(r.soil_type)})
            </div>`).join("")
          : "";
      }
    } catch (_) {}
  }

  function initMlPrediction() {
    const rainSelect = $("annualRain");
    const rainMmInput = $("annualRainMm");
    rainSelect?.addEventListener("change", () => {
      if (!rainMmInput) return;
      if (rainSelect.value === "high") rainMmInput.value = 2100;
      else if (rainSelect.value === "medium") rainMmInput.value = 1100;
      else rainMmInput.value = 550;
    });

    ["cropN", "cropP", "cropK"].forEach((id) => {
      const el = $(id);
      const out = $(`${id}Out`);
      el?.addEventListener("input", () => { if (out) out.textContent = el.value; });
    });

    const btnMl = $("btnMlPredict");
    btnMl?.addEventListener("click", async () => {
      const N = parseFloat($("cropN")?.value ?? 60);
      const P = parseFloat($("cropP")?.value ?? 40);
      const K = parseFloat($("cropK")?.value ?? 45);
      const ph = parseFloat($("ph")?.value ?? 6.0);
      const slope_angle = parseFloat($("cropAngle")?.value ?? 15);
      const soil_type = $("soilType")?.value || "Loamy";
      const rainfall = parseFloat($("annualRainMm")?.value ?? 1800);
      const s = window.hillFarm?.state || {};
      const temperature = parseFloat(s.temp ?? 22);
      const humidity = parseFloat(s.humidity ?? 78);

      btnMl.disabled = true;
      btnMl.innerHTML = `<span class="loading-spinner"></span> Predicting with Random Forest...`;

      try {
        const res = await apiFetch("/api/predict", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({
            N, P, K, temperature, humidity, ph, rainfall, slope_angle, soil_type,
            farm_id: extState.activeFarmId,
          }),
        });
        if (!res.ok) {
          const err = await res.json().catch(() => ({}));
          throw new Error(err.detail || `HTTP ${res.status}`);
        }
        const data = await res.json();
        extState.lastRecommendedCrop = data.top_crop;
        renderMlResults(data);
        loadModelAnalytics();
        toast(`ML Prediction: Best match is ${data.top_crop} (${data.top5?.[0]?.score || 0}%)`);
      } catch (e) {
        toast(`Backend ML unavailable (${e.message}). Running local rule shortlist.`);
        window.hillFarm?.recommend?.();
      } finally {
        btnMl.disabled = false;
        btnMl.innerHTML = `🤖 Run ML Crop Prediction (Top 5)`;
      }
    });
  }

  function renderMlResults(data) {
    const warnEl = $("cropValidationWarnings");
    if (warnEl) {
      const warns = data.validation_warnings || [];
      warnEl.innerHTML = warns.length
        ? `<div class="notice" style="background:var(--amber-bg);border-color:#f0cf91;color:#8a5600;">⚠<div><b>Input Validation Advisories</b>${warns.map((w) => `<p>• ${escapeHtml(w)}</p>`).join("")}</div></div>`
        : "";
    }

    const container = $("cropResults");
    if (!container) return;
    const top5 = data.top5 || [];
    container.innerHTML = top5.map((c, idx) => `
      <div class="crop-card ${idx === 0 ? "crop-rank" : ""}">
        ${idx === 0 ? '<span class="rank-1-badge">★ BEST CROP MATCH</span>' : ""}
        <div class="crop-emoji">${c.emoji || "🌱"}</div>
        <div style="flex:1;">
          <div style="display:flex;justify-content:space-between;align-items:center;gap:8px;flex-wrap:wrap;">
            <h3 style="text-transform:capitalize;">#${c.rank} ${escapeHtml(c.crop)}</h3>
            <span class="badge ${idx === 0 ? "badge-green" : "badge-blue"}">${escapeHtml(c.best_season || "")} · Water: ${escapeHtml(c.water_need || "")}</span>
          </div>
          <p>${escapeHtml(c.description || "")}</p>
          <p style="margin-top:4px;font-size:11px;color:var(--ink2);"><strong>Why:</strong> ${escapeHtml(c.explanation || "")}</p>
          <div class="crop-tags">
            <span class="badge badge-gray">Soil: ${escapeHtml(c.soil_suitability || "—")}</span>
            <span class="badge badge-gray">Climate: ${escapeHtml(c.climate_suitability || "—")}</span>
            <span class="badge badge-gray">Rain: ${escapeHtml(c.rainfall_compatibility || "—")}</span>
            <span class="badge ${String(c.slope_compatibility || "").includes("Exceeds") ? "badge-red" : "badge-blue"}">Slope: ${escapeHtml(c.slope_compatibility || "—")}</span>
          </div>
        </div>
        <div class="crop-score">
          <strong>${c.score}%</strong>
          <small>PROBABILITY</small>
        </div>
      </div>`).join("");

    if ($("cropCount")) $("cropCount").textContent = `Top ${top5.length} (${data.model_name})`;
    if ($("cropSub")) $("cropSub").textContent = `${data.source} · Soil: ${data.normalized_soil_type || ""} · Accuracy: ${data.model_accuracy ? (data.model_accuracy * 100).toFixed(2) + "%" : "N/A"}`;
  }

  // ── PLANT DISEASE DETECTION ─────────────────────────────────────────────────
  async function loadDiseaseHistory() {
    if (!extState.backendOnline) return;
    try {
      const res = await apiFetch(`/api/disease/history?farm_id=${encodeURIComponent(extState.activeFarmId)}`);
      if (!res.ok) return;
      const data = await res.json();
      extState.diseaseHistory = (data.detections || []).map((d) => ({
        date: d.timestamp ? new Date(d.timestamp).toLocaleString() : "",
        crop: d.image_filename || "Leaf Sample",
        condition: d.predicted_disease,
        severity: d.status || "info",
        confidence: d.confidence,
      }));
      renderDiseaseHistory();
    } catch (_) {}
  }

  function renderDiseaseHistory() {
    const tbody = $("diseaseHistoryRows");
    if (!tbody) return;
    if (!extState.diseaseHistory.length) {
      tbody.innerHTML = `<tr><td colspan="5" style="text-align:center;padding:18px;color:var(--muted);">No scans recorded yet.</td></tr>`;
      return;
    }
    tbody.innerHTML = extState.diseaseHistory.map((row) => {
      const sevClass = row.severity === "critical" ? "badge-red" : row.severity === "high" || row.severity === "medium" ? "badge-amber" : "badge-green";
      return `<tr>
        <td><b>${escapeHtml(row.date)}</b></td>
        <td>${escapeHtml(row.crop)}</td>
        <td><strong>${escapeHtml(row.condition)}</strong></td>
        <td><span class="badge ${sevClass}">${escapeHtml(String(row.severity).toUpperCase())}</span></td>
        <td>${row.confidence}%</td>
      </tr>`;
    }).join("");
  }

  function initDiseaseDetection() {
    const dropZone = $("diseaseDropZone");
    const fileInput = $("diseaseFileInput");
    const previewWrap = $("diseasePreviewWrap");
    const resultCard = $("diseaseResultCard");
    if (!dropZone || !fileInput) return;

    dropZone.addEventListener("click", () => fileInput.click());
    dropZone.addEventListener("dragover", (e) => { e.preventDefault(); dropZone.classList.add("drag-over"); });
    dropZone.addEventListener("dragleave", () => dropZone.classList.remove("drag-over"));
    dropZone.addEventListener("drop", (e) => {
      e.preventDefault();
      dropZone.classList.remove("drag-over");
      if (e.dataTransfer.files?.[0]) handleDiseaseFile(e.dataTransfer.files[0]);
    });
    fileInput.addEventListener("change", () => {
      if (fileInput.files?.[0]) handleDiseaseFile(fileInput.files[0]);
    });

    // Real camera modal for capturing leaf photographs
    $("btnDiseaseCam")?.addEventListener("click", async () => {
      const modal = $("diseaseCamModal");
      const video = $("diseaseCamVideo");
      if (!modal || !video || !navigator.mediaDevices?.getUserMedia) {
        fileInput.setAttribute("capture", "environment");
        fileInput.click();
        return;
      }
      try {
        extState.diseaseCamStream = await navigator.mediaDevices.getUserMedia({ video: { facingMode: { ideal: "environment" } }, audio: false });
        video.srcObject = extState.diseaseCamStream;
        modal.style.display = "flex";
      } catch (_) {
        toast("Camera unavailable — opening image file picker.");
        fileInput.click();
      }
    });

    const closeCam = () => {
      if (extState.diseaseCamStream) {
        extState.diseaseCamStream.getTracks().forEach((t) => t.stop());
        extState.diseaseCamStream = null;
      }
      if ($("diseaseCamModal")) $("diseaseCamModal").style.display = "none";
    };
    $("closeDiseaseCamModal")?.addEventListener("click", closeCam);
    $("btnDiseaseCaptureSnap")?.addEventListener("click", () => {
      const video = $("diseaseCamVideo");
      const canvas = $("diseaseCamCanvas");
      if (!video || !canvas) return;
      canvas.width = video.videoWidth || 640;
      canvas.height = video.videoHeight || 480;
      canvas.getContext("2d").drawImage(video, 0, 0, canvas.width, canvas.height);
      canvas.toBlob((blob) => {
        if (!blob) return;
        const f = new File([blob], `leaf-capture-${Date.now()}.jpg`, { type: "image/jpeg" });
        const dt = new DataTransfer();
        dt.items.add(f);
        fileInput.files = dt.files;
        handleDiseaseFile(f);
        closeCam();
      }, "image/jpeg", 0.9);
    });

    $("btnResetDisease")?.addEventListener("click", () => {
      fileInput.value = "";
      if (previewWrap) previewWrap.style.display = "none";
      if (resultCard) resultCard.style.display = "none";
      dropZone.style.display = "block";
    });

    $("btnRunDiseaseAnalysis")?.addEventListener("click", runDiseaseAnalysis);
    renderDiseaseHistory();
  }

  function handleDiseaseFile(file) {
    if (!file.type.startsWith("image/")) return toast("Please select an image file (JPG/PNG/WEBP)");
    const reader = new FileReader();
    reader.onload = (e) => {
      if ($("diseaseImgPreview")) $("diseaseImgPreview").src = e.target.result;
      if ($("diseasePreviewWrap")) $("diseasePreviewWrap").style.display = "block";
      if ($("diseaseDropZone")) $("diseaseDropZone").style.display = "none";
    };
    reader.readAsDataURL(file);
  }

  async function runDiseaseAnalysis() {
    const fileInput = $("diseaseFileInput");
    const btn = $("btnRunDiseaseAnalysis");
    if (!fileInput?.files?.[0]) return toast("Upload or capture a leaf image first");
    if (!extState.backendOnline) return toast("Backend server must be running for disease inspection.");

    btn.disabled = true;
    btn.innerHTML = `<span class="loading-spinner"></span> Inspecting Leaf Image...`;

    try {
      const formData = new FormData();
      formData.append("file", fileInput.files[0]);
      const res = await apiFetch(`/api/disease/detect?farm_id=${encodeURIComponent(extState.activeFarmId)}`, {
        method: "POST",
        body: formData,
      });
      if (!res.ok) throw new Error(`HTTP ${res.status}`);
      const data = await res.json();
      const r = data.result;

      if ($("diseaseResultCard")) $("diseaseResultCard").style.display = "block";
      if ($("diseaseName")) $("diseaseName").textContent = `${r.disease} (${data.mode})`;
      if ($("diseasePathogen")) $("diseasePathogen").textContent = r.pathogen || "Color Heuristic Analysis";
      if ($("diseaseEmoji")) $("diseaseEmoji").textContent = r.emoji || "🔬";
      if ($("diseaseConfScore")) $("diseaseConfScore").textContent = `${r.confidence}% Heuristic Score`;
      if ($("diseaseConfBar")) $("diseaseConfBar").style.width = `${Math.min(100, r.confidence)}%`;
      if ($("diseaseSevBadge")) {
        $("diseaseSevBadge").textContent = String(r.severity || "info").toUpperCase();
        $("diseaseSevBadge").className = `badge ${r.severity === "critical" ? "badge-red" : r.severity === "high" || r.severity === "medium" ? "badge-amber" : "badge-green"}`;
      }
      if ($("diseaseSymptoms")) $("diseaseSymptoms").textContent = `${r.description} — ${data.disclaimer}`;
      if ($("diseaseTreatment")) $("diseaseTreatment").textContent = r.treatment;
      if ($("diseasePrevention")) $("diseasePrevention").textContent = r.prevention;

      await loadDiseaseHistory();
      await syncNotificationsFromBackend();
    } catch (e) {
      toast(`Disease analysis failed: ${e.message}`);
    } finally {
      btn.disabled = false;
      btn.innerHTML = `⚡ Analyze Plant Health`;
    }
  }

  // ── SMART IRRIGATION & HARDWARE SAFETY ──────────────────────────────────────
  async function evaluateBackendIrrigation() {
    const s = window.hillFarm?.state || {};
    const crop = $("irrigationCropSelect")?.value || extState.lastRecommendedCrop || "coffee";
    const autoMode = $("autoModeToggle")?.value === "auto";
    const autoConfirmed = Boolean($("autoModeConfirm")?.checked);
    const maxRuntime = parseInt($("maxRuntimeInput")?.value || "15", 10);
    const source = s.dataSource || "SIMULATED";

    if (!extState.backendOnline) return null;
    try {
      const res = await apiFetch("/api/irrigation/decision", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          moisture: Number(s.moisture ?? 61),
          rainfall_forecast: Number(s.rain ?? 0),
          rain_detected: Boolean(s.rainDetected),
          crop,
          source,
          farm_id: extState.activeFarmId,
          temperature: Number(s.temp ?? 24),
          auto_mode: autoMode,
          auto_confirmed: autoConfirmed,
          max_runtime_minutes: Math.min(30, Math.max(1, maxRuntime)),
        }),
      });
      if (!res.ok) return null;
      const d = await res.json();
      if ($("decision")) $("decision").textContent = d.decision;
      if ($("decisionText")) $("decisionText").textContent = d.reason;
      if ($("waterEstText")) $("waterEstText").textContent = `${d.estimated_water_liters} L (max ${d.max_runtime_minutes}m)`;
      if ($("irrigationSafetyBanner")) {
        $("irrigationSafetyBanner").innerHTML = (d.safety_warnings || []).map((w) => `<div>• ${escapeHtml(w)}</div>`).join("") || "✅ Hardware & weather safety checks passed.";
      }
      if ($("pumpModeBadge")) {
        $("pumpModeBadge").textContent = d.pump_safe_to_activate ? "LIVE HARDWARE ARMED" : d.is_simulated ? "SIMULATION GUARD (PUMP LOCKED)" : "SAFETY HOLD";
        $("pumpModeBadge").className = `badge ${d.pump_safe_to_activate ? "badge-green" : "badge-amber"}`;
      }
      return d;
    } catch (_) {
      return null;
    }
  }

  async function loadIrrigationHistory() {
    if (!extState.backendOnline) return;
    try {
      const res = await apiFetch(`/api/irrigation/history?farm_id=${encodeURIComponent(extState.activeFarmId)}`);
      if (!res.ok) return;
      const data = await res.json();
      if ($("totalWaterUsedBadge")) $("totalWaterUsedBadge").textContent = `${data.total_water_liters_est || 0} L Logged`;
      const tbody = $("irrigationHistoryRows");
      if (!tbody) return;
      const rows = data.history || [];
      tbody.innerHTML = rows.length
        ? rows.map((r) => `<tr>
            <td>${r.timestamp ? new Date(r.timestamp).toLocaleString() : ""}</td>
            <td><strong>${escapeHtml(r.action)}</strong></td>
            <td>${escapeHtml(r.mode)}</td>
            <td>${r.moisture_at_action}%</td>
            <td>${r.duration_minutes} min</td>
            <td>${r.water_liters_est} L</td>
            <td>${escapeHtml(r.reason || "")}</td>
          </tr>`).join("")
        : `<tr><td colspan="7">No irrigation events logged yet.</td></tr>`;
    } catch (_) {}
  }

  function initPumpControls() {
    const pumpBtn = $("btnPumpToggle");
    const emergencyBtn = $("btnEmergencyShutoff");
    const statusText = $("pumpStatusText");
    const autoToggle = $("autoModeToggle");
    const autoBox = $("autoConfirmBox");

    autoToggle?.addEventListener("change", () => {
      if (autoBox) autoBox.style.display = autoToggle.value === "auto" ? "block" : "none";
      evaluateBackendIrrigation();
    });
    $("autoModeConfirm")?.addEventListener("change", evaluateBackendIrrigation);
    $("irrigationCropSelect")?.addEventListener("change", evaluateBackendIrrigation);
    $("btnEvaluateIrrigation")?.addEventListener("click", async () => {
      const d = await evaluateBackendIrrigation();
      if (d) toast(`Irrigation Decision: ${d.decision}`);
    });

    pumpBtn?.addEventListener("click", async () => {
      const s = window.hillFarm?.state || {};
      const source = s.dataSource || "SIMULATED";
      const isLive = source === "LIVE_HARDWARE";
      const autoMode = autoToggle?.value === "auto";
      const crop = $("irrigationCropSelect")?.value || "coffee";
      const maxMin = Math.min(30, Math.max(1, parseInt($("maxRuntimeInput")?.value || "15", 10)));

      if (!extState.pumpRunning) {
        if (!isLive) {
          toast("SAFETY BLOCK: Connect real ESP32 hardware sensors before activating physical pump!");
          return;
        }
        if (s.rainDetected || Number(s.rain) >= 10) {
          toast("RAIN INTERLOCK: Irrigation blocked while rain is detected or >=10mm forecast.");
          return;
        }
        if (autoMode && !$("autoModeConfirm")?.checked) {
          toast("Confirm the automatic safety checkbox before enabling auto irrigation.");
          return;
        }

        // Send HTTP command to ESP32 if WiFi IP configured
        const ip = $("espIpInput")?.value?.trim();
        if (ip) {
          try {
            const url = ip.startsWith("http") ? `${ip}/relay/on` : `http://${ip}/relay/on`;
            await fetch(url, { signal: AbortSignal.timeout(3000) });
          } catch (_) {}
        }

        extState.pumpRunning = true;
        extState.pumpSeconds = 0;
        pumpBtn.classList.add("on");
        pumpBtn.innerHTML = `💧<br><small style="font-size:10px;font-weight:800;">PUMP ON</small>`;
        if (statusText) statusText.textContent = `RUNNING (${autoMode ? "AUTO" : "MANUAL"} · Max ${maxMin}m)`;

        clearInterval(extState.pumpTimer);
        extState.pumpTimer = setInterval(() => {
          extState.pumpSeconds++;
          const mins = Math.floor(extState.pumpSeconds / 60);
          const secs = extState.pumpSeconds % 60;
          if ($("pumpDurationText")) $("pumpDurationText").textContent = `${String(mins).padStart(2, "0")}:${String(secs).padStart(2, "0")}`;
          if (extState.pumpSeconds >= maxMin * 60) {
            pumpBtn.click();
            toast(`Safety max runtime (${maxMin} min) reached — pump stopped.`);
          }
        }, 1000);
        toast("ESP32 Relay Pump ON");
      } else {
        clearInterval(extState.pumpTimer);
        const minsRun = Math.max(1, Math.round(extState.pumpSeconds / 60));
        extState.pumpRunning = false;
        pumpBtn.classList.remove("on");
        pumpBtn.innerHTML = `⭕<br><small style="font-size:10px;font-weight:800;">PUMP OFF</small>`;
        if (statusText) statusText.textContent = "IDLE (Safety Standby)";

        const ip = $("espIpInput")?.value?.trim();
        if (ip) {
          fetch(ip.startsWith("http") ? `${ip}/relay/off` : `http://${ip}/relay/off`, { signal: AbortSignal.timeout(3000) }).catch(() => {});
        }
        if (extState.backendOnline) {
          await apiFetch(`/api/irrigation/log?farm_id=${encodeURIComponent(extState.activeFarmId)}&action=PUMP_STOP&moisture=${s.moisture || 0}&rain=${s.rain || 0}&duration=${minsRun}&mode=${autoMode ? "AUTO" : "MANUAL"}&crop=${crop}&source=${source}&reason=Completed+cycle`, { method: "POST" }).catch(() => {});
          loadIrrigationHistory();
        }
        toast("Pump stopped & logged");
      }
    });

    emergencyBtn?.addEventListener("click", async () => {
      clearInterval(extState.pumpTimer);
      extState.pumpRunning = false;
      if (pumpBtn) {
        pumpBtn.classList.remove("on");
        pumpBtn.innerHTML = `⭕<br><small style="font-size:10px;font-weight:800;">PUMP OFF</small>`;
      }
      if (statusText) statusText.textContent = "EMERGENCY STOP ENGAGED";
      const ip = $("espIpInput")?.value?.trim();
      if (ip) fetch(ip.startsWith("http") ? `${ip}/relay/off` : `http://${ip}/relay/off`, { signal: AbortSignal.timeout(2500) }).catch(() => {});
      if (extState.backendOnline) {
        const m = window.hillFarm?.state?.moisture ?? 0;
        await apiFetch(`/api/irrigation/emergency-stop?farm_id=${encodeURIComponent(extState.activeFarmId)}&moisture=${m}`, { method: "POST" }).catch(() => {});
        loadIrrigationHistory();
        syncNotificationsFromBackend();
      }
      toast("🚨 Emergency Pump Shutdown Triggered");
    });
  }

  // ── HILLSIDE MAP & EROSION RISK ─────────────────────────────────────────────
  function updateTerrainErosionAndMap(lat = 12.4244, lon = 75.7382, slope = 15) {
    const badge = $("erosionRiskBadge");
    if (badge) {
      if (slope > 25) {
        badge.textContent = `Erosion Risk: HIGH (${slope}° Steep Slope — Terraces Required)`;
        badge.className = "badge badge-red";
      } else if (slope >= 10) {
        badge.textContent = `Erosion Risk: MODERATE (${slope}° Slope — Contour Farming)`;
        badge.className = "badge badge-amber";
      } else {
        badge.textContent = `Erosion Risk: LOW (${slope}° Gentle Slope)`;
        badge.className = "badge badge-green";
      }
    }
    if ($("terrainMapCoords")) $("terrainMapCoords").textContent = `Farm Map: ${Number(lat).toFixed(4)}° N, ${Number(lon).toFixed(4)}° E`;
    const frame = $("terrainMapFrame");
    if (frame) {
      const d = 0.03;
      frame.src = `https://www.openstreetmap.org/export/embed.html?bbox=${(lon - d).toFixed(4)}%2C${(lat - d).toFixed(4)}%2C${(lon + d).toFixed(4)}%2C${(lat + d).toFixed(4)}&layer=mapnik&marker=${lat}%2C${lon}`;
    }
  }

  // ── AI FARMING ASSISTANT ────────────────────────────────────────────────────
  async function loadAssistantHistory() {
    if (!extState.backendOnline) return;
    try {
      const res = await apiFetch(`/api/assistant/history?farm_id=${encodeURIComponent(extState.activeFarmId)}&session_id=${encodeURIComponent(extState.chatSessionId)}`);
      if (!res.ok) return;
      const data = await res.json();
      const container = $("chatMessages");
      if (!container || !data.messages?.length) return;
      container.innerHTML = "";
      data.messages.forEach((m) => appendChatMessage(m.role, m.message, m.source));
    } catch (_) {}
  }

  function appendChatMessage(sender, text, source = "") {
    const container = $("chatMessages");
    if (!container) return;
    const div = document.createElement("div");
    div.className = `chat-msg ${sender === "user" ? "user" : ""}`;
    const avatar = sender === "user" ? "👨‍🌾" : "🌱";
    const formatted = escapeHtml(text)
      .replace(/\*\*(.*?)\*\*/g, "<strong>$1</strong>")
      .replace(/\*(.*?)\*/g, "<em>$1</em>")
      .replace(/\n/g, "<br>");
    const srcTag = sender === "assistant" && source ? `<div style="font-size:9px;color:var(--subtle);margin-top:6px;">Source: ${escapeHtml(source)}</div>` : "";
    div.innerHTML = `<div class="chat-avatar">${avatar}</div><div class="chat-bubble">${formatted}${srcTag}</div>`;
    container.appendChild(div);
    container.scrollTop = container.scrollHeight;
  }

  function initAiAssistant() {
    const input = $("chatInput");
    const sendBtn = $("chatSendBtn");
    const clearBtn = $("chatClearBtn");
    if (!input || !sendBtn) return;

    const sendMsg = async () => {
      const q = input.value.trim();
      if (!q) return;
      input.value = "";
      appendChatMessage("user", q);
      const typing = $("chatTyping");
      typing?.classList.add("show");

      const s = window.hillFarm?.state || {};
      const lang = $("langSelect")?.value || "en";
      const context = {
        location: s.locationName,
        moisture: s.moisture,
        temperature: s.temp,
        humidity: s.humidity,
        rainfall: s.rain,
        rain_detected: s.rainDetected,
        slope_angle: Number($("cropAngle")?.value || 15),
        soil_type: $("soilType")?.value || s.soilType,
        last_recommended_crop: extState.lastRecommendedCrop,
      };

      try {
        const res = await apiFetch("/api/assistant/chat", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({
            question: q,
            context,
            farm_id: extState.activeFarmId,
            session_id: extState.chatSessionId,
            language: lang,
          }),
        });
        const data = await res.json();
        typing?.classList.remove("show");
        extState.geminiConfigured = Boolean(data.gemini_configured);
        updateGeminiStatusBadges();
        appendChatMessage("assistant", data.answer || "No response", data.source);
      } catch (_) {
        typing?.classList.remove("show");
        appendChatMessage("assistant", "Backend assistant is unreachable. Ensure FastAPI is running on port 8000.", "OFFLINE");
      }
    };

    sendBtn.addEventListener("click", sendMsg);
    input.addEventListener("keydown", (e) => { if (e.key === "Enter") sendMsg(); });
    clearBtn?.addEventListener("click", async () => {
      if (extState.backendOnline) {
        await apiFetch(`/api/assistant/history?farm_id=${encodeURIComponent(extState.activeFarmId)}&session_id=${encodeURIComponent(extState.chatSessionId)}`, { method: "DELETE" }).catch(() => {});
      }
      if ($("chatMessages")) {
        $("chatMessages").innerHTML = `<div class="chat-msg"><div class="chat-avatar">🌱</div><div class="chat-bubble">Conversation cleared. Ask me anything about your farm's crops, soil, slope, or irrigation!</div></div>`;
      }
    });
    document.querySelectorAll(".assistant-chip").forEach((chip) => {
      chip.addEventListener("click", () => {
        input.value = chip.dataset.query || "";
        sendMsg();
      });
    });
  }

  // ── ANALYTICS & EXPORTS ─────────────────────────────────────────────────────
  async function refreshAnalyticsPage() {
    if (!extState.backendOnline || typeof Chart === "undefined") return;
    const days = extState.analyticsDays;
    const fid = encodeURIComponent(extState.activeFarmId);
    try {
      const [ovRes, sensRes, predRes, irrRes] = await Promise.all([
        apiFetch(`/api/analytics/overview?farm_id=${fid}&days=${days}`),
        apiFetch(`/api/analytics/sensors/chart?farm_id=${fid}&days=${days}&metric=moisture`),
        apiFetch(`/api/analytics/predictions/chart?farm_id=${fid}`),
        apiFetch(`/api/analytics/irrigation/history?farm_id=${fid}&days=${days}`),
      ]);

      if (ovRes.ok) {
        const ov = await ovRes.json();
        const st = ov.sensor_stats || {};
        if ($("statAvgMoisture")) $("statAvgMoisture").textContent = st.avg_moisture != null ? `${st.avg_moisture}%` : "No Data";
        if ($("statTotalRain")) $("statTotalRain").textContent = `${st.total_rainfall ?? 0} mm`;
        if ($("statWaterEst")) $("statWaterEst").textContent = `${ov.total_water_liters_est ?? 0} L`;
      }

      if (sensRes.ok && $("analyticsTrendChart")) {
        const sData = await sensRes.json();
        const pts = sData.data || [];
        extState.trendChart?.destroy();
        extState.trendChart = new Chart($("analyticsTrendChart").getContext("2d"), {
          type: "line",
          data: {
            labels: pts.length ? pts.map((p) => p.time.slice(5)) : ["No Readings Yet"],
            datasets: [
              { label: "Moisture (%)", data: pts.map((p) => p.moisture), borderColor: "#4caf7a", tension: 0.3 },
              { label: "Temp (°C)", data: pts.map((p) => p.temperature), borderColor: "#d4820a", tension: 0.3 },
              { label: "Humidity (%)", data: pts.map((p) => p.humidity), borderColor: "#2563a8", tension: 0.3 },
            ],
          },
          options: { responsive: true, maintainAspectRatio: false },
        });
      }

      if (predRes.ok && $("cropDistributionChart")) {
        const pData = await predRes.json();
        const rows = pData.data || [];
        extState.cropChart?.destroy();
        extState.cropChart = new Chart($("cropDistributionChart").getContext("2d"), {
          type: "doughnut",
          data: {
            labels: rows.length ? rows.map((r) => r.top_crop) : ["No Predictions Yet"],
            datasets: [{ data: rows.length ? rows.map((r) => r.count) : [1], backgroundColor: ["#1e5c3f", "#4caf7a", "#d4820a", "#2563a8", "#7c3aed", "#0d9488"] }],
          },
          options: { responsive: true, maintainAspectRatio: false },
        });
      }

      if (irrRes.ok && $("irrigationChart")) {
        const iData = await irrRes.json();
        const rows = (iData.history || []).slice().reverse();
        extState.irrigChart?.destroy();
        extState.irrigChart = new Chart($("irrigationChart").getContext("2d"), {
          type: "bar",
          data: {
            labels: rows.length ? rows.map((r) => (r.timestamp || "").slice(5, 16)) : ["No Events"],
            datasets: [{ label: "Est. Water (L)", data: rows.length ? rows.map((r) => r.water_liters_est || 0) : [0], backgroundColor: "#2563a8" }],
          },
          options: { responsive: true, maintainAspectRatio: false },
        });
      }
    } catch (_) {}
  }

  function initAnalyticsAndExports() {
    document.querySelectorAll(".analytics-period-btn").forEach((btn) => {
      btn.addEventListener("click", () => {
        document.querySelectorAll(".analytics-period-btn").forEach((b) => b.classList.remove("active"));
        btn.classList.add("active");
        extState.analyticsDays = parseInt(btn.dataset.days || "7", 10);
        refreshAnalyticsPage();
      });
    });

    const triggerDownload = (fmt) => {
      if (!extState.backendOnline) return toast("Backend offline — use Session CSV export below.");
      const url = `${extState.apiUrl}/api/analytics/export/${fmt}?farm_id=${encodeURIComponent(extState.activeFarmId)}&days=${extState.analyticsDays}`;
      window.open(url, "_blank");
    };
    $("exportCsvBtn")?.addEventListener("click", () => triggerDownload("csv"));
    $("exportExcelBtn")?.addEventListener("click", () => triggerDownload("excel"));
    $("exportPdfBtn")?.addEventListener("click", () => triggerDownload("pdf"));
  }

  // ── AUTH & SETTINGS ─────────────────────────────────────────────────────────
  async function refreshAuthStatus() {
    if (!extState.authToken || !extState.backendOnline) return;
    try {
      const res = await apiFetch("/api/auth/me");
      if (res.ok) {
        const data = await res.json();
        if ($("authStatusBadge")) { $("authStatusBadge").textContent = "Authenticated"; $("authStatusBadge").className = "badge badge-green"; }
        if ($("authUserPanel")) $("authUserPanel").style.display = "block";
        if ($("authFormsWrap")) $("authFormsWrap").style.display = "none";
        if ($("authUserDisplay")) $("authUserDisplay").textContent = `Signed in as ${data.user.username} (${data.user.email})`;
      } else {
        extState.authToken = "";
        localStorage.removeItem(CONFIG.STORAGE_KEYS.AUTH_TOKEN);
      }
    } catch (_) {}
  }

  function initSettingsAndHardware() {
    if ($("settingsApiUrl")) $("settingsApiUrl").value = extState.apiUrl;

    $("btnToggleRegister")?.addEventListener("click", () => {
      extState.isRegisterMode = !extState.isRegisterMode;
      if ($("authEmailGroup")) $("authEmailGroup").style.display = extState.isRegisterMode ? "block" : "none";
      if ($("btnLogin")) $("btnLogin").textContent = extState.isRegisterMode ? "✓ Register Account" : "🔑 Sign In";
      if ($("btnToggleRegister")) $("btnToggleRegister").textContent = extState.isRegisterMode ? "Back to Sign In" : "Create Account";
    });

    $("btnLogin")?.addEventListener("click", async () => {
      const username = $("authUsername")?.value.trim();
      const email = $("authEmail")?.value.trim();
      const password = $("authPassword")?.value;
      if (!username || !password) return toast("Enter username and password");
      const endpoint = extState.isRegisterMode ? "/api/auth/register" : "/api/auth/login";
      const body = extState.isRegisterMode ? { username, email, password } : { username, password };
      try {
        const res = await apiFetch(endpoint, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) });
        const data = await res.json();
        if (!res.ok) return toast(data.detail || "Authentication failed");
        extState.authToken = data.access_token;
        localStorage.setItem(CONFIG.STORAGE_KEYS.AUTH_TOKEN, extState.authToken);
        await refreshAuthStatus();
        toast(`Welcome, ${data.user.username}!`);
      } catch (e) {
        toast("Auth error: " + e.message);
      }
    });

    $("btnLogout")?.addEventListener("click", () => {
      extState.authToken = "";
      localStorage.removeItem(CONFIG.STORAGE_KEYS.AUTH_TOKEN);
      if ($("authStatusBadge")) { $("authStatusBadge").textContent = "Guest Session"; $("authStatusBadge").className = "badge badge-gray"; }
      if ($("authUserPanel")) $("authUserPanel").style.display = "none";
      if ($("authFormsWrap")) $("authFormsWrap").style.display = "block";
      toast("Signed out");
    });

    $("btnTestApi")?.addEventListener("click", async () => {
      const url = ($("settingsApiUrl")?.value || "").trim().replace(/\/+$/, "");
      extState.apiUrl = url;
      localStorage.setItem(CONFIG.STORAGE_KEYS.API_URL, url);
      await checkBackendHealth();
      toast(extState.backendOnline ? "Connected to FastAPI backend!" : "Could not reach backend URL");
    });

    $("btnSaveCalibration")?.addEventListener("click", () => {
      const cal = {
        dry: parseInt($("calibDry")?.value || "3200", 10),
        wet: parseInt($("calibWet")?.value || "1450", 10),
        tempOffset: parseFloat($("calibTemp")?.value || "0"),
      };
      localStorage.setItem(CONFIG.STORAGE_KEYS.CALIBRATION, JSON.stringify(cal));
      toast("Sensor calibration offsets saved.");
    });

    $("btnExportBackup")?.addEventListener("click", () => {
      const blob = new Blob([JSON.stringify({ app: "HillFarm Smart", exported: new Date().toISOString(), farms: extState.farms, state: window.hillFarm?.state }, null, 2)], { type: "application/json" });
      const a = document.createElement("a");
      a.href = URL.createObjectURL(blob);
      a.download = `hillfarm-backup-${new Date().toISOString().slice(0, 10)}.json`;
      a.click();
    });

    $("btnClearCache")?.addEventListener("click", () => {
      if (confirm("Clear all local browser cache?")) {
        localStorage.clear();
        location.reload();
      }
    });
  }

  // ── TELEMETRY & WEATHER DB SYNC LISTENERS ───────────────────────────────────
  window.addEventListener("hillfarm-reading-saved", async (e) => {
    const s = window.hillFarm?.state;
    if (!s || !extState.backendOnline) return;
    await apiFetch("/api/sensors/readings", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        moisture: s.moisture,
        temperature: s.temp,
        humidity: s.humidity,
        rainfall: s.rain,
        rain_detected: s.rainDetected,
        source: e.detail?.source || s.dataSource || "MANUAL",
        farm_id: extState.activeFarmId,
        location_name: s.locationName,
        lat: s.lat,
        lon: s.lon,
        irrigation_state: s.irrigationState,
        slope_angle: Number($("terrainAngle")?.value || 15),
      }),
    }).catch(() => {});
    syncNotificationsFromBackend();
  });

  window.addEventListener("hillfarm-weather-updated", async (e) => {
    const { loc, current, daily } = e.detail || {};
    if (loc) updateTerrainErosionAndMap(loc.latitude, loc.longitude, Number($("terrainAngle")?.value || 15));
    if (!extState.backendOnline || !current) return;
    await apiFetch("/api/weather/log", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        farm_id: extState.activeFarmId,
        location_name: loc?.name || "Unknown",
        lat: loc?.latitude,
        lon: loc?.longitude,
        temperature: current.temperature_2m,
        humidity: current.relative_humidity_2m,
        rainfall: daily?.precipitation_sum?.[0] || current.precipitation || 0,
        weather_code: current.weather_code || 0,
        wind_speed: current.wind_speed_10m || 0,
      }),
    }).catch(() => {});
  });

  window.addEventListener("hillfarm-hw-mode", (e) => {
    const live = Boolean(e.detail?.live);
    if ($("hwConnSummary")) $("hwConnSummary").textContent = live ? e.detail.sourceLabel || "Connected" : "Not Connected";
    if ($("hwConnBadge")) {
      $("hwConnBadge").textContent = live ? "LIVE HARDWARE" : "Simulation / Awaiting ESP32";
      $("hwConnBadge").className = `badge ${live ? "badge-green" : "badge-amber"}`;
    }
    evaluateBackendIrrigation();
  });

  $("terrainAngle")?.addEventListener("input", () => {
    const s = window.hillFarm?.state || {};
    updateTerrainErosionAndMap(s.lat || 12.4244, s.lon || 75.7382, Number($("terrainAngle").value));
  });
  $("btnRefreshTerrainMap")?.addEventListener("click", () => {
    const s = window.hillFarm?.state || {};
    updateTerrainErosionAndMap(s.lat || 12.4244, s.lon || 75.7382, Number($("terrainAngle")?.value || 15));
  });

  window.onHillFarmPageChange = (page) => {
    if (page === "analytics") refreshAnalyticsPage();
    else if (page === "farms") renderFarmsGrid();
    else if (page === "notifications") syncNotificationsFromBackend();
    else if (page === "irrigation") { evaluateBackendIrrigation(); loadIrrigationHistory(); }
    else if (page === "crops") loadModelAnalytics();
    else if (page === "disease") loadDiseaseHistory();
  };

  function initAll() {
    initTheme();
    initNotifications();
    initFarmManagement();
    initDiseaseDetection();
    initAiAssistant();
    initPumpControls();
    initMlPrediction();
    initAnalyticsAndExports();
    initSettingsAndHardware();
    checkBackendHealth().then(refreshAuthStatus);
    setInterval(checkBackendHealth, CONFIG.POLL_INTERVAL);
  }

  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", initAll);
  } else {
    initAll();
  }
})();
