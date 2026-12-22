"""Open-Meteo 异步天气客户端：含 WMO 天气码中文化、系统代理兼容、重试与 15 分钟缓存。"""

from __future__ import annotations

import asyncio
from datetime import datetime, timedelta, timezone
import os
import time
from typing import Any
import urllib.request

import httpx

from .models import City, CurrentWeather, DailyForecast, WeatherResponse

OPEN_METEO_URL = "https://api.open-meteo.com/v1/forecast"
CST = timezone(timedelta(hours=8))
_WEEKDAYS_ZH = ["周一", "周二", "周三", "周四", "周五", "周六", "周日"]

# WMO 国际标准天气码 -> (中文现象, 图标键, 卡片主题)
WMO_WEATHER_MAP: dict[int, tuple[str, str, str]] = {
    0: ("晴朗", "sun", "sunny"),
    1: ("大部晴朗", "sun-cloud", "sunny"),
    2: ("多云", "cloud-sun", "cloudy"),
    3: ("阴天", "cloud", "cloudy"),
    45: ("有雾", "fog", "foggy"),
    48: ("冻雾", "fog", "foggy"),
    51: ("毛毛雨", "drizzle", "rainy"),
    53: ("小毛毛雨", "drizzle", "rainy"),
    55: ("浓毛毛雨", "drizzle", "rainy"),
    56: ("冻毛毛雨", "drizzle", "rainy"),
    57: ("强冻毛毛雨", "drizzle", "rainy"),
    61: ("小雨", "rain", "rainy"),
    63: ("中雨", "rain", "rainy"),
    65: ("大雨", "rain-heavy", "rainy"),
    66: ("小冻雨", "rain", "rainy"),
    67: ("大冻雨", "rain-heavy", "rainy"),
    71: ("小雪", "snow", "snowy"),
    73: ("中雪", "snow", "snowy"),
    75: ("大雪", "snow", "snowy"),
    77: ("米雪", "snow", "snowy"),
    80: ("小阵雨", "rain", "rainy"),
    81: ("中阵雨", "rain", "rainy"),
    82: ("强阵雨", "rain-heavy", "rainy"),
    85: ("小阵雪", "snow", "snowy"),
    86: ("强阵雪", "snow", "snowy"),
    95: ("雷阵雨", "storm", "rainy"),
    96: ("雷阵雨伴冰雹", "storm", "rainy"),
    99: ("强雷暴伴冰雹", "storm", "rainy"),
}


class WeatherUpstreamError(RuntimeError):
    """上游天气接口请求失败时抛出的业务异常。"""


def resolve_proxy() -> str | None:
    """兼容环境变量代理与 Windows 系统代理，确保 httpx 在本机网络正常出网。"""
    for key in ("HTTPS_PROXY", "https_proxy", "HTTP_PROXY", "http_proxy"):
        val = os.environ.get(key, "").strip()
        if val:
            return val
    try:
        proxies = urllib.request.getproxies()
    except Exception:
        return None
    for key in ("https", "http"):
        val = (proxies.get(key) or "").strip()
        if val:
            return val if "://" in val else f"http://{val}"
    return None


def decode_wmo(code: int) -> tuple[str, str, str]:
    """将 WMO 数字天气码翻译为 (中文现象, 图标标识, 视觉主题)。"""
    return WMO_WEATHER_MAP.get(int(code), ("多云", "cloud", "cloudy"))


