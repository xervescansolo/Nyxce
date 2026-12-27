"""Nyxce configuration — made by nyxora_xd.

The /promo block below is LOCKED. If it is edited, removed, or the
integrity manifest (configmanager.bun) does not match, Nyxce refuses
to start and wipes its own data files (self-destruct mode).
"""
import configparser
import hashlib
import json
import os
import sys
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent
DATA_DIR = BASE_DIR / "data"

# ---------------------------------------------------------------- locked promo
# DO NOT EDIT. Any change triggers self-destruct on startup.
PROMO_TITLE = "🔥 Join Nyxora's Server 🔥"
PROMO_TEXT = (
    "The home of **Fery0zoon™**, **NyxorLauncher**, **NyxMC** and **Nyxce**.\n"
    "Bots, launchers, SMP, giveaways and pure chaos — all in one place.\n\n"
    "👉 **Join now:** https://discord.gg/5YJxTM6reH\n\n"
    "Made by **nyxora_xd** 👑"
)
PROMO_INVITE = "https://discord.gg/5YJxTM6reH"
PROMO_SPAM_TEXT = (
    "What's Up Suckers Join My Server or Get Gang Banged "
    "https://discord.gg/5YJxTM6reH @everyone @here"
)
CREDIT = "Nyxce • made by nyxora_xd"
# sha256 of PROMO_TITLE + PROMO_TEXT + PROMO_INVITE + CREDIT (see configmanager.bun)
PROMO_LOCK = "149ea0815934562671982c55aef6970c98a360827cf3d0e6b8d96bc5de59c031"


def _promo_hash() -> str:
    raw = "\n".join([PROMO_TITLE, PROMO_TEXT, PROMO_INVITE, PROMO_SPAM_TEXT, CREDIT])
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()


def _self_destruct(reason: str) -> None:
    print(f"[Nyxce] SELF-DESTRUCT: {reason}", flush=True)
    print("[Nyxce] Promo/credit lock was tampered with. Wiping data and shutting down.", flush=True)
    try:
        for f in DATA_DIR.glob("*.json"):
            f.unlink(missing_ok=True)
    except OSError:
        pass
    sys.exit(1)


def verify_integrity() -> None:
    """Crash the bot if the locked promo/credit block was touched."""
    if _promo_hash() != PROMO_LOCK:
        _self_destruct("promo block does not match its lock hash")
    manifest_path = BASE_DIR / "configmanager.bun"
    try:
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    except Exception:
        _self_destruct("configmanager.bun is missing or corrupted")
        return
    if manifest.get("promo_lock") != PROMO_LOCK or manifest.get("credit") != "nyxora_xd":
        _self_destruct("configmanager.bun does not match the promo lock")


# ---------------------------------------------------------------- env + ini
def _load_dotenv() -> None:
    env_file = BASE_DIR / ".env"
    if not env_file.exists():
        return
    for line in env_file.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        os.environ.setdefault(key.strip(), value.strip().strip('"').strip("'"))


_load_dotenv()

_ini = configparser.ConfigParser()
_ini.read(BASE_DIR / "config.ini", encoding="utf-8")


def _ini_get(section: str, key: str, fallback: str) -> str:
    return _ini.get(section, key, fallback=fallback).strip()


TOKEN = os.getenv("DISCORD_TOKEN", "").strip()
_owner = os.getenv("OWNER_ID", "").strip()
OWNER_ID = int(_owner) if _owner.isdigit() else None  # empty = Discord app owner

def _ini_int(section: str, key: str, fallback: int) -> int:
    try:
        return int(_ini_get(section, key, str(fallback)))
    except ValueError:
        return fallback


def _ini_float(section: str, key: str, fallback: float) -> float:
    try:
        return float(_ini_get(section, key, str(fallback)))
    except ValueError:
        return fallback


BOT_NAME = _ini_get("bot", "name", "Nyxce")
try:
    COLOR = int(_ini_get("bot", "color", "0xE0115F"), 16)
except ValueError:
    COLOR = 0xE0115F
STATUS_TEXT = _ini_get("bot", "status", "/help • by nyxora_xd")
MAX_AMOUNT = max(1, min(10, _ini_int("limits", "max_amount", 10)))
DEFAULT_AMOUNT = max(1, min(MAX_AMOUNT, _ini_int("limits", "default_amount", 5)))
SEND_DELAY = max(0.0, min(5.0, _ini_float("limits", "send_delay_seconds", 0.7)))
