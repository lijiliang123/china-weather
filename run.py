"""项目启动入口：使用 Uvicorn 运行 FastAPI 天气服务（默认 http://127.0.0.1:8000/）。"""

from __future__ import annotations

import argparse
from pathlib import Path
import sys

import uvicorn

ROOT = Path(__file__).resolve().parent
SRC = ROOT / "src"
if str(SRC) not in sys.path:
    sys.path.insert(0, str(SRC))


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="全国省会天气预报 FastAPI 服务")
    parser.add_argument("--host", default="127.0.0.1", help="监听地址（默认 127.0.0.1）")
    parser.add_argument("--port", type=int, default=8000, help="监听端口（默认 8000）")
    parser.add_argument("--reload", action="store_true", help="开发模式自动热重载")
    args = parser.parse_args(argv)

    print(f"全国省会天气预报服务启动中：http://{args.host}:{args.port}/ （接口文档：/docs）")
    uvicorn.run(
        "china_weather.app:app",
        host=args.host,
        port=args.port,
        reload=args.reload,
        log_level="info",
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
