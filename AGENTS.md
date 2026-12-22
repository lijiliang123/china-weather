# china-weather 项目规范

## 项目定位与核心功能

面向日常查询与 FastAPI 架构实践的全国天气预报轻量 Web 应用，采用 FastAPI（Uvicorn）后端 + 原生 HTML/CSS/JS 前端 + Open-Meteo 免费公开天气 API，无需数据库与 API Key。

- 覆盖全国 34 个省级行政中心（23 省会 + 4 直辖市 + 5 自治区首府 + 香港 / 澳门，含台北），按 8 大区域分组并支持即时搜索。
- 展示所选城市的当天实时天气及未来 3 天（共 4 天）逐日预报，含中文天气现象、体感温度、湿度、风向风级、降水概率与温度区间条。
- 提供标准 REST API（`/api/cities`、`/api/weather/{city_id}`、`/api/health`）与 `/docs` 在线调试页，附带原生 Windows 桌面启停控制台 `天气预报控制台.exe`。

## 核心目录结构

```text
天气预报/
├── config/                    # 全国 34 城静态经纬度与区域分组配置
├── src/china_weather/         # FastAPI 后端包（模型、城市查询、天气客户端与路由）
├── static/                    # 轻量原生前端页面与样式脚本（index.html / style.css / app.js）
├── scripts/                   # 桌面控制台 C# 源码与 Windows 编译脚本
├── tests/                     # FastAPI TestClient 离线自动化测试
└── docs/                      # 架构与接口契约文档
```

## 文档入口

- 项目说明与使用手册：`README.md`
- 当前进度与验证快照：`ROADMAP.md`
- 架构与接口契约：`docs/architecture.md`

## 约定与注意事项

- 工具与风格：优先使用标准库与本机已有依赖（`fastapi`、`uvicorn`、`httpx`、`pytest`），不引入数据库或重型前端打包链。
- 端口约定：默认监听 `127.0.0.1:8000`（避免与同工作区其他项目的 `8080` 冲突），可通过 `--port` 覆盖。
- 常见雷区：Windows 下 `httpx` 默认不读取系统代理，须通过 `weather_client.resolve_proxy()` 自动兼容；Open-Meteo 偶发 TLS 握手超时，必须保留重试与 15 分钟 TTL 内存缓存。

## 项目红线

- **真实数据底线**：上游 Open-Meteo 异常时返回明确 HTTP 502 与中文错误提示，绝不伪造假天气数据。
- **精准进程控制**：桌面控制台 `.exe` 仅允许停止由其自身启动的后端进程（PID + 启动时间戳双重校验），绝不误杀其他 Python 进程。
- **验收门禁**：每次逻辑或前端改动须通过 `pytest tests/ -q`、实启服务验证接口并渲染页面截图目检通过后再交付。

## GitHub 配置

- 远程仓库：`origin` → `https://github.com/lijiliang123/china-weather.git`（Public，支持 GitHub Pages）；本地 `main` 跟踪 `origin/main`。
- 在线部署：`.github/workflows/deploy-pages.yml` 在每次推送 `main` 时调用 `scripts/build_pages.py` 构建纯静态 `site/`（静态模式下前端直连 Open-Meteo API）并自动发布至 GitHub Pages。

## 常用命令与验证

启动本地 Web 服务（默认 `http://127.0.0.1:8000/`）：

```bash
python run.py
```

重新编译桌面控制台 `.exe`：

```powershell
powershell -ExecutionPolicy Bypass -File scripts/build_launcher.ps1
```

运行自动化测试：

```bash
pytest tests/ -q
```
