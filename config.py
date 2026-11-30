import os

# @oltin_qanot_uz_bot tokeni
TOKEN = os.environ.get("BOT_TOKEN", "9073466221:AAGQpv2_6_6UNTg7sRGdPNPln9xgLDFXREs")

# Sizning Telegram ID raqamingiz (@userinfobot dan olingan raqamni yozishingiz ham mumkin)
env_admin = os.environ.get("ADMIN_ID", "")
ADMIN_CHAT_ID = int(env_admin) if env_admin.isdigit() else None

# Serverga yuk tushmasligi uchun ma'lumotlarni xotirada saqlash (soniyalarda)
CACHE_TTL = {
    "5m": 45,
    "15m": 60,
    "1h": 90,
    "4h": 600,
    "1d": 1800
}

# Signal aniqligi chegaralari (%)
MIN_CONFIDENCE = {
    "MAYDA": 76,   # M15 tezkor signallar uchun
    "KUCHLI": 80,  # H1 asosiy signallar uchun
    "KATTA": 82,   # H4 global signallar uchun
    "EXIT": 78     # Teskari harakatdan ogohlantirish uchun
}
