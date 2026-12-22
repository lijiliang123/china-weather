"""构建 GitHub Pages 纯静态发布目录 site/（无需后端即可直接托管）。"""

from __future__ import annotations

from pathlib import Path
import shutil


def build_pages(root: Path | None = None) -> Path:
    project_dir = root or Path(__file__).resolve().parents[1]
    static_dir = project_dir / "static"
    config_cities = project_dir / "config" / "cities.json"
    site_dir = project_dir / "site"

    if site_dir.exists():
        shutil.rmtree(site_dir)
    (site_dir / "static").mkdir(parents=True, exist_ok=True)
    (site_dir / "data").mkdir(parents=True, exist_ok=True)

    # 复制静态样式与脚本、城市配置，并禁用 Jekyll
    shutil.copy2(static_dir / "style.css", site_dir / "static" / "style.css")
    shutil.copy2(static_dir / "app.js", site_dir / "static" / "app.js")
    shutil.copy2(config_cities, site_dir / "data" / "cities.json")
    (site_dir / ".nojekyll").write_text("", encoding="utf-8")

    # 改写为相对路径并开启静态模式标记，兼容 GitHub Pages 子路径部署
    html = (static_dir / "index.html").read_text(encoding="utf-8")
    html = html.replace('href="/static/style.css"', 'href="./static/style.css"')
    html = html.replace(
        '<script src="/static/app.js"></script>',
        '<script>window.__STATIC_PAGES_MODE__ = true;</script>\n  <script src="./static/app.js"></script>',
    )
    (site_dir / "index.html").write_text(html, encoding="utf-8")

    print(f"GitHub Pages 静态目录构建完成：{site_dir}")
    return site_dir


if __name__ == "__main__":
    build_pages()
