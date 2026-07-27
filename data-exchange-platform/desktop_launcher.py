"""Windows desktop launcher for the packaged data intelligence platform."""

from __future__ import annotations

import json
import logging
import os
import shutil
import socket
import subprocess
import sys
import threading
import time
import urllib.request
import webbrowser
from hashlib import sha256
from pathlib import Path


APP_NAME = "GXDataPlatform"
DEFAULT_PORT = 8765
_MUTEX_HANDLE = None


def resource_root() -> Path:
    return Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parent))


def data_root() -> Path:
    configured = os.environ.get("GX_DATA_HOME")
    if configured:
        return Path(configured).expanduser().resolve()
    local_app_data = os.environ.get("LOCALAPPDATA")
    if local_app_data:
        return Path(local_app_data) / APP_NAME
    return Path.home() / "AppData" / "Local" / APP_NAME


def configure_logging(root: Path) -> None:
    log_dir = root / "logs"
    log_dir.mkdir(parents=True, exist_ok=True)
    logging.basicConfig(
        filename=log_dir / "desktop.log",
        level=logging.INFO,
        format="%(asctime)s %(levelname)s %(message)s",
        encoding="utf-8",
    )


def acquire_single_instance(root: Path) -> bool:
    """Keep one server/scheduler process per writable data directory."""
    if os.name != "nt":
        return True
    import ctypes

    global _MUTEX_HANDLE
    mutex_suffix = sha256(str(root).lower().encode("utf-8")).hexdigest()[:16]
    _MUTEX_HANDLE = ctypes.windll.kernel32.CreateMutexW(
        None,
        False,
        f"Local\\GXDataPlatform_{mutex_suffix}",
    )
    return ctypes.windll.kernel32.GetLastError() != 183


def existing_runtime_url(root: Path) -> str | None:
    runtime_path = root / "runtime.json"
    try:
        runtime = json.loads(runtime_path.read_text(encoding="utf-8"))
        url = str(runtime["url"]).rstrip("/")
        with urllib.request.urlopen(f"{url}/health", timeout=3) as response:
            return url if response.status == 200 else None
    except Exception:
        return None


def prepare_user_data(root: Path) -> None:
    storage = root / "storage"
    storage.mkdir(parents=True, exist_ok=True)
    seed_storage = resource_root() / "seed" / "storage"
    seed_db = seed_storage / "data_exchange.db"
    target_db = storage / "data_exchange.db"
    if not target_db.exists():
        if not seed_db.exists():
            raise FileNotFoundError(f"missing packaged database seed: {seed_db}")
        shutil.copy2(seed_db, target_db)

    seed_snapshots = seed_storage / "snapshots"
    target_snapshots = storage / "snapshots"
    if seed_snapshots.exists() and not target_snapshots.exists():
        shutil.copytree(seed_snapshots, target_snapshots)
    target_snapshots.mkdir(parents=True, exist_ok=True)
    (storage / "price_evidence_snapshots").mkdir(parents=True, exist_ok=True)

    env_path = root / ".env"
    if not env_path.exists():
        env_path.write_text(
            "\n".join(
                [
                    "# GX Data Platform local settings. Never share this file.",
                    "DEEPSEEK_API_KEY=",
                    "DEEPSEEK_BASE_URL=https://api.deepseek.com",
                    "DEEPSEEK_MODEL=deepseek-v4-flash",
                    "DEEPSEEK_DEEP_MODEL=deepseek-v4-pro",
                    "AGENT_DAILY_CALL_LIMIT=100",
                    "AGENT_MONTHLY_BUDGET_CNY=50",
                    "",
                ]
            ),
            encoding="utf-8",
        )


def configure_environment(root: Path, port: int) -> None:
    storage = root / "storage"
    os.environ.update(
        {
            "DATA_EXCHANGE_HOME": str(root),
            "DATA_EXCHANGE_DB_PATH": str(storage / "data_exchange.db"),
            "DATA_EXCHANGE_SNAPSHOT_ROOT": str(storage / "snapshots"),
            "DATA_EXCHANGE_PRICE_SNAPSHOT_ROOT": str(storage / "price_evidence_snapshots"),
            "DATA_EXCHANGE_ENV_PATH": str(root / ".env"),
            "APP_HOST": "127.0.0.1",
            "APP_PORT": str(port),
            "APP_PUBLIC_MODE": "0",
            "APP_CORS_ORIGINS": f"http://127.0.0.1:{port},http://localhost:{port}",
            "GX_DESKTOP_MODE": "1",
            "ENABLE_SCHEDULER": "1",
            "INTEL_CRAWL_ON_START": os.environ.get("INTEL_CRAWL_ON_START", "0"),
        }
    )
    os.chdir(root)


def port_available(port: int) -> bool:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        return sock.connect_ex(("127.0.0.1", port)) != 0


def choose_port() -> int:
    requested = int(os.environ.get("GX_DESKTOP_PORT", str(DEFAULT_PORT)))
    for port in range(requested, requested + 20):
        if port_available(port):
            return port
    raise RuntimeError("No free local port is available for GX Data Platform")


