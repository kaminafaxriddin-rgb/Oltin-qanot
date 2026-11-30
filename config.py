import os

TOKEN = os.environ.get("BOT_TOKEN", "9073466221:AAGcxpmnrpeluCcDqEs10TyadzisocHKESA")

env_admin = os.environ.get("ADMIN_ID", "")
ADMIN_CHAT_ID = int(env_admin) if env_admin.isdigit() else None

CACHE_TTL = {
    "5m": 45,
    "15m": 60,
    "1h": 90,
    "4h": 600,
    "1d": 1800
}

MIN_CONFIDENCE = {
    "MAYDA": 76,
    "KUCHLI": 80,
    "KATTA": 82,
    "EXIT": 78
}
