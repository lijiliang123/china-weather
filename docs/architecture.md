# 架构与接口契约

## 总体调用链路

```text
浏览器（static/index.html + app.js）
   │
   ├── 1. GET /api/cities            ──► 读取 config/cities.json（全国 34 城）
   │
   └── 2. GET /api/weather/{city_id} ──► 查 15 分钟内存缓存
                                            ├── 命中：直接返回 JSON
                                            └── 未命中 / refresh=true：
                                                异步请求 Open-Meteo API（带重试与系统代理兼容）
                                                ──► 解析 WMO 天气码 / 风向风级 ──► 写入缓存并返回
```

## REST API 清单

- `GET /`：返回前端页面 `static/index.html`。
- `GET /api/health`：健康检查，返回 `{"status": "ok", "cities_count": 34, "cached_cities": N}`。
- `GET /api/cities?q=...`：返回大区分组与城市列表，支持按城市名、省份、拼音模糊检索。
- `GET /api/weather/{city_id}?refresh=false`：返回指定城市的实时天气 `current` 与 4 天逐日预报 `daily`（今天 + 未来 3 天）。
  - 城市不存在：返回 HTTP `404`。
  - 上游 Open-Meteo 不可用或超时：返回 HTTP `502` 与明确中文错误说明。
- `GET /docs`：FastAPI 自动生成的 Swagger UI 在线调试文档。
