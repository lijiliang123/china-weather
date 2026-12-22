"""FastAPI 离线自动化测试：覆盖城市检索、天气解析、15 分钟缓存、404 与上游失败 502。"""

from __future__ import annotations

from fastapi.testclient import TestClient

from china_weather.app import create_app
from china_weather.cities import CityRegistry
from china_weather.models import City
from china_weather.weather_client import (
    WeatherService,
    WeatherUpstreamError,
    decode_wmo,
    degrees_to_direction,
    kmh_to_beaufort,
)

SAMPLE_OPEN_METEO = {
    "latitude": 39.9,
    "longitude": 116.4,
    "timezone": "Asia/Shanghai",
    "current": {
        "time": "2026-12-22T11:00",
        "temperature_2m": 3.4,
        "relative_humidity_2m": 42,
        "apparent_temperature": -0.8,
        "weather_code": 0,
        "wind_speed_10m": 14.5,
        "wind_direction_10m": 315,
    },
    "daily": {
        "time": ["2026-12-22", "2026-12-23", "2026-12-24", "2026-12-25"],
        "weather_code": [0, 2, 71, 3],
        "temperature_2m_max": [5.2, 4.0, 1.5, 3.8],
        "temperature_2m_min": [-5.1, -6.0, -7.2, -4.5],
        "precipitation_probability_max": [5, 15, 65, 10],
        "wind_speed_10m_max": [18.0, 12.0, 24.5, 10.0],
    },
}


class FakeWeatherService(WeatherService):
    """离线测试用替身：记录上游调用次数，不依赖真实外网。"""

    def __init__(self, should_fail: bool = False) -> None:
        super().__init__(cache_ttl_seconds=900)
        self.should_fail = should_fail
        self.fetch_calls = 0

    async def _fetch_raw(self, city: City) -> dict:
        self.fetch_calls += 1
        if self.should_fail:
            raise WeatherUpstreamError(f"模拟上游超时：{city.name}")
        return SAMPLE_OPEN_METEO


def test_weather_helpers():
    assert decode_wmo(0) == ("晴朗", "sun", "sunny")
    assert decode_wmo(71)[0] == "小雪"
    assert decode_wmo(999)[0] == "多云"
    assert degrees_to_direction(0) == "北风"
    assert degrees_to_direction(315) == "西北风"
    assert kmh_to_beaufort(14.5) == "3级"


def test_cities_and_health_endpoints():
    service = FakeWeatherService()
    client = TestClient(create_app(CityRegistry(), service))

    r_home = client.get("/")
    assert r_home.status_code == 200
    assert "全国省会天气预报" in r_home.text

    r_health = client.get("/api/health")
    assert r_health.status_code == 200
    assert r_health.json() == {"status": "ok", "cities_count": 34, "cached_cities": 0}

    r_all = client.get("/api/cities")
    assert r_all.status_code == 200
    data = r_all.json()
    assert data["total"] == 34
    assert len(data["groups"]) == 8

    # 按中文名、省份与拼音简拼搜索
    for query, expected_id in [("杭州", "hangzhou"), ("广东", "guangzhou"), ("cd", "chengdu")]:
        r_q = client.get("/api/cities", params={"q": query})
        assert r_q.status_code == 200
        ids = [c["id"] for g in r_q.json()["groups"] for c in g["cities"]]
        assert expected_id in ids


def test_weather_endpoint_parses_4_days_and_caches():
    service = FakeWeatherService()
    client = TestClient(create_app(CityRegistry(), service))

    # 首次查询：穿透到上游
    r1 = client.get("/api/weather/beijing")
    assert r1.status_code == 200
    body1 = r1.json()
    assert body1["city"]["name"] == "北京"
    assert body1["cached"] is False
    assert body1["current"]["condition"] == "晴朗"
    assert body1["current"]["wind_direction"] == "西北风"
    assert body1["current"]["wind_level"] == "3级"
    assert len(body1["daily"]) == 4
    assert [d["day_label"] for d in body1["daily"]] == ["今天", "明天", "后天", "大后天"]
    assert body1["daily"][2]["condition"] == "小雪"
    assert service.fetch_calls == 1

    # 二次查询：命中 15 分钟缓存
    r2 = client.get("/api/weather/beijing")
    assert r2.status_code == 200
    assert r2.json()["cached"] is True
    assert service.fetch_calls == 1

    # 强制刷新：跳过缓存重新请求
    r3 = client.get("/api/weather/beijing", params={"refresh": "true"})
    assert r3.status_code == 200
    assert r3.json()["cached"] is False
    assert service.fetch_calls == 2


def test_weather_endpoint_invalid_city_and_upstream_failure():
    ok_client = TestClient(create_app(CityRegistry(), FakeWeatherService()))
    r404 = ok_client.get("/api/weather/unknown_city")
    assert r404.status_code == 404
    assert "未找到城市" in r404.json()["detail"]

    fail_client = TestClient(create_app(CityRegistry(), FakeWeatherService(should_fail=True)))
    r502 = fail_client.get("/api/weather/shanghai")
    assert r502.status_code == 502
    assert "模拟上游超时" in r502.json()["detail"]
