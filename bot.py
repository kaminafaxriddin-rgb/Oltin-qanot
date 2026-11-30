import os
import asyncio
import datetime
import pytz
import aiohttp
from aiohttp import web
from aiogram import Bot, Dispatcher, types, F
from aiogram.types import InlineKeyboardMarkup, InlineKeyboardButton, ReplyKeyboardMarkup, KeyboardButton

BOT_TOKEN = os.getenv("BOT_TOKEN", "").strip()
TWELVE_DATA_KEY = os.getenv("TWELVE_DATA_KEY", "").strip()

TZ = pytz.timezone("Asia/Tashkent")
bot = Bot(token=BOT_TOKEN)
dp = Dispatcher()

last_signal = None
last_auto_sent_key = None
subscribers = set()

# --- 1. BIRINCHI NAVBATDA RENDER PORTINI OCHISH (100% LIVE UCHUN) ---
async def health_check(request):
    return web.Response(text="XM GOLD 24/7 AUTO SIGNAL BOT FAOL")

async def start_web_server():
    app = web.Application()
    app.router.add_get("/", health_check)
    runner = web.AppRunner(app)
    await runner.setup()
    port = int(os.environ.get("PORT", 10000))
    site = web.TCPSite(runner, "0.0.0.0", port)
    await site.start()
    print(f"WEB SERVER {port}-PORTDA OCHILDI", flush=True)

# --- 2. XM BIRJA VAQTI (24/7) ---
def check_xm_time():
    now = datetime.datetime.now(TZ)
    weekday = now.weekday()
    hour = now.hour

    if weekday >= 5:
        return False, "BUGUN DAM OLISH KUNI — XM BIRJASI YOPIQ (FAOLLIK: <code>0%</code>).\n⏰ DUSHANBA SOAT <b>04:00</b> DA OCHILADI."
    if weekday == 0 and hour < 4:
        return False, "XM BIRJASI HALI OCHILMAGAN (FAOLLIK: <code>0%</code>).\n⏰ BUGUN SOAT <b>04:00</b> DA OCHILADI."
    return True, "OK"

# --- 3. MATEMATIK INDIKATORLAR ---
def calc_ema(prices, period):
    if not prices:
        return 0.0
    k = 2 / (period + 1)
    ema = prices
    for p in prices[1:]:
        ema = (p * k) + (ema * (1 - k))
    return ema

def calc_rsi(prices, period=14):
    if len(prices) <= period:
        return 50.0
    gains, losses = [], []
    for i in range(1, len(prices)):
        diff = prices[i] - prices[i - 1]
        gains.append(max(diff, 0))
        losses.append(max(-diff, 0))
    avg_gain = sum(gains[-period:]) / period
    avg_loss = sum(losses[-period:]) / period
    if avg_loss == 0:
        return 100.0
    rs = avg_gain / avg_loss
    return 100 - (100 / (1 + rs))

def calc_atr(candles, period=14):
    if len(candles) <= period:
        return 5.0
    trs = []
    for i in range(1, len(candles)):
        h, l, prev_c = candles[i]["high"], candles[i]["low"], candles[i - 1]["close"]
        trs.append(max(h - l, abs(h - prev_c), abs(l - prev_c)))
    return sum(trs[-period:]) / period

# --- 4. XM NARXLARINI OLISH ---
async def fetch_candles(session, interval, size=80):
    url = f"https://twelvedata.com{interval}&outputsize={size}&apikey={TWELVE_DATA_KEY}"
    for _ in range(2):
        try:
            async with session.get(url, timeout=8) as resp:
                data = await resp.json()
                if "values" in data:
                    return [
                        {
                            "open": float(x["open"]),
                            "high": float(x["high"]),
                            "low": float(x["low"]),
                            "close": float(x["close"])
                        }
                        for x in reversed(data["values"])
                    ]
        except Exception:
            await asyncio.sleep(1.5)
    return []

