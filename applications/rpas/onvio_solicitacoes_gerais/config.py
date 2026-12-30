from pathlib import Path

DOWNLOADS_DIR = Path.home() / "Downloads"
DOWNLOADS_DIR.mkdir(parents=True, exist_ok=True)

chrome = {
    "url": "https://onvio.com.br/staff/#/dashboard-core-center",
    "args": [
        "--start-maximized",
        "--headless=new",
    ],
    "destination": str(DOWNLOADS_DIR),
}