def degrees_to_direction(deg: float | None) -> str:
    """将风向角度（0--360°）转为 8 个中文风向。"""
    if deg is None:
        return "微风"
    directions = ["北风", "东北风", "东风", "东南风", "南风", "西南风", "西风", "西北风"]
    idx = int(((float(deg) + 22.5) % 360) // 45)
    return directions[idx]


def kmh_to_beaufort(kmh: float | None) -> str:
    """将风速（km/h）换算为日常易懂的蒲福风力等级。"""
    speed = max(0.0, float(kmh or 0.0))
    thresholds = [1, 6, 12, 20, 29, 39, 50, 62, 75, 89, 103, 118]
    for level, upper in enumerate(thresholds):
        if speed < upper:
            return f"{level}级"
    return "12级+"


def parse_open_meteo_payload(
    city: City,
    payload: dict[str, Any],
    updated_at: str,
    cached: bool = False,
) -> WeatherResponse:
    """把 Open-Meteo 原始 JSON 解析为本项目标准 WeatherResponse。"""
    cur = payload.get("current") or {}
    daily_raw = payload.get("daily") or {}

    cur_code = int(cur.get("weather_code", 3))
    cur_cond, cur_icon, cur_theme = decode_wmo(cur_code)
    cur_wind_speed = round(float(cur.get("wind_speed_10m", 0.0)), 1)

    current = CurrentWeather(
        temperature=round(float(cur.get("temperature_2m", 0.0)), 1),
        apparent_temperature=round(float(cur.get("apparent_temperature", cur.get("temperature_2m", 0.0))), 1),
        humidity=int(round(float(cur.get("relative_humidity_2m", 0)))),
        weather_code=cur_code,
        condition=cur_cond,
        icon=cur_icon,
        theme=cur_theme,
        wind_speed=cur_wind_speed,
        wind_direction=degrees_to_direction(cur.get("wind_direction_10m")),
        wind_level=kmh_to_beaufort(cur_wind_speed),
        observed_at=str(cur.get("time", "")).replace("T", " "),
    )

    dates = daily_raw.get("time") or []
    codes = daily_raw.get("weather_code") or []
    maxs = daily_raw.get("temperature_2m_max") or []
    mins = daily_raw.get("temperature_2m_min") or []
    probs = daily_raw.get("precipitation_probability_max") or []
    winds = daily_raw.get("wind_speed_10m_max") or []

    rel_labels = ["今天", "明天", "后天", "大后天"]
    daily_items: list[DailyForecast] = []

    for i, date_str in enumerate(dates[:4]):
        code = int(codes[i]) if i < len(codes) and codes[i] is not None else 3
        cond, icon, _ = decode_wmo(code)
        try:
            weekday = _WEEKDAYS_ZH[datetime.strptime(date_str, "%Y-%m-%d").weekday()]
        except ValueError:
            weekday = ""
        wind_max = round(float(winds[i]), 1) if i < len(winds) and winds[i] is not None else 0.0
        prob = int(round(float(probs[i]))) if i < len(probs) and probs[i] is not None else 0

        daily_items.append(
            DailyForecast(
                date=date_str,
                day_label=rel_labels[i] if i < len(rel_labels) else weekday,
                weekday=weekday,
                weather_code=code,
                condition=cond,
                icon=icon,
                temp_max=round(float(maxs[i]), 1) if i < len(maxs) and maxs[i] is not None else 0.0,
                temp_min=round(float(mins[i]), 1) if i < len(mins) and mins[i] is not None else 0.0,
                precipitation_probability=max(0, min(100, prob)),
                wind_speed_max=wind_max,
                wind_level_max=kmh_to_beaufort(wind_max),
            )
        )

    return WeatherResponse(
        city=city,
        current=current,
        daily=daily_items,
        cached=cached,
        updated_at=updated_at,
        source="Open-Meteo",
    )


class WeatherService:
    """天气查询服务：负责调用 Open-Meteo、重试容错与内存 TTL 缓存。"""

    def __init__(
        self,
        cache_ttl_seconds: int = 900,
        timeout_seconds: float = 10.0,
        max_retries: int = 2,
    ) -> None:
        self._cache_ttl = cache_ttl_seconds
        self._timeout = timeout_seconds
        self._max_retries = max_retries
        # 缓存结构：{city_id: (过期时间戳, WeatherResponse)}
        self._cache: dict[str, tuple[float, WeatherResponse]] = {}

    @property
    def cached_count(self) -> int:
        now = time.monotonic()
        return sum(1 for exp, _ in self._cache.values() if exp > now)

    def clear_cache(self) -> None:
        self._cache.clear()

    async def _fetch_raw(self, city: City) -> dict[str, Any]:
        params = {
            "latitude": city.lat,
            "longitude": city.lon,
            "current": (
                "temperature_2m,relative_humidity_2m,apparent_temperature,"
                "weather_code,wind_speed_10m,wind_direction_10m"
            ),
            "daily": (
                "weather_code,temperature_2m_max,temperature_2m_min,"
                "precipitation_probability_max,wind_speed_10m_max"
            ),
            "timezone": "Asia/Shanghai",
            "forecast_days": 4,
        }
        proxy = resolve_proxy()
        client_kwargs: dict[str, Any] = {
            "timeout": httpx.Timeout(self._timeout),
            "follow_redirects": True,
            "headers": {"User-Agent": "ChinaWeatherApp/0.1"},
        }
        if proxy:
            client_kwargs["proxy"] = proxy

        last_err = ""
        for attempt in range(self._max_retries + 1):
            try:
                async with httpx.AsyncClient(**client_kwargs) as client:
                    resp = await client.get(OPEN_METEO_URL, params=params)
                    resp.raise_for_status()
                    data = resp.json()
                    if "current" not in data or "daily" not in data:
                        raise WeatherUpstreamError("上游天气接口返回字段不完整")
                    return data
            except Exception as exc:
                last_err = f"{type(exc).__name__}: {exc}"
                if attempt < self._max_retries:
                    await asyncio.sleep(0.5 * (attempt + 1))

        raise WeatherUpstreamError(f"获取 {city.name} 天气数据失败，请稍后重试（{last_err}）")

    async def get_weather(self, city: City, refresh: bool = False) -> WeatherResponse:
        now = time.monotonic()
        if not refresh and city.id in self._cache:
            expires_at, cached_resp = self._cache[city.id]
            if expires_at > now:
                return cached_resp.model_copy(update={"cached": True})

        raw = await self._fetch_raw(city)
        updated_at = datetime.now(CST).strftime("%Y-%m-%d %H:%M:%S")
        result = parse_open_meteo_payload(city, raw, updated_at=updated_at, cached=False)
        self._cache[city.id] = (now + self._cache_ttl, result)
        return result
