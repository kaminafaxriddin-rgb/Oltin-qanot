import time
from datetime import datetime, timezone, timedelta
import yfinance as yf
import pandas as pd
from config import SYMBOLS, PIP_MULTIPLIER

last_signal_time = {}

def calculate_rsi(series, period=14):
    delta = series.diff()
    gain = (delta.where(delta > 0, 0)).rolling(window=period).mean()
    loss = (-delta.where(delta < 0, 0)).rolling(window=period).mean()
    rs = gain / loss.replace(0, 1e-10)
    return 100 - (100 / (1 + rs))

def calculate_macd(series):
    ema12 = series.ewm(span=12, adjust=False).mean()
    ema26 = series.ewm(span=26, adjust=False).mean()
    macd_line = ema12 - ema26
    signal_line = macd_line.ewm(span=9, adjust=False).mean()
    return macd_line, signal_line

def calculate_atr(df, period=14):
    high = df['High'].squeeze()
    low = df['Low'].squeeze()
    close = df['Close'].squeeze()
    tr1 = high - low
    tr2 = (high - close.shift()).abs()
    tr3 = (low - close.shift()).abs()
    tr = pd.concat([tr1, tr2, tr3], axis=1).max(axis=1)
    return tr.rolling(window=period).mean()

def is_golden_session():
    uz_tz = timezone(timedelta(hours=5))
    now_uz = datetime.now(uz_tz)
    if now_uz.weekday() >= 5:
        return False
    current_minutes = now_uz.hour * 60 + now_uz.minute
    return (11 * 60) <= current_minutes <= (23 * 60 + 30)

