"""全国 34 个省级行政中心的数据加载、检索与大区分组。"""

from __future__ import annotations

import json
from pathlib import Path

from .models import City, CityGroup

# 保持大区在页面中的固定展示顺序
REGION_ORDER = ["华北", "华东", "华南", "华中", "西南", "西北", "东北", "港澳台"]


def project_root() -> Path:
    """定位项目根目录（src/china_weather/cities.py 的上两级目录）。"""
    return Path(__file__).resolve().parents[2]


class CityRegistry:
    """内存只读城市字典，负责从 config/cities.json 读取并提供查询。"""

    def __init__(self, cities_file: Path | None = None) -> None:
        path = cities_file or (project_root() / "config" / "cities.json")
        raw_list = json.loads(path.read_text(encoding="utf-8"))
        self._cities: list[City] = [City(**row) for row in raw_list]
        self._by_id: dict[str, City] = {city.id: city for city in self._cities}

    @property
    def count(self) -> int:
        return len(self._cities)

    def get(self, city_id: str) -> City | None:
        return self._by_id.get((city_id or "").strip().lower())

    def search(self, query: str = "") -> list[City]:
        keyword = (query or "").strip().lower()
        if not keyword:
            return list(self._cities)
        matched: list[City] = []
        for city in self._cities:
            haystack = f"{city.name} {city.province} {city.region} {city.pinyin} {city.id}".lower()
            if keyword in haystack:
                matched.append(city)
        return matched

    def group_by_region(self, query: str = "") -> list[CityGroup]:
        cities = self.search(query)
        buckets: dict[str, list[City]] = {}
        for city in cities:
            buckets.setdefault(city.region, []).append(city)

        groups: list[CityGroup] = []
        for region in REGION_ORDER:
            if region in buckets:
                groups.append(CityGroup(region=region, cities=buckets.pop(region)))
        for region, rest in buckets.items():
            groups.append(CityGroup(region=region, cities=rest))
        return groups
