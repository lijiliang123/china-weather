# 全国省会天气预报（china-weather）

基于 **FastAPI + 轻量原生前端（HTML / CSS / JS）+ Open-Meteo 免费天气接口** 打造的全国 34 个省级行政中心天气查询网站，无需数据库，无需申请 API Key，开箱即用。

## 核心功能

- **全国 34 城全覆盖**：按华北、华东、华南、华中、西南、西北、东北、港澳台 8 大区域分组展示，支持城市名、省份与拼音即时搜索。
- **实时天气 + 未来 3 天预报**：清晰展示当前温度、体感温度、湿度、风向风级、降水概率，以及今天起连续 4 天的天气图标、高低温与可视化温差条。
- **15 分钟内存缓存 + 容错重试**：后端自动缓存已查城市天气，切换秒开；支持一键强制刷新。
- **标准 FastAPI 接口**：内置 `/api/cities`、`/api/weather/{city_id}`、`/api/health` 与 `/docs` Swagger 在线调试文档。
- **桌面启停控制台**：项目根目录附带 `天气预报控制台.exe`，双击即可图形化启动/停止服务、打开网页或接口文档。
- **双模式自适应与 GitHub Pages**：本地运行走 FastAPI 后端与 `/docs`；部署到 GitHub Pages 纯静态环境时自动切换为浏览器直连 Open-Meteo 公开 API（自带 15 分钟浏览器缓存，零 Secrets 零运维）。

## 快速开始

运行前提：Python 3.11+（已验证 Python 3.14），已安装 `fastapi`、`uvicorn`、`httpx`。

```bash
# 方式一：命令行启动（默认 http://127.0.0.1:8000/）
python run.py

# 指定端口启动
python run.py --port 8001

# 方式二：直接双击项目根目录的「天气预报控制台.exe」
```

## 常用验证

```bash
# 运行离线自动化测试
pytest tests/ -q

# 重新编译桌面控制台（依赖 Windows 内置 .NET csc.exe）
powershell -ExecutionPolicy Bypass -File scripts/build_launcher.ps1
```

## 相关文档

- [项目进度与验证](ROADMAP.md)
- [架构与接口契约](docs/architecture.md)
