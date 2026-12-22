"""FastAPI 应用主入口：定义 3 个核心业务接口、首页路由与静态资源托管。"""

from __future__ import annotations

from pathlib import Path

from fastapi import FastAPI, HTTPException, Query
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from .cities import CityRegistry, project_root
from .models import CitiesResponse, HealthResponse, WeatherResponse
from .weather_client import WeatherService, WeatherUpstreamError


def create_app(
    city_registry: CityRegistry | None = None,
    weather_service: WeatherService | None = None,
    static_dir: Path | None = None,
) -> FastAPI:
    """工厂函数：组装 FastAPI 实例（支持测试时注入 Mock 的天气服务）。"""
    registry = city_registry or CityRegistry()
    service = weather_service or WeatherService()
    assets_dir = static_dir or (project_root() / "static")

    app = FastAPI(
        title="全国省会天气预报 API",
        description="提供全国 34 个省级行政中心列表查询，以及当天实时 + 未来 3 天天气预报接口。",
        version="0.1.0",
    )

    # 挂在 app.state 上，方便测试或扩展时访问
    app.state.city_registry = registry
    app.state.weather_service = service

    # 托管前端静态文件（CSS / JS）
    if assets_dir.is_dir():
        app.mount("/static", StaticFiles(directory=str(assets_dir)), name="static")

    @app.get("/", include_in_schema=False)
    async def index_page() -> FileResponse:
        """返回前端首页 index.html。"""
        index_file = assets_dir / "index.html"
        if not index_file.is_file():
            raise HTTPException(status_code=404, detail="前端页面 static/index.html 不存在")
        return FileResponse(index_file)

    @app.get("/api/health", response_model=HealthResponse, summary="服务健康检查")
    async def health() -> HealthResponse:
        """返回服务在线状态、城市总数与当前缓存命中数。"""
        return HealthResponse(
            status="ok",
            cities_count=registry.count,
            cached_cities=service.cached_count,
        )

    @app.get("/api/cities", response_model=CitiesResponse, summary="获取全国 34 个省会城市")
    async def list_cities(
        q: str = Query(default="", description="按城市名、省份或拼音模糊搜索"),
    ) -> CitiesResponse:
        """按地理大区分组返回全国省会、直辖市、自治区首府与港澳台城市。"""
        groups = registry.group_by_region(q)
        total = sum(len(g.cities) for g in groups)
        return CitiesResponse(total=total, groups=groups)

    @app.get(
        "/api/weather/{city_id}",
        response_model=WeatherResponse,
        summary="查询指定城市当天及未来 3 天天气",
    )
    async def get_city_weather(
        city_id: str,
        refresh: bool = Query(default=False, description="传 true 跳过缓存强制实时拉取"),
    ) -> WeatherResponse:
        """根据城市 ID 返回实时天气与未来 3 天（共 4 天）逐日预报。"""
        city = registry.get(city_id)
        if city is None:
            raise HTTPException(status_code=404, detail=f"未找到城市：{city_id}")
        try:
            return await service.get_weather(city, refresh=refresh)
        except WeatherUpstreamError as exc:
            raise HTTPException(status_code=502, detail=str(exc)) from exc

    return app


app = create_app()
