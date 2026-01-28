from pathlib import Path

import webview

from jobbot.presentation.ui_api import Api


def main():
    base_dir = Path(__file__).resolve().parent
    config_path = base_dir / "config.yaml"
    index_path = (base_dir / "ui" / "index.html").resolve()
    api = Api(base_dir, config_path)

    webview.create_window(
        "Job Bot",
        index_path.as_uri(),
        width=1100,
        height=760,
        resizable=True,
        js_api=api,
    )
    webview.start()


if __name__ == "__main__":
    main()
