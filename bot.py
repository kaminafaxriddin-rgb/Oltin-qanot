import telebot
from telebot.types import InlineKeyboardMarkup, InlineKeyboardButton, ReplyKeyboardMarkup, KeyboardButton
import yfinance as yf
import pandas as pd
import numpy as np
import datetime
import pytz
from flask import Flask
import threading
import time
import os

# @oltin_qanot_uz_bot tokeni
TOKEN = os.environ.get("BOT_TOKEN", "9073466221:AAGQpv2_6_6UNTg7sRGdPNPln9xgLDFXREs")
bot = telebot.TeleBot(TOKEN)

# Telegram ID raqamingiz (@userinfobot dan olingan ID ni shu yerga yozishingiz ham mumkin, masalan: 123456789)
env_admin = os.environ.get("ADMIN_ID", "")
ADMIN_CHAT_ID = int(env_admin) if env_admin.isdigit() else None

SENT_SIGNALS = {"MAYDA": None, "KUCHLI": None, "KATTA": None}
ACTIVE_TRADE = None

# Serverga yuk tushmasligi va tez ishlashi uchun xotira (Kesh)
CACHE = {}
CACHE_TTL = {
    "5m": 45,
    "15m": 60,
    "1h": 90,
    "4h": 600,
    "1d": 1800
}

