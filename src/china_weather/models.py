"""Pydantic 数据模型：定义前后端通信的 JSON 格式，并自动生成 /docs 接口文档。"""

from __future__ import annotations

from pydantic import BaseModel, Field


class City(BaseModel):
    """单个省会/直辖市/首府基础信息。"""

    id: str = Field(..., description="城市唯一英文标识，如 beijing")
    name: str = Field(..., description="城市中文名，如 北京")
    province: str = Field(..., description="所属省级行政区，如 北京市")
    region: str = Field(..., description="所属地理大区，如 华北")
    pinyin: str = Field(..., description="检索用拼音与简拼")
    lat: float = Field(..., description="纬度")
    lon: float = Field(..., description="经度")


class CityGroup(BaseModel):
    """按地理大区分组后的城市列表。"""

    region: str = Field(..., description="大区名称")
    cities: list[City] = Field(..., description="该大区包含的城市")


class CitiesResponse(BaseModel):
    """GET /api/cities 的响应结构。"""

    total: int = Field(..., description="匹配到的城市总数")
    groups: list[CityGroup] = Field(..., description="按大区分组的城市")


class CurrentWeather(BaseModel):
    """当前实时天气概况。"""

    temperature: float = Field(..., description="当前气温（℃）")
    apparent_temperature: float = Field(..., description="体感温度（℃）")
    humidity: int = Field(..., description="相对湿度（%）")
    weather_code: int = Field(..., description="WMO 国际标准天气码")
    condition: str = Field(..., description="中文天气现象，如 晴朗 / 多云 / 小雨")
    icon: str = Field(..., description="前端天气图标标识")
    theme: str = Field(..., description="卡片背景风格：sunny / cloudy / rainy / snowy / foggy")
    wind_speed: float = Field(..., description="风速（km/h）")
    wind_direction: str = Field(..., description="中文风向，如 西北风")
    wind_level: str = Field(..., description="蒲福风力等级，如 3级")
    observed_at: str = Field(..., description="观测时间（北京时间）")


class DailyForecast(BaseModel):
    """单日天气预报（今天及未来 3 天）。"""

    date: str = Field(..., description="日期 YYYY-MM-DD")
    day_label: str = Field(..., description="相对称呼：今天 / 明天 / 后天 / 周X")
    weekday: str = Field(..., description="星期几")
    weather_code: int = Field(..., description="当日 WMO 天气码")
    condition: str = Field(..., description="当日中文天气现象")
    icon: str = Field(..., description="天气图标标识")
    temp_max: float = Field(..., description="当日最高温（℃）")
    temp_min: float = Field(..., description="当日最低温（℃）")
    precipitation_probability: int = Field(..., description="最高降水概率（%）")
    wind_speed_max: float = Field(..., description="最大风速（km/h）")
    wind_level_max: str = Field(..., description="最大风力等级")


class WeatherResponse(BaseModel):
    """GET /api/weather/{city_id} 的完整响应结构。"""

    city: City = Field(..., description="城市基础信息")
    current: CurrentWeather = Field(..., description="当前实时天气")
    daily: list[DailyForecast] = Field(..., description="当天及未来 3 天预报（共 4 天）")
    cached: bool = Field(..., description="是否命中 15 分钟内存缓存")
    updated_at: str = Field(..., description="本次数据拉取时间（北京时间）")
    source: str = Field(default="Open-Meteo", description="天气数据来源")


class HealthResponse(BaseModel):
    """GET /api/health 的响应结构。"""

    status: str = Field(..., description="服务健康状态")
    cities_count: int = Field(..., description="已加载城市数量")
    cached_cities: int = Field(..., description="当前内存已缓存城市数")