def wait_until_ready(url: str, timeout: float = 90.0) -> None:
    deadline = time.monotonic() + timeout
    last_error: Exception | None = None
    while time.monotonic() < deadline:
        try:
            with urllib.request.urlopen(f"{url}/health", timeout=3) as response:
                if response.status == 200:
                    return
        except Exception as exc:
            last_error = exc
        time.sleep(0.5)
    raise RuntimeError(f"desktop server did not become ready: {last_error}")


def find_edge() -> Path | None:
    candidates = [
        Path(os.environ.get("PROGRAMFILES(X86)", "")) / "Microsoft/Edge/Application/msedge.exe",
        Path(os.environ.get("PROGRAMFILES", "")) / "Microsoft/Edge/Application/msedge.exe",
        Path(os.environ.get("LOCALAPPDATA", "")) / "Microsoft/Edge/Application/msedge.exe",
    ]
    return next((path for path in candidates if path.is_file()), None)


def open_desktop_window(url: str, root: Path) -> subprocess.Popen | None:
    edge = find_edge()
    if edge:
        profile = root / "browser-profile"
        profile.mkdir(parents=True, exist_ok=True)
        return subprocess.Popen(
            [
                str(edge),
                f"--app={url}/intelligence",
                f"--user-data-dir={profile}",
                "--no-first-run",
                "--disable-features=msEdgeSidebarV2",
            ],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
    webbrowser.open(f"{url}/intelligence")
    return None


def run_system_tray(url: str, root: Path, server) -> None:
    """Keep the local service alive and provide an explicit desktop exit."""
    import pystray
    from PIL import Image, ImageDraw

    image = Image.new("RGBA", (64, 64), (0, 0, 0, 0))
    draw = ImageDraw.Draw(image)
    draw.rounded_rectangle((7, 7, 57, 57), radius=14, fill=(35, 31, 44, 255))
    draw.ellipse((15, 15, 31, 31), fill=(255, 151, 88, 255))
    draw.ellipse((33, 15, 49, 31), fill=(142, 112, 255, 255))
    draw.rounded_rectangle((15, 35, 49, 47), radius=6, fill=(247, 244, 238, 255))

    def open_platform(icon, item) -> None:
        logging.info("Opening desktop window from system tray")
        open_desktop_window(url, root)

    def exit_platform(icon, item) -> None:
        logging.info("Exit requested from system tray")
        server.should_exit = True
        icon.stop()

    tray = pystray.Icon(
        APP_NAME,
        image,
        "GX 数据交易情报平台",
        menu=pystray.Menu(
            pystray.MenuItem("打开平台", open_platform, default=True),
            pystray.MenuItem("退出", exit_platform),
        ),
    )
    tray.run()


def write_runtime_status(root: Path, port: int) -> None:
    (root / "runtime.json").write_text(
        json.dumps(
            {"pid": os.getpid(), "port": port, "url": f"http://127.0.0.1:{port}"},
            ensure_ascii=False,
            indent=2,
        ),
        encoding="utf-8",
    )


def main() -> int:
    root = data_root()
    root.mkdir(parents=True, exist_ok=True)
    configure_logging(root)
    try:
        if not acquire_single_instance(root):
            url = existing_runtime_url(root)
            if url and os.environ.get("GX_DESKTOP_NO_BROWSER", "0").lower() not in {"1", "true", "yes"}:
                open_desktop_window(url, root)
                return 0
            raise RuntimeError("GX Data Platform is already running")

        prepare_user_data(root)
        port = choose_port()
        configure_environment(root, port)

        import uvicorn
        from server.app import app

        config = uvicorn.Config(
            app,
            host="127.0.0.1",
            port=port,
            log_level="info",
            access_log=False,
            log_config=None,
        )
        server = uvicorn.Server(config)
        server.install_signal_handlers = lambda: None
        server_thread = threading.Thread(target=server.run, name="desktop-web", daemon=False)
        server_thread.start()

        base_url = f"http://127.0.0.1:{port}"
        wait_until_ready(base_url)
        write_runtime_status(root, port)
        logging.info("GX Data Platform ready at %s", base_url)

        if os.environ.get("GX_DESKTOP_NO_BROWSER", "0").lower() in {"1", "true", "yes"}:
            server_thread.join()
            return 0

        open_desktop_window(base_url, root)
        run_system_tray(base_url, root, server)
        server.should_exit = True
        server_thread.join(timeout=20)
        return 0
    except Exception:
        logging.exception("GX Data Platform failed to start")
        try:
            if os.environ.get("GX_DESKTOP_NO_BROWSER", "0").lower() in {"1", "true", "yes"}:
                return 1
            import ctypes

            ctypes.windll.user32.MessageBoxW(
                0,
                f"GX 数据交易情报平台启动失败。\n请查看日志：{root / 'logs' / 'desktop.log'}",
                "GX Data Platform",
                0x10,
            )
        except Exception:
            pass
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
