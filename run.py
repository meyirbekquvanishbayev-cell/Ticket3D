"""PyCharm entry point. Uses the selected Python environment."""

import sys, subprocess, os, webbrowser, time, threading, urllib.request
from pathlib import Path
from setup_env import init

root = Path(__file__).resolve().parent
backend = root / "backend"


def manage(*args):
    subprocess.run([sys.executable, "manage.py", *args], cwd=backend, check=True)


def open_page(url):
    for _ in range(60):
        time.sleep(0.4)
        try:
            with urllib.request.urlopen(url + "api/v1/health/", timeout=1) as r:
                if r.status == 200:
                    webbrowser.open(url)
                    return
        except OSError:
            pass


if __name__ == "__main__":
    init()
    try:
        from dotenv import load_dotenv
        import django, rest_framework, qrcode, reportlab, whitenoise, rest_framework_simplejwt, requests
    except ImportError:
        print("PyCharm terminalida quyidagini bajaring va Run tugmasini yana bosing.")
        print(f'"{sys.executable}" -m pip install -r "{backend / "requirements.txt"}"')
        sys.exit(1)
    load_dotenv(root / ".env")
    if os.getenv("PRODUCTION") == "1":
        sys.exit("run.py faqat mahalliy sinov uchun.")
    manage("migrate", "--noinput")
    if os.getenv("SEED_DEMO") == "1":
        manage("seed_demo")
    if "--setup" in sys.argv:
        sys.exit(0)
    port = int(os.getenv("PORT", "8081"))
    url = f"http://127.0.0.1:{port}/"
    print(url, flush=True)
    if "--no-browser" not in sys.argv:
        threading.Thread(target=open_page, args=(url,), daemon=True).start()

    def expire():
        while True:
            time.sleep(15)
            subprocess.run([sys.executable, "manage.py", "expire_holds"], cwd=backend)

    threading.Thread(target=expire, daemon=True).start()
    manage("runserver", f"127.0.0.1:{port}", "--noreload")