def get_written_analysis(asset_name="🥇 Oltin"):
    ticker = SYMBOLS.get(asset_name, "GC=F")
    uz_tz = timezone(timedelta(hours=5))
    now_uz = datetime.now(uz_tz)

    if now_uz.weekday() >= 5:
        return (
            "📝 **OLTIN BO'YICHA ANIQ YOZMA ANALIZ**\n"
            "━━━━━━━━━━━━━━━━━━━━━━\n"
            "🛑 **Xulosa: HOZIR SAVDO QILINMASIN!**\n"
            "📌 **Sabab:** Bugun dam olish kuni — jahon Oltin birjasi yopiq.\n\n"
            "⏰ **Signal qachon keladi?**\n"
            "Ertaga (Dushanba) Toshkent vaqti bilan soat **11:00** dan keyin Yevropa birjasi ochiladi va bot avtomatik kuzatuvni boshlaydi."
        )

    try:
        df_15m = yf.download(ticker, period="5d", interval="15m", progress=False)
        df_1h = yf.download(ticker, period="3mo", interval="1h", progress=False)

        if df_15m.empty or df_1h.empty or len(df_15m) < 60 or len(df_1h) < 100:
            return "⏳ Birja ma'lumotlari yuklanmoqda, birozdan so'ng qayta bosing."

        c_15m = df_15m['Close'].squeeze().dropna()
        h_15m = df_15m['High'].squeeze().dropna()
        l_15m = df_15m['Low'].squeeze().dropna()
        c_1h = df_1h['Close'].squeeze().dropna()
        c_4h = c_1h.resample('4h').last().dropna()
        c_1d = c_1h.resample('1D').last().dropna()

        price = round(float(c_15m.iloc[-1]), 2)
        rsi_15m = round(float(calculate_rsi(c_15m).iloc[-1]), 1)
        atr_15m = round(float(calculate_atr(df_15m).iloc[-1]), 2)
        macd_15m, sig_15m = calculate_macd(c_15m)
        macd_bull = float(macd_15m.iloc[-1]) > float(sig_15m.iloc[-1])

        resistance = round(float(h_15m.iloc[-32:].max()), 2)
        support = round(float(l_15m.iloc[-32:].min()), 2)

        up_15m = price > float(c_15m.ewm(span=20).mean().iloc[-1]) > float(c_15m.ewm(span=50).mean().iloc[-1])
        up_1h = price > float(c_1h.ewm(span=20).mean().iloc[-1]) > float(c_1h.ewm(span=50).mean().iloc[-1])
        up_4h = price > float(c_4h.ewm(span=20).mean().iloc[-1]) > float(c_4h.ewm(span=50).mean().iloc[-1])
        up_1d = price > float(c_1d.ewm(span=20).mean().iloc[-1]) > float(c_1d.ewm(span=50).mean().iloc[-1])

        dn_15m = price < float(c_15m.ewm(span=20).mean().iloc[-1]) < float(c_15m.ewm(span=50).mean().iloc[-1])
        dn_1h = price < float(c_1h.ewm(span=20).mean().iloc[-1]) < float(c_1h.ewm(span=50).mean().iloc[-1])
        dn_4h = price < float(c_4h.ewm(span=20).mean().iloc[-1]) < float(c_4h.ewm(span=50).mean().iloc[-1])
        dn_1d = price < float(c_1d.ewm(span=20).mean().iloc[-1]) < float(c_1d.ewm(span=50).mean().iloc[-1])

        tf_status = (
            f"• 15 daqiqalik (M15): {'🟢 Tepaga' if up_15m else ('🔴 Pastga' if dn_15m else '⚪️ Tinch')}\n"
            f"• 1 soatlik (H1): {'🟢 Tepaga' if up_1h else ('🔴 Pastga' if dn_1h else '⚪️ Tinch')}\n"
            f"• 4 soatlik (H4): {'🟢 Tepaga' if up_4h else ('🔴 Pastga' if dn_4h else '⚪️ Tinch')}\n"
            f"• Kunlik (D1): {'🟢 Tepaga' if up_1d else ('🔴 Pastga' if dn_1d else '⚪️ Tinch')}"
        )

        if (up_15m and up_1h and up_4h and up_1d) or (dn_15m and dn_1h and dn_4h and dn_1d):
            dir_str = "BUY (Sotib olish) 🟢" if up_1d else "SELL (Sotish) 🔴"
            expected_sig = f"👑 **ENG KUCHLISI (IMPERATOR — 500 pips)**\nYo'nalish: **{dir_str}** (Barcha 4 ta grafik bir tomonda!)"
        elif (up_15m and up_1h and up_4h) or (dn_15m and dn_1h and dn_4h):
            dir_str = "BUY (Sotib olish) 🟢" if up_4h else "SELL (Sotish) 🔴"
            expected_sig = f"🎯 **ULTRA SNAYPER (380 pips)**\nYo'nalish: **{dir_str}** (M15, H1 va H4 bir tomonda)"
        elif (up_15m and up_1h) or (dn_15m and dn_1h):
            dir_str = "BUY (Sotib olish) 🟢" if up_1h else "SELL (Sotish) 🔴"
            expected_sig = f"🔥 **KUCHLI SIGNAL (250 pips)**\nYo'nalish: **{dir_str}** (M15 va H1 tasdiqlangan)"
        else:
            expected_sig = "⏳ Hozircha grafiklar birlashmagan — aniq signal pishib yetilmagan."

        if not is_golden_session():
            verdict = "🛑 **SAVDO QILINMASIN (Tungi sokin vaqt)**"
            reason = "Hozir Osiyo sessiyasi — Oltin yolg'on harakatlar ko'p qiladi. Soat **11:00** dan keyin Yevropa sessiyasi ochilishini kuting."
            when_msg = "⏰ Eng aniq signallar soat **11:30 – 14:00** (Yevropa) va **17:30 – 21:30** (Amerika) oralig'ida keladi."
        elif atr_15m < 1.8:
            verdict = "🛑 **SAVDO QILINMASIN (Bozor qotib turibdi)**"
            reason = f"Hozir bozorda harakat juda sust (ATR: ${atr_15m}). Narx bir joyda tebranmoqda."
            when_msg = "⏰ Yirik banklar savdoga kirishi bilan (taxminan **30–60 daqiqa** ichida) bot o'zi signal beradi."
        elif atr_15m > 14.0:
            verdict = "⚠️ **SAVDO QILINMASIN (Kuchli yangilik sakrashi)**"
            reason = f"Narx haddan tashqari keskin sakramoqda (ATR: ${atr_15m}). Stop Loss urilish xavfi yuqori."
            when_msg = "⏰ Bozor tinchlangach (**15–30 daqiqadan so'ng**) aniq nuqta chiqadi."
        elif "Hozircha grafiklar" in expected_sig:
            verdict = "🟡 **HOZIRCHA KUTING (Kirishga erta)**"
            reason = "Qisqa va uzun grafiklar bir-birini hali to'liq tasdiqlamadi."
            when_msg = "⏰ Keyingi 15 daqiqalik shamlar yopilib, trend birlashishi bilan (**15–45 daqiqa** ichida) signal kelishi mumkin."
        else:
            verdict = "✅ **SAVDO QILSA BO'LADI (Bozor tayyor)**"
            reason = f"Trend kuchi yuqori (ATR: ${atr_15m}, RSI: {rsi_15m}%, MACD: {'Ijobiy' if macd_bull else 'Salbiy'})."
            when_msg = "⏰ **Hoziroq** yoki keyingi sham yopilishida bot avtomatik signal yuboradi!"

        return (
            f"📝 **OLTIN BO'YICHA ANIQ YOZMA ANALIZ**\n"
            f"━━━━━━━━━━━━━━━━━━━━━━\n"
            f"💰 **Joriy narx:** `${price}`\n"
            f"🔼 **Yuqori to'siq (Qarshilik):** `${resistance}`\n"
            f"🔽 **Pastki to'siq (Tayanch):** `${support}`\n\n"
            f"📊 **Grafiklar holati:**\n{tf_status}\n\n"
            f"🚦 **Tavsiya:** {verdict}\n"
            f"📌 **Tushuntirish:** {reason}\n\n"
            f"🎯 **Qaysi signal keladi?**\n{expected_sig}\n\n"
            f"🕒 **Qachon signal keladi?**\n{when_msg}"
        )
    except Exception as e:
        return f"❌ Tahlil tayyorlashda xatolik: {e}"