# Professional XM GOLD (XAU/USD Spot) tahlil tizimi
def analyze_xm_sniper(interval="1h"):
    now_ts = time.time()
    if interval in CACHE and (now_ts - CACHE[interval]["time"] < CACHE_TTL[interval]):
        return CACHE[interval]["data"]

    try:
        ticker = yf.Ticker("XAUUSD=X")
        period = "5d" if interval in ["5m", "15m"] else "3mo"
        df = ticker.history(period=period, interval=interval)
        
        if df.empty or len(df) < 55:
            ticker_alt = yf.Ticker("GC=F")
            df = ticker_alt.history(period=period, interval=interval)
            if df.empty or len(df) < 55:
                return 3637.50, "KUTISH", 50, 3627.50, 3655.50, 120, "MA'LUMOT KUTILMOQDA", False

        close = df['Close']
        high = df['High']
        low = df['Low']
        current_price = round(float(close.iloc[-1]), 2)

        # EMA 200, EMA 50 va EMA 21
        ema21 = close.ewm(span=21, adjust=False).mean().iloc[-1]
        ema50 = close.ewm(span=50, adjust=False).mean().iloc[-1]
        ema200 = close.ewm(span=200, adjust=False).mean().iloc[-1]

        # Ichimoku Tenkan-sen (9) va Kijun-sen (26)
        tenkan = (high.rolling(window=9).max() + low.rolling(window=9).min()) / 2
        kijun = (high.rolling(window=26).max() + low.rolling(window=26).min()) / 2
        cur_tenkan = float(tenkan.iloc[-1])
        cur_kijun = float(kijun.iloc[-1])

        # RSI (14) va Stochastic RSI
        delta = close.diff()
        gain = (delta.where(delta > 0, 0)).rolling(window=14).mean()
        loss = (-delta.where(delta < 0, 0)).rolling(window=14).mean()
        rs = gain / loss
        rsi = 100 - (100 / (1 + rs))
        cur_rsi = float(rsi.iloc[-1])

        min_rsi = rsi.rolling(window=14).min()
        max_rsi = rsi.rolling(window=14).max()
        stoch_rsi = ((rsi - min_rsi) / (max_rsi - min_rsi)) * 100
        cur_stoch = float(stoch_rsi.iloc[-1])

        # MACD (12, 26, 9)
        ema12 = close.ewm(span=12, adjust=False).mean()
        ema26 = close.ewm(span=26, adjust=False).mean()
        macd = ema12 - ema26
        signal_line = macd.ewm(span=9, adjust=False).mean()
        cur_macd = float(macd.iloc[-1])
        cur_sig = float(signal_line.iloc[-1])

        # ADX (14) va ATR (Xavfli tebranishni aniqlash uchun)
        plus_dm = high.diff()
        minus_dm = -low.diff()
        plus_dm[plus_dm < 0] = 0
        minus_dm[minus_dm < 0] = 0
        tr = pd.concat([high - low, (high - close.shift()).abs(), (low - close.shift()).abs()], axis=1).max(axis=1)
        atr = tr.rolling(window=14).mean()
        plus_di = 100 * (plus_dm.ewm(alpha=1/14).mean() / atr)
        minus_di = 100 * (minus_dm.ewm(alpha=1/14).mean() / atr)
        dx = (abs(plus_di - minus_di) / (plus_di + minus_di)) * 100
        adx = float(dx.ewm(alpha=1/14).mean().iloc[-1])
        cur_atr = float(atr.iloc[-1])
        avg_atr = float(atr.rolling(window=30).mean().iloc[-1])

        # Keskin yangilik sakrashi (News Spike) tekshiruvi
        is_news_spike = cur_atr > (avg_atr * 1.8) if not np.isnan(avg_atr) else False

        buy_score = 0
        sell_score = 0

        # 1. Trend (EMA) -> 30 ball
        if current_price > ema200 and ema21 > ema50 > ema200:
            buy_score += 30
        elif current_price < ema200 and ema21 < ema50 < ema200:
            sell_score += 30
        elif current_price > ema50:
            buy_score += 18
        else:
            sell_score += 18

        # 2. Ichimoku -> 20 ball
        if cur_tenkan > cur_kijun and current_price > cur_kijun:
            buy_score += 20
        elif cur_tenkan < cur_kijun and current_price < cur_kijun:
            sell_score += 20

        # 3. MACD -> 20 ball
        if cur_macd > cur_sig and cur_macd > 0:
            buy_score += 20
        elif cur_macd < cur_sig and cur_macd < 0:
            sell_score += 20
        elif cur_macd > cur_sig:
            buy_score += 12
        else:
            sell_score += 12

        # 4. RSI va StochRSI -> 15 ball
        if 30 <= cur_rsi <= 58 and cur_stoch < 45:
            buy_score += 15
        elif 42 <= cur_rsi <= 70 and cur_stoch > 55:
            sell_score += 15

        # 5. ADX -> 15 ball
        if adx >= 24:
            if buy_score > sell_score: buy_score += 15
            else: sell_score += 15
        elif adx >= 18:
            if buy_score > sell_score: buy_score += 8
            else: sell_score += 8

        # Pips diapazoni (Maydadan kattagacha)
        raw_pips = int(cur_atr * 10 * 2.3)
        if interval in ["5m", "15m"]:
            target_pips = max(60, min(140, raw_pips))
        elif interval == "1h":
            target_pips = max(150, min(280, raw_pips))
        else:
            target_pips = max(250, min(500, raw_pips))

        sl_pips = max(45, int(target_pips * 0.45))
        target_diff = round(target_pips / 10.0, 2)
        sl_diff = round(sl_pips / 10.0, 2)

        if adx < 15 and abs(buy_score - sell_score) < 20:
            direction = "KUTISH (FLET)"
            percent = 52
            sl = round(current_price - sl_diff, 2)
            tp = round(current_price + target_diff, 2)
        elif buy_score >= sell_score:
            direction = "BUY"
            percent = min(98, max(68, buy_score))
            sl = round(current_price - sl_diff, 2)
            tp = round(current_price + target_diff, 2)
        else:
            direction = "SELL"
            percent = min(98, max(68, sell_score))
            sl = round(current_price + sl_diff, 2)
            tp = round(current_price - target_diff, 2)

        details = f"RSI:{round(cur_rsi,1)} | ADX:{round(adx,1)} | ICHIMOKU:{'BUY' if cur_tenkan>cur_kijun else 'SELL'}"
        result = (current_price, direction, percent, sl, tp, target_pips, details, is_news_spike)
        CACHE[interval] = {"time": now_ts, "data": result}
        return result

    except Exception:
        if interval in CACHE:
            return CACHE[interval]["data"]
        return 3637.50, "KUTISH", 50, 3627.50, 3655.50, 120, "ULANISH TEKSHIRILMOQDA", False