async def evaluate_xm_pro(light_mode=False):
    async with aiohttp.ClientSession() as session:
        if light_mode:
            h1_c, m15_c = await asyncio.gather(
                fetch_candles(session, "1h", 80),
                fetch_candles(session, "15min", 60)
            )
            h4_c = h1_c
        else:
            h4_c, h1_c, m15_c = await asyncio.gather(
                fetch_candles(session, "4h", 60),
                fetch_candles(session, "1h", 80),
                fetch_candles(session, "15min", 60)
            )

    if not h1_c or not m15_c:
        return None

    price = round(m15_c[-1]["close"], 2)
    atr_h1 = round(calc_atr(h1_c, 14), 2)
    last_m15_move = round(abs(m15_c[-1]["high"] - m15_c[-1]["low"]), 2)

    lookback = min(48, len(h1_c))
    high_48h = round(max(x["high"] for x in h1_c[-lookback:]), 2)
    low_48h = round(min(x["low"] for x in h1_c[-lookback:]), 2)
    range_48h = round(high_48h - low_48h, 2)

    h1_closes = [x["close"] for x in h1_c]
    m15_closes = [x["close"] for x in m15_c]
    h4_closes = [x["close"] for x in h4_c] if h4_c else h1_closes

    sm_buy, sm_sell = 0, 0
    if price > calc_ema(m15_closes, 20): sm_buy += 2
    else: sm_sell += 2
    if price > calc_ema(m15_closes, 50): sm_buy += 2
    else: sm_sell += 2
    rsi_m15 = round(calc_rsi(m15_closes, 14), 1)
    if 50 < rsi_m15 < 72: sm_buy += 1
    elif 28 < rsi_m15 < 50: sm_sell += 1
    small_buy_pct = int(round((sm_buy / 5) * 100))
    small_sell_pct = int(round((sm_sell / 5) * 100))

    bg_buy, bg_sell = 0, 0
    if price > calc_ema(h1_closes, 20): bg_buy += 2
    else: bg_sell += 2
    if price > calc_ema(h1_closes, 50): bg_buy += 2
    else: bg_sell += 2
    rsi_h1 = round(calc_rsi(h1_closes, 14), 1)
    if 50 < rsi_h1 < 72: bg_buy += 1
    elif 28 < rsi_h1 < 50: bg_sell += 1
    big_buy_pct = int(round((bg_buy / 5) * 100))
    big_sell_pct = int(round((bg_sell / 5) * 100))

    h4_bull = price > calc_ema(h4_closes, 20)
    h4_pct = 85 if h4_bull else 15
    st_buy = (2 if h4_bull else 0) + (2 if bg_buy >= 4 else 0) + (1 if sm_buy >= 4 else 0)
    st_sell = (2 if not h4_bull else 0) + (2 if bg_sell >= 4 else 0) + (1 if sm_sell >= 4 else 0)
    strong_buy_pct = int(round((st_buy / 5) * 100))
    strong_sell_pct = int(round((st_sell / 5) * 100))

    avg_buy = int(round((small_buy_pct + big_buy_pct + strong_buy_pct) / 3))
    avg_sell = int(round((small_sell_pct + big_sell_pct + strong_sell_pct) / 3))

    if avg_buy >= avg_sell:
        top_badge = f"🟢 XM: {price}$ • BUY {avg_buy}% (24/7)"
    else:
        top_badge = f"🔴 XM: {price}$ • SELL {avg_sell}% (24/7)"

    return {
        "price": price,
        "top_badge": top_badge,
        "atr": atr_h1,
        "spike": last_m15_move > (atr_h1 * 2.5),
        "high_48h": high_48h,
        "low_48h": low_48h,
        "range_48h": range_48h,
        "h4_bull": h4_bull,
        "h4_pct": h4_pct,
        "sm_buy": small_buy_pct,
        "sm_sell": small_sell_pct,
        "bg_buy": big_buy_pct,
        "bg_sell": big_sell_pct,
        "st_buy": strong_buy_pct,
        "st_sell": strong_sell_pct,
        "avg_buy": avg_buy,
        "avg_sell": avg_sell
    }