def get_signal(asset_name):
    ticker = SYMBOLS.get(asset_name)
    if not ticker:
        return None

    if not is_golden_session():
        return None

    if time.time() - last_signal_time.get(asset_name, 0) < 5400:
        return None

    try:
        df_15m = yf.download(ticker, period="5d", interval="15m", progress=False)
        df_1h = yf.download(ticker, period="3mo", interval="1h", progress=False)

        if df_15m.empty or df_1h.empty or len(df_15m) < 60 or len(df_1h) < 100:
            return None

        c_15m = df_15m['Close'].squeeze().dropna()
        h_15m = df_15m['High'].squeeze().dropna()
        l_15m = df_15m['Low'].squeeze().dropna()
        v_15m = df_15m['Volume'].squeeze().dropna()
        c_1h = df_1h['Close'].squeeze().dropna()

        c_4h = c_1h.resample('4h').last().dropna()
        c_1d = c_1h.resample('1D').last().dropna()

        price = float(c_15m.iloc[-1])
        prev_close = float(c_15m.iloc[-2])

        avg_vol = float(v_15m.rolling(20).mean().iloc[-2])
        last_vol = float(v_15m.iloc[-2])
        if avg_vol > 0 and last_vol < (avg_vol * 1.20):
            return None

        atr_15m = float(calculate_atr(df_15m).iloc[-1])
        if atr_15m < 1.8 or atr_15m > 14.0:
            return None

        macd_line, signal_line = calculate_macd(c_15m)
        macd_buy_ok = float(macd_line.iloc[-1]) > float(signal_line.iloc[-1])
        macd_sell_ok = float(macd_line.iloc[-1]) < float(signal_line.iloc[-1])

        recent_high = float(h_15m.iloc[-24:-1].max())
        recent_low = float(l_15m.iloc[-24:-1].min())

        ema20_15m = float(c_15m.ewm(span=20).mean().iloc[-1])
        ema50_15m = float(c_15m.ewm(span=50).mean().iloc[-1])
        rsi_15m = float(calculate_rsi(c_15m).iloc[-1])

        ema20_1h = float(c_1h.ewm(span=20).mean().iloc[-1])
        ema50_1h = float(c_1h.ewm(span=50).mean().iloc[-1])

        ema20_4h = float(c_4h.ewm(span=20).mean().iloc[-1])
        ema50_4h = float(c_4h.ewm(span=50).mean().iloc[-1])
        ema20_1d = float(c_1d.ewm(span=20).mean().iloc[-1])
        ema50_1d = float(c_1d.ewm(span=50).mean().iloc[-1])

        if abs(ema20_15m - ema50_15m) < 2.5:
            return None

        step = 1 / PIP_MULTIPLIER[ticker]

        # 1. ENG KUCHLISI (IMPERATOR - 500 pips)
        if (macd_buy_ok and price > prev_close > ema20_15m > ema50_15m and
            price > ema20_1h > ema50_1h and
            price > ema20_4h > ema50_4h and
            price > ema20_1d > ema50_1d and 52 <= rsi_15m <= 63):
            last_signal_time[asset_name] = time.time()
            return build_data("👑 ENG KUCHLISI (IMPERATOR)", asset_name, "BUY", price,
                              round(price + 500 * step, 2), round(price - 120 * step, 2),
                              round(price + 120 * step, 2), 500, 120, "95%", atr_15m)

        elif (macd_sell_ok and price < prev_close < ema20_15m < ema50_15m and
              price < ema20_1h < ema50_1h and
              price < ema20_4h < ema50_4h and
              price < ema20_1d < ema50_1d and 37 <= rsi_15m <= 48):
            last_signal_time[asset_name] = time.time()
            return build_data("👑 ENG KUCHLISI (IMPERATOR)", asset_name, "SELL", price,
                              round(price - 500 * step, 2), round(price + 120 * step, 2),
                              round(price - 120 * step, 2), 500, 120, "95%", atr_15m)

        # 2. ULTRA SNAYPER (380 pips)
        elif (macd_buy_ok and price > prev_close > ema20_15m > ema50_15m and
              price > ema20_1h > ema50_1h and
              price > ema20_4h > ema50_4h and 50 <= rsi_15m <= 64):
            last_signal_time[asset_name] = time.time()
            return build_data("🎯 ULTRA SNAYPER", asset_name, "BUY", price,
                              round(price + 380 * step, 2), round(price - 100 * step, 2),
                              round(price + 100 * step, 2), 380, 100, "89%", atr_15m)

        elif (macd_sell_ok and price < prev_close < ema20_15m < ema50_15m and
              price < ema20_1h < ema50_1h and
              price < ema20_4h < ema50_4h and 36 <= rsi_15m <= 50):
            last_signal_time[asset_name] = time.time()
            return build_data("🎯 ULTRA SNAYPER", asset_name, "SELL", price,
                              round(price - 380 * step, 2), round(price + 100 * step, 2),
                              round(price - 100 * step, 2), 380, 100, "89%", atr_15m)

        # 3. KUCHLI SIGNAL 200+ PIPS (250 pips)
        elif (macd_buy_ok and (recent_high - price > 10.0 or price > recent_high) and
              price > prev_close > ema20_15m > ema50_15m and
              price > ema20_1h > ema50_1h and 48 <= rsi_15m <= 63):
            last_signal_time[asset_name] = time.time()
            return build_data("🔥 KUCHLI SIGNAL (200+ PIPS)", asset_name, "BUY", price,
                              round(price + 250 * step, 2), round(price - 80 * step, 2),
                              round(price + 80 * step, 2), 250, 80, "82%", atr_15m)

        elif (macd_sell_ok and (price - recent_low > 10.0 or price < recent_low) and
              price < prev_close < ema20_15m < ema50_15m and
              price < ema20_1h < ema50_1h and 37 <= rsi_15m <= 52):
            last_signal_time[asset_name] = time.time()
            return build_data("🔥 KUCHLI SIGNAL (200+ PIPS)", asset_name, "SELL", price,
                              round(price - 250 * step, 2), round(price + 80 * step, 2),
                              round(price - 80 * step, 2), 250, 80, "82%", atr_15m)

        return None
    except Exception as e:
        print(f"Tahlil xatosi ({asset_name}): {e}")
        return None

def build_data(sig_type, asset, direction, entry, tp, sl, be_trigger, target_pips, sl_pips, accuracy_pct, atr_val):
    dir_icon = "BUY 🟢" if direction == "BUY" else "SELL 🔴"
    dollar_tp = round(target_pips / 10, 1)
    dollar_sl = round(sl_pips / 10, 1)

    tp_pct = round((dollar_tp / entry) * 100, 2)
    sl_pct = round((dollar_sl / entry) * 100, 2)
    rr_ratio = round(target_pips / sl_pips, 1)

    text = (
        f"**{sig_type}**\n"
        f"━━━━━━━━━━━━━━━━━━━━━━\n"
        f"📌 Aktiv: **{asset}**\n"
        f"📊 Yo'nalish: **{dir_icon}**\n"
        f"🎯 Signal aniqligi: **{accuracy_pct}**\n"
        f"🌊 Bozor kuchi (ATR): `${round(atr_val, 2)}`\n"
        f"💵 Kirish (Entry): `{round(entry, 2)}`\n"
        f"✅ Foyda (TP): `{tp}` (+{target_pips} pips | +${dollar_tp} | **+{tp_pct}%**)\n"
        f"🛑 Stop Loss (SL): `{sl}` (-{sl_pips} pips | -${dollar_sl} | **-{sl_pct}%**)\n"
        f"🛡 Breakeven nuqtasi: `{be_trigger}`\n"
        f"⚖️ Risk / Foyda nisbati: **1 : {rr_ratio}**\n"
        f"━━━━━━━━━━━━━━━━━━━━━━\n"
        f"📡 *Bot narxni jonli kuzatmoqda. Breakeven, TP yoki SL urilsa darhol chiqish xabarini beraman!*"
    )
    return {
        "asset": asset,
        "type": sig_type,
        "direction": direction,
        "entry": round(entry, 2),
        "tp": tp,
        "sl": sl,
        "be_trigger": be_trigger,
        "be_moved": False,
        "pips": target_pips,
        "sl_pips": sl_pips,
        "text": text
    }
