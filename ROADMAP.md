# china-weather ROADMAP

> 本项目进度快照源；同一事项只留一个当前状态，历史「下一步」不构成授权。

## 当前阶段

首版（v0.1）已完成开发、测试、真实天气接口验收与页面/控制台截图目检，开箱可用。

## 进行中

- 无

## 待办

- 按需推送至独立 GitHub 仓库或扩展 24 小时逐小时气温曲线、空气质量（AQI）等指标。

## 阻塞与待确认

- 无

## 最近完成

- 2026-12-22 14:25：新增 GitHub Pages 双模式自适应（静态模式下前端直连 Open-Meteo 并自带 15 分钟浏览器缓存）、`scripts/build_pages.py` 打包脚本与 `.github/workflows/deploy-pages.yml` 自动部署工作流。
- 2026-12-22 13:15：完成全国省会天气预报 v0.1 全套落地，包含全国 34 城配置、FastAPI 后端（`/api/cities`、`/api/weather/{city_id}`、`/api/health`、`/docs`）、Open-Meteo 异步客户端（15 分钟缓存 + 重试 + 系统代理兼容）、轻量原生前端与桌面启停控制台 `天气预报控制台.exe`（18.5 KB）。
- 2026-12-22 10:52：完成项目初始化（Git `main` 分支、根文档、`pyproject.toml` 与全国 34 城经纬度配置）。

## 最近验证

- 2026-12-22 14:25：复跑 `pytest tests/ -q` 4 项全过；`python scripts/build_pages.py` 构建静态 `site/`，在纯静态 HTTP 服务 + 无头 Edge 实拍截图验证零 404 且直连 Open-Meteo 渲染实时天气与 4 天预报正常。
- 2026-12-22 13:15：离线测试 `pytest tests/ -q` 4 项全过；`天气预报控制台.exe` 全生命周期验证通过（`--start` 退出码 0 → `/api/health`、`/api/cities`、`/docs`、`/api/weather/beijing` 实时拉取与二次缓存命中均 200 → `--stop` 精准终止并清理 PID → `--status` 返回 3）；无头 Edge 实拍网页截图与 WinForms 窗体截图目检通过（已修复 `[hidden]` 被 `display: flex` 覆盖导致错误条常显的 CSS 缺陷）。