# Aniq soniyali Toshkent vaqti
def get_tashkent_time_data():
    tz = pytz.timezone('Asia/Tashkent')
    now_dt = datetime.datetime.now(tz)
    hour = now_dt.hour
    now_str = now_dt.strftime("%H:%M:%S")

    next_min = ((now_dt.minute // 15) + 1) * 15
    if next_min == 60:
        next_signal_dt = now_dt.replace(minute=0, second=0, microsecond=0) + datetime.timedelta(hours=1)
    else:
        next_signal_dt = now_dt.replace(minute=next_min, second=0, microsecond=0)
    
    end_signal_dt = next_signal_dt + datetime.timedelta(minutes=15)
    remaining_sec = int((next_signal_dt - now_dt).total_seconds())
    rem_m, rem_s = divmod(remaining_sec, 60)

    next_str = next_signal_dt.strftime("%H:%M:%S")
    end_str = end_signal_dt.strftime("%H:%M:%S")

    if 17 <= hour < 22:
        session = "Amerika / Nyu-York (Eng kuchli davr)"
        per_vaqt = 95
        when_comes = f"{next_str} da keladi (yana {rem_m} daqiqa {rem_s} soniya qoldi)"
        when_ends = f"{end_str} da tugaydi (Sessiya yakuni: 22:00:00)"
        sig_type = "Mayda (60-140 pips) dan Katta (250-500 pips) gacha barcha signallar"
        status = "XM ilovasida eng yuqori aniqlik vaqti"
    elif 13 <= hour < 17:
        session = "Yevropa / London (Kuchli impuls)"
        per_vaqt = 88
        when_comes = f"{next_str} da keladi (yana {rem_m} daqiqa {rem_s} soniya qoldi)"
        when_ends = f"{end_str} da tugaydi (Amerika sessiyasi: 17:00:00)"
        sig_type = "Mayda va Kuchli Trend signallar (100-300 pips)"
        status = "XM ilovasida savdoga kirish mumkin"
    elif 5 <= hour < 13:
        session = "Osiyo sessiyasi (Tinch davr)"
        per_vaqt = 74
        when_comes = f"{next_str} da mayda signal keladi (Katta signal: 13:00:00 da)"
        when_ends = f"{end_str} da tugaydi (Sessiya yakuni: 13:00:00)"
        sig_type = "Mayda signallar (60-140 pips)"
        status = "Mayda signallar uchun qulay vaqt"
    else:
        session = "Tungi sokin davr"
        per_vaqt = 62
        when_comes = f"Navbatdagi tekshiruv: {next_str} (Asosiy katta signal: 13:00:00 da)"
        when_ends = f"{end_str} da joriy sham tugaydi"
        sig_type = "Faqat aniq tasdiqlangan mayda va tungi signallar"
        status = "24/7 kuzatuv faol — kuchli nuqta chiqsa xabar beradi"

    time_text = (
        f"XM GOLD VAQT VA SIGNAL JADVALI (TOSHKENT)\n"
        f"Hozirgi aniq vaqt: {now_str}\n"
        f"Sessiya: {session} ({per_vaqt}%)\n"
        f"Keyingi signal kelishi: {when_comes}\n"
        f"Signal tugashi: {when_ends}\n"
        f"Keladigan signal turi: {sig_type}\n"
        f"Holat: {status}"
    )
    return per_vaqt, now_str, time_text

def get_all_xm_full_scanner():
    price, dir_h1, per_h1, sl_h1, tp_h1, pips_h1, det_h1, spike_h1 = analyze_xm_sniper("1h")
    _, dir_d1, per_d1, _, _, _, _, _ = analyze_xm_sniper("1d")
    _, dir_h4, per_h4, sl_h4, tp_h4, pips_h4, det_h4, _ = analyze_xm_sniper("4h")
    _, dir_m15, per_m15, sl_m15, tp_m15, pips_m15, det_m15, spike_m15 = analyze_xm_sniper("15m")
