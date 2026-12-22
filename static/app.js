(function () {
  "use strict";

  const STORAGE_KEY = "china-weather-last-city";
  const CACHE_PREFIX = "china-weather-cache-v1:";
  const CACHE_TTL_MS = 15 * 60 * 1000;
  const IS_STATIC_MODE = Boolean(window.__STATIC_PAGES_MODE__);
  const REGION_ORDER = ["华北", "华东", "华南", "华中", "西南", "西北", "东北", "港澳台"];
  const WEEKDAYS_ZH = ["周日", "周一", "周二", "周三", "周四", "周五", "周六"];

  const WMO_MAP = {
    0: ["晴朗", "sun", "sunny"],
    1: ["大部晴朗", "sun-cloud", "sunny"],
    2: ["多云", "cloud-sun", "cloudy"],
    3: ["阴天", "cloud", "cloudy"],
    45: ["有雾", "fog", "foggy"],
    48: ["冻雾", "fog", "foggy"],
    51: ["毛毛雨", "drizzle", "rainy"],
    53: ["小毛毛雨", "drizzle", "rainy"],
    55: ["浓毛毛雨", "drizzle", "rainy"],
    56: ["冻毛毛雨", "drizzle", "rainy"],
    57: ["强冻毛毛雨", "drizzle", "rainy"],
    61: ["小雨", "rain", "rainy"],
    63: ["中雨", "rain", "rainy"],
    65: ["大雨", "rain-heavy", "rainy"],
    66: ["小冻雨", "rain", "rainy"],
    67: ["大冻雨", "rain-heavy", "rainy"],
    71: ["小雪", "snow", "snowy"],
    73: ["中雪", "snow", "snowy"],
    75: ["大雪", "snow", "snowy"],
    77: ["米雪", "snow", "snowy"],
    80: ["小阵雨", "rain", "rainy"],
    81: ["中阵雨", "rain", "rainy"],
    82: ["强阵雨", "rain-heavy", "rainy"],
    85: ["小阵雪", "snow", "snowy"],
    86: ["强阵雪", "snow", "snowy"],
    95: ["雷阵雨", "storm", "rainy"],
    96: ["雷阵雨伴冰雹", "storm", "rainy"],
    99: ["强雷暴伴冰雹", "storm", "rainy"],
  };

  let currentCityId = localStorage.getItem(STORAGE_KEY) || "beijing";
  let allGroups = [];
  let cityById = {};

  // DOM 元素引用
  const cityGroupsEl = document.getElementById("cityGroups");
  const cityCountBadge = document.getElementById("cityCountBadge");
  const citySearchEl = document.getElementById("citySearch");
  const clearSearchBtn = document.getElementById("clearSearch");

  const errorBanner = document.getElementById("errorBanner");
  const errorMessage = document.getElementById("errorMessage");
  const retryBtn = document.getElementById("retryBtn");

  const heroCard = document.getElementById("heroCard");
  const heroRegion = document.getElementById("heroRegion");
  const heroProvince = document.getElementById("heroProvince");
  const heroCityName = document.getElementById("heroCityName");
  const heroUpdated = document.getElementById("heroUpdated");
  const heroIcon = document.getElementById("heroIcon");
  const heroTemp = document.getElementById("heroTemp");
  const heroCondition = document.getElementById("heroCondition");
  const cacheBadge = document.getElementById("cacheBadge");
  const refreshBtn = document.getElementById("refreshBtn");

  const metricRange = document.getElementById("metricRange");
  const metricFeels = document.getElementById("metricFeels");
  const metricHumidity = document.getElementById("metricHumidity");
  const metricWind = document.getElementById("metricWind");
  const forecastGrid = document.getElementById("forecastGrid");

  // 静态托管模式下隐藏仅本地 FastAPI 才有的 /docs 入口
  if (IS_STATIC_MODE) {
    const docsLink = document.querySelector(".docs-link");
    if (docsLink) docsLink.hidden = true;
    const footerSpans = document.querySelectorAll(".footer-inner span");
    if (footerSpans.length >= 1) {
      footerSpans[0].textContent = "全国省会天气预报 · GitHub Pages 在线版";
    }
  }

  // 内置矢量天气图标（不依赖任何外部图片或字体 CDN）
  const WEATHER_SVGS = {
    sun: `<svg viewBox="0 0 64 64" fill="none"><circle cx="32" cy="32" r="13" fill="#FDE047"/><g stroke="#FDE047" stroke-width="4" stroke-linecap="round"><line x1="32" y1="6" x2="32" y2="13"/><line x1="32" y1="51" x2="32" y2="58"/><line x1="6" y1="32" x2="13" y2="32"/><line x1="51" y1="32" x2="58" y2="32"/><line x1="13.6" y1="13.6" x2="18.6" y2="18.6"/><line x1="45.4" y1="45.4" x2="50.4" y2="50.4"/><line x1="50.4" y1="13.6" x2="45.4" y2="18.6"/><line x1="18.6" y1="45.4" x2="13.6" y2="50.4"/></g></svg>`,
    "sun-cloud": `<svg viewBox="0 0 64 64" fill="none"><circle cx="24" cy="24" r="10" fill="#FDE047"/><path d="M22 46h24a10 10 0 0 0 1-19.95A13 13 0 0 0 22.3 29.5 8.5 8.5 0 0 0 22 46z" fill="#E2E8F0"/></svg>`,
    "cloud-sun": `<svg viewBox="0 0 64 64" fill="none"><circle cx="42" cy="22" r="9" fill="#FACC15"/><path d="M18 47h26a10 10 0 0 0 1.2-19.93A13.5 13.5 0 0 0 19 30.2 8.8 8.8 0 0 0 18 47z" fill="#CBD5E1"/></svg>`,
    cloud: `<svg viewBox="0 0 64 64" fill="none"><path d="M18 47h28a10.5 10.5 0 0 0 1.3-20.92A14 14 0 0 0 20 29.5 9 9 0 0 0 18 47z" fill="#CBD5E1"/></svg>`,
    fog: `<svg viewBox="0 0 64 64" fill="none"><path d="M18 36h28a9 9 0 0 0 1-17.95A12.5 12.5 0 0 0 22 21a8 8 0 0 0-4 15z" fill="#CBD5E1"/><g stroke="#94A3B8" stroke-width="3.5" stroke-linecap="round"><line x1="14" y1="44" x2="50" y2="44"/><line x1="18" y1="52" x2="46" y2="52"/></g></svg>`,
    drizzle: `<svg viewBox="0 0 64 64" fill="none"><path d="M18 37h28a9.5 9.5 0 0 0 1-18.95A13 13 0 0 0 21.5 21.5 8.2 8.2 0 0 0 18 37z" fill="#CBD5E1"/><g stroke="#38BDF8" stroke-width="3.5" stroke-linecap="round"><line x1="24" y1="43" x2="22" y2="50"/><line x1="34" y1="43" x2="32" y2="50"/><line x1="44" y1="43" x2="42" y2="50"/></g></svg>`,
    rain: `<svg viewBox="0 0 64 64" fill="none"><path d="M18 36h28a9.5 9.5 0 0 0 1-18.95A13 13 0 0 0 21.5 20.5 8.2 8.2 0 0 0 18 36z" fill="#94A3B8"/><g stroke="#38BDF8" stroke-width="3.8" stroke-linecap="round"><line x1="22" y1="42" x2="19" y2="54"/><line x1="33" y1="42" x2="30" y2="54"/><line x1="44" y1="42" x2="41" y2="54"/></g></svg>`,
    "rain-heavy": `<svg viewBox="0 0 64 64" fill="none"><path d="M17 35h30a9.5 9.5 0 0 0 1-18.95A13 13 0 0 0 21.5 19.5 8.2 8.2 0 0 0 17 35z" fill="#64748B"/><g stroke="#0EA5E9" stroke-width="4" stroke-linecap="round"><line x1="20" y1="41" x2="16" y2="55"/><line x1="30" y1="41" x2="26" y2="55"/><line x1="40" y1="41" x2="36" y2="55"/><line x1="48" y1="41" x2="44" y2="55"/></g></svg>`,
    snow: `<svg viewBox="0 0 64 64" fill="none"><path d="M18 36h28a9.5 9.5 0 0 0 1-18.95A13 13 0 0 0 21.5 20.5 8.2 8.2 0 0 0 18 36z" fill="#CBD5E1"/><g fill="#E0F2FE"><circle cx="23" cy="46" r="3"/><circle cx="33" cy="50" r="3"/><circle cx="43" cy="46" r="3"/></g></svg>`,
    storm: `<svg viewBox="0 0 64 64" fill="none"><path d="M17 35h30a9.5 9.5 0 0 0 1-18.95A13 13 0 0 0 21.5 19.5 8.2 8.2 0 0 0 17 35z" fill="#64748B"/><polygon points="34,37 24,50 32,50 28,60 42,45 34,45" fill="#FACC15"/></svg>`,
  };

  function getIconSvg(key) {
    return WEATHER_SVGS[key] || WEATHER_SVGS.cloud;
  }

  function decodeWmo(code) {
    return WMO_MAP[Number(code)] || ["多云", "cloud", "cloudy"];
  }

  function degreesToDirection(deg) {
    if (deg === null || deg === undefined || Number.isNaN(Number(deg))) return "微风";
    const dirs = ["北风", "东北风", "东风", "东南风", "南风", "西南风", "西风", "西北风"];
    const idx = Math.floor((((Number(deg) + 22.5) % 360) + 360) % 360 / 45);
    return dirs[idx];
  }

  function kmhToBeaufort(kmh) {
    const speed = Math.max(0, Number(kmh) || 0);
    const thresholds = [1, 6, 12, 20, 29, 39, 50, 62, 75, 89, 103, 118];
    for (let lv = 0; lv < thresholds.length; lv++) {
      if (speed < thresholds[lv]) return `${lv}级`;
    }
    return "12级+";
  }

  function formatNowLocal() {
    const d = new Date();
    const pad = (n) => String(n).padStart(2, "0");
    return `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())} ${pad(d.getHours())}:${pad(d.getMinutes())}:${pad(d.getSeconds())}`;
  }

  function groupCities(list) {
    const buckets = {};
    list.forEach((c) => {
      if (!buckets[c.region]) buckets[c.region] = [];
      buckets[c.region].push(c);
    });
    const groups = [];
    REGION_ORDER.forEach((region) => {
      if (buckets[region]) {
        groups.push({ region, cities: buckets[region] });
        delete buckets[region];
      }
    });
    Object.keys(buckets).forEach((region) => {
      groups.push({ region, cities: buckets[region] });
    });
    return groups;
  }

  function showError(msg) {
    errorMessage.textContent = msg;
    errorBanner.hidden = false;
  }

  function hideError() {
    errorBanner.hidden = true;
  }

  // 1. 渲染左侧全国城市分组列表
  function renderCityGroups(groups) {
    const total = groups.reduce((acc, g) => acc + g.cities.length, 0);
    cityCountBadge.textContent = `${total} 城`;

    if (total === 0) {
      cityGroupsEl.innerHTML = `<div class="panel-empty">未找到匹配的城市，请换个关键词试试。</div>`;
      return;
    }

    cityGroupsEl.innerHTML = groups
      .map((group) => {
        const buttons = group.cities
          .map((c) => {
            const activeClass = c.id === currentCityId ? " active" : "";
            return `<button type="button" class="city-btn${activeClass}" data-city-id="${c.id}" title="${c.province}">${c.name}</button>`;
          })
          .join("");
        return `
          <div class="region-block">
            <h3 class="region-title">${group.region}</h3>
            <div class="city-pills">${buttons}</div>
          </div>
        `;
      })
      .join("");

    cityGroupsEl.querySelectorAll(".city-btn").forEach((btn) => {
      btn.addEventListener("click", () => {
        const cid = btn.getAttribute("data-city-id");
        if (!cid) return;
        selectCity(cid, false);
      });
    });
  }

  function highlightActiveCity() {
    cityGroupsEl.querySelectorAll(".city-btn").forEach((btn) => {
      btn.classList.toggle("active", btn.getAttribute("data-city-id") === currentCityId);
    });
  }

  // 2. 渲染右侧天气主卡 + 4 天预报卡片
  function renderWeather(data) {
    const { city, current, daily, cached, updated_at } = data;

    heroCard.className = `hero-card theme-${current.theme || "cloudy"}`;
    heroRegion.textContent = city.region;
    heroProvince.textContent = city.province;
    heroCityName.textContent = city.name;
    heroUpdated.textContent = `观测时间 ${current.observed_at || updated_at} · 更新于 ${updated_at}`;

    heroIcon.innerHTML = getIconSvg(current.icon);
    heroTemp.textContent = `${Math.round(current.temperature)}°`;
    heroCondition.textContent = current.condition;

    cacheBadge.textContent = cached ? "15 分钟缓存" : "实时拉取";
    metricFeels.textContent = `${current.apparent_temperature}°C`;
    metricHumidity.textContent = `${current.humidity}%`;
    metricWind.textContent = `${current.wind_direction} ${current.wind_level}`;

    if (daily && daily.length > 0) {
      metricRange.textContent = `${Math.round(daily[0].temp_min)}° / ${Math.round(daily[0].temp_max)}°`;
    } else {
      metricRange.textContent = "-- / --";
    }

    const allLows = daily.map((d) => d.temp_min);
    const allHighs = daily.map((d) => d.temp_max);
    const globalMin = Math.min(...allLows);
    const globalMax = Math.max(...allHighs);
    const span = Math.max(1, globalMax - globalMin);

    forecastGrid.innerHTML = daily
      .map((d, idx) => {
        const leftPct = Math.max(0, Math.min(88, ((d.temp_min - globalMin) / span) * 100));
        const widthPct = Math.max(12, Math.min(100 - leftPct, ((d.temp_max - d.temp_min) / span) * 100));
        const shortDate = d.date.slice(5);
        return `
          <article class="day-card${idx === 0 ? " is-today" : ""}">
            <div class="day-top">
              <span class="day-label">${d.day_label}</span>
              <span class="day-date">${shortDate} ${d.weekday}</span>
            </div>
            <div class="day-icon">
              ${getIconSvg(d.icon)}
              <span class="day-cond">${d.condition}</span>
            </div>
            <div class="temp-bar-wrap">
              <div class="temp-nums">
                <span class="temp-low">${Math.round(d.temp_min)}°</span>
                <span class="temp-high">${Math.round(d.temp_max)}°</span>
              </div>
              <div class="temp-track">
                <div class="temp-fill" style="left:${leftPct.toFixed(1)}%;width:${widthPct.toFixed(1)}%;"></div>
              </div>
            </div>
            <div class="day-meta">
              <div class="day-meta-row">
                <span>降水概率</span>
                <strong>${d.precipitation_probability}%</strong>
              </div>
              <div class="day-meta-row">
                <span>最大风力</span>
                <strong>${d.wind_level_max}（${d.wind_speed_max} km/h）</strong>
              </div>
            </div>
          </article>
        `;
      })
      .join("");
  }

  // 静态托管模式：浏览器直连 Open-Meteo 并转为统一数据结构
  async function fetchWeatherDirectFromOpenMeteo(city, forceRefresh) {
    const cacheKey = `${CACHE_PREFIX}${city.id}`;
    if (!forceRefresh) {
      try {
        const raw = sessionStorage.getItem(cacheKey);
        if (raw) {
          const parsed = JSON.parse(raw);
          if (parsed && parsed.expiresAt > Date.now() && parsed.payload) {
            return { ...parsed.payload, cached: true };
          }
        }
      } catch (_) {}
    }

    const params = new URLSearchParams({
      latitude: String(city.lat),
      longitude: String(city.lon),
      current: "temperature_2m,relative_humidity_2m,apparent_temperature,weather_code,wind_speed_10m,wind_direction_10m",
      daily: "weather_code,temperature_2m_max,temperature_2m_min,precipitation_probability_max,wind_speed_10m_max",
      timezone: "Asia/Shanghai",
      forecast_days: "4",
    });
    const resp = await fetch(`https://api.open-meteo.com/v1/forecast?${params.toString()}`);
    if (!resp.ok) {
      throw new Error(`Open-Meteo 返回 HTTP ${resp.status}`);
    }
    const raw = await resp.json();
    const cur = raw.current || {};
    const dRaw = raw.daily || {};
    const [curCond, curIcon, curTheme] = decodeWmo(cur.weather_code ?? 3);
    const windSpeed = Math.round((Number(cur.wind_speed_10m) || 0) * 10) / 10;

    const relLabels = ["今天", "明天", "后天", "大后天"];
    const dates = (dRaw.time || []).slice(0, 4);
    const daily = dates.map((dateStr, i) => {
      const [cond, icon] = decodeWmo((dRaw.weather_code || [])[i] ?? 3);
      const dt = new Date(`${dateStr}T00:00:00+08:00`);
      const weekday = Number.isNaN(dt.getTime()) ? "" : WEEKDAYS_ZH[dt.getDay()];
      const wMax = Math.round((Number((dRaw.wind_speed_10m_max || [])[i]) || 0) * 10) / 10;
      const prob = Math.max(0, Math.min(100, Math.round(Number((dRaw.precipitation_probability_max || [])[i]) || 0)));
      return {
        date: dateStr,
        day_label: relLabels[i] || weekday,
        weekday,
        weather_code: Number((dRaw.weather_code || [])[i] ?? 3),
        condition: cond,
        icon,
        temp_max: Math.round((Number((dRaw.temperature_2m_max || [])[i]) || 0) * 10) / 10,
        temp_min: Math.round((Number((dRaw.temperature_2m_min || [])[i]) || 0) * 10) / 10,
        precipitation_probability: prob,
        wind_speed_max: wMax,
        wind_level_max: kmhToBeaufort(wMax),
      };
    });

    const payload = {
      city,
      current: {
        temperature: Math.round((Number(cur.temperature_2m) || 0) * 10) / 10,
        apparent_temperature: Math.round((Number(cur.apparent_temperature ?? cur.temperature_2m) || 0) * 10) / 10,
        humidity: Math.round(Number(cur.relative_humidity_2m) || 0),
        weather_code: Number(cur.weather_code ?? 3),
        condition: curCond,
        icon: curIcon,
        theme: curTheme,
        wind_speed: windSpeed,
        wind_direction: degreesToDirection(cur.wind_direction_10m),
        wind_level: kmhToBeaufort(windSpeed),
        observed_at: String(cur.time || "").replace("T", " "),
      },
      daily,
      cached: false,
      updated_at: formatNowLocal(),
      source: "Open-Meteo",
    };

    try {
      sessionStorage.setItem(
        cacheKey,
        JSON.stringify({ expiresAt: Date.now() + CACHE_TTL_MS, payload })
      );
    } catch (_) {}
    return payload;
  }

  // 3. 加载城市列表（本地走 FastAPI /api/cities，GitHub Pages 走 ./data/cities.json）
  async function loadCities() {
    try {
      if (IS_STATIC_MODE) {
        const resp = await fetch("./data/cities.json");
        if (!resp.ok) throw new Error(`加载静态城市配置失败（HTTP ${resp.status}）`);
        const list = await resp.json();
        allGroups = groupCities(list);
      } else {
        const resp = await fetch("/api/cities");
        if (!resp.ok) throw new Error(`城市列表接口返回 HTTP ${resp.status}`);
        const data = await resp.json();
        allGroups = data.groups || [];
      }

      cityById = {};
      allGroups.forEach((g) => g.cities.forEach((c) => (cityById[c.id] = c)));
      if (!cityById[currentCityId]) {
        currentCityId = "beijing";
      }
      renderCityGroups(allGroups);
      await selectCity(currentCityId, false);
    } catch (err) {
      showError(err.message || "无法加载城市列表，请确认服务或网络正常。");
    }
  }

  // 4. 拉取选中城市天气
  async function selectCity(cityId, forceRefresh) {
    currentCityId = cityId;
    localStorage.setItem(STORAGE_KEY, cityId);
    highlightActiveCity();
    hideError();

    heroCard.classList.add("is-loading");
    refreshBtn.disabled = true;
    refreshBtn.textContent = forceRefresh ? "刷新中…" : "加载中…";

    try {
      let payload;
      if (IS_STATIC_MODE) {
        const city = cityById[cityId];
        if (!city) throw new Error(`未找到城市：${cityId}`);
        payload = await fetchWeatherDirectFromOpenMeteo(city, forceRefresh);
      } else {
        const qs = forceRefresh ? "?refresh=true" : "";
        const resp = await fetch(`/api/weather/${encodeURIComponent(cityId)}${qs}`);
        payload = await resp.json().catch(() => ({}));
        if (!resp.ok) {
          throw new Error(payload.detail || `天气接口返回 HTTP ${resp.status}`);
        }
      }
      renderWeather(payload);
    } catch (err) {
      showError(err.message || "天气请求失败，请检查网络后重试。");
    } finally {
      heroCard.classList.remove("is-loading");
      refreshBtn.disabled = false;
      refreshBtn.textContent = "刷新天气";
    }
  }

  // 5. 本地即时过滤城市
  function filterCitiesLocal() {
    const kw = citySearchEl.value.trim().toLowerCase();
    clearSearchBtn.hidden = kw.length === 0;
    if (!kw) {
      renderCityGroups(allGroups);
      return;
    }
    const filtered = allGroups
      .map((g) => ({
        region: g.region,
        cities: g.cities.filter((c) =>
          `${c.name} ${c.province} ${c.region} ${c.pinyin} ${c.id}`.toLowerCase().includes(kw)
        ),
      }))
      .filter((g) => g.cities.length > 0);
    renderCityGroups(filtered);
  }

  citySearchEl.addEventListener("input", filterCitiesLocal);
  clearSearchBtn.addEventListener("click", () => {
    citySearchEl.value = "";
    filterCitiesLocal();
    citySearchEl.focus();
  });
  refreshBtn.addEventListener("click", () => selectCity(currentCityId, true));
  retryBtn.addEventListener("click", () => selectCity(currentCityId, true));

  loadCities();
})();
