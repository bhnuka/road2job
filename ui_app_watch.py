import json
import threading
import time
from pathlib import Path

import webview

from jobbot.presentation.ui_api import Api


def start_watcher(window, api: Api, config_path: Path) -> None:
    last_mtime = None
    time.sleep(0.5)
    while True:
        time.sleep(1)
        if not config_path.exists():
            continue
        mtime = config_path.stat().st_mtime
        if last_mtime is None or mtime > last_mtime:
            last_mtime = mtime
            data = api.load_config()
            payload = json.dumps(data)
            window.evaluate_js(f"window.refreshFromConfig({payload})")


def main():
    base_dir = Path(__file__).resolve().parent
    config_path = base_dir / "config.yaml"
    index_path = (base_dir / "ui" / "index.html").resolve()
    api = Api(base_dir, config_path)

    window = webview.create_window(
        "Job Bot (Live)",
        index_path.as_uri(),
        width=1100,
        height=760,
        resizable=True,
        js_api=api,
    )

    def on_start():
        thread = threading.Thread(
            target=start_watcher,
            args=(window, api, config_path),
            daemon=True,
        )
        thread.start()

    webview.start(on_start)


if __name__ == "__main__":
    main()
