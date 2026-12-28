"""Create a development .env once. No credentials are shipped in the archive."""

from pathlib import Path
from secrets import token_urlsafe


def init():
    root = Path(__file__).resolve().parent
    env = root / ".env"
    if not env.exists():
        template = (root / ".env.example").read_text(encoding="utf-8")
        with env.open("x", encoding="utf-8") as f:
            f.write(
                template.replace("GENERATE_SECRET", token_urlsafe(60)).replace(
                    "GENERATE_DB", token_urlsafe(25)
                )
            )
        env.chmod(0o600)
        print("Mahalliy .env yaratildi.")


if __name__ == "__main__":
    init()