# --- 5. JONLI FOIZLI KATTA HARFLI MENYU ---
def get_dashboard_menu(active_tab="general", d=None):
    def mark(tab, label):
        return f"• {label} •" if active_tab == tab else label

    if not d:
        status_label = "🛑 BIRJA YOPIQ (0%)"
        t_lbl = "📊 TAHLIL (0%)"
        v_lbl = "⏰ VAQT (0%)"
        s_lbl = "1️⃣ MAYDA (0%)"
        b_lbl = "2️⃣ KATTA (0%)"
        st_lbl = "3️⃣ KUCHLI (0%)"
        a_lbl = "📡 FAOL (0%)"
    else:
        status_label = d["top_badge"]
        avg_max = max(d["avg_buy"], d["avg_sell"])
        sm_max = max(d["sm_buy"], d["sm_sell"])
        bg_max = max(d["bg_buy"], d["bg_sell"])
        st_max = max(d["st_buy"], d["st_sell"])

        hour = datetime.datetime.now(TZ).hour
        sess_pct = 95 if 17 <= hour < 22 else (85 if 11 <= hour < 17 else (65 if 5 <= hour < 11 else 55))

        act_pct = 0
        if last_signal:
            entry, tp, cur = last_signal["entry"], last_signal["tp"], d["price"]
            dist = abs(tp - entry) or 0.1
            done = (cur - entry) if last_signal["side"] == "BUY" else (entry - cur)
            act_pct = max(0, min(100, int(round((done / dist) * 100))))

        t_lbl = f"📊 TAHLIL ({avg_max}%)"
        v_lbl = f"⏰ VAQT ({sess_pct}%)"
        s_lbl = f"1️⃣ MAYDA ({sm_max}%)"
        b_lbl = f"2️⃣ KATTA ({bg_max}%)"
        st_lbl = f"3️⃣ KUCHLI ({st_max}%)"
        a_lbl = f"📡 FAOL ({act_pct}%)"

    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text=status_label, callback_data=f"tab_{active_tab}")],
        [
            InlineKeyboardButton(text=mark("general", t_lbl), callback_data="tab_general"),
            InlineKeyboardButton(text=mark("schedule", v_lbl), callback_data="tab_schedule")
        ],
        [
            InlineKeyboardButton(text=mark("small", s_lbl), callback_data="tab_small"),
            InlineKeyboardButton(text=mark("big", b_lbl), callback_data="tab_big")
        ],
        [
            InlineKeyboardButton(text=mark("strong", st_lbl), callback_data="tab_strong"),
            InlineKeyboardButton(text=mark("active", a_lbl), callback_data="tab_active")
        ]
    ])

bottom_menu = ReplyKeyboardMarkup(
    keyboard=[[KeyboardButton(text="💎 XM GOLD TERMINAL")]],
    resize_keyboard=True
)

# --- 6. MATNLAR GENERATORI ---
async def build_signal_schedule(d):
    now = datetime.datetime.now(TZ)
    weekday = now.weekday()
    hour = now.hour
    now_str = now.strftime("%H:%M")

    next_m15_min = ((now.minute // 15) + 1) * 15
    if next_m15_min == 60:
        t_m15 = (now + datetime.timedelta(hours=1)).replace(minute=0, second=0)
    else:
        t_m15 = now.replace(minute=next_m15_min, second=0)
    t_h1 = (now + datetime.timedelta(hours=1)).replace(minute=0, second=0)

    m15_str = t_m15.strftime("%H:%M")
    h1_str = t_h1.strftime("%H:%M")

    if weekday >= 5 or (weekday == 0 and hour < 4):
        return (
            f"⏰ <b>24/7 SIGNAL VAQTI (XM JADVALI)</b>\n"
            f"────────────────────\n"
            f"🕒 <b>HOZIRGI VAQT:</b> <code>{now_str}</code> (FAOLLIK: <code>0%</code>)\n"
            f"🛑 <b>HOLAT:</b> DAM OLISH KUNI (BIRJA YOPIQ)\n\n"
            f"📌 <b>XULOSA:</b> DUSHANBA SOAT <b>04:00</b> DAN BOSHLAB KECHAYU KUNDUZ AVTOMATIK SIGNALLAR KELISHNI BOSHLAYDI."
        )

    price_info = f"<code>{d['price']}$</code>" if d else "YUKLANMOQDA"

    if 5 <= hour < 11:
        sessiya = "OSIYO SESSIYASI (FAOLLIK: 65%)"
    elif 11 <= hour < 17:
