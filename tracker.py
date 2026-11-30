import datetime
import pytz
import time
import config
from analyzer import analyze_xm_sniper
from config import MIN_CONFIDENCE

SENT_SIGNALS = {"MAYDA": None, "KUCHLI": None, "KATTA": None}
ACTIVE_TRADE = None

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
    _, dir_m5, per_m5, _, _, _, _, _ = analyze_xm_sniper("5m")

    directions = [dir_m15, dir_h1, dir_h4]
    if directions.count("BUY") == 3 or directions.count("SELL") == 3:
        per_h1 = min(99, per_h1 + 5)
        grade_text = "ULTRA SNAYPER (MAYDA + KUCHLI + KATTA 100% BIR YO'NALISHDA)"
    elif directions.count(dir_h1) >= 2 and "KUTISH" not in dir_h1:
        grade_text = "KUCHLI TASDIQLANGAN SIGNAL (2/3 DARAJA BIR XIL)"
    else:
        grade_text = "BOSQICHMA-BOSQICH KUZATUV (HAR BIR SIGNAL ALOHIDA NAZORATDA)"

    if spike_h1 or spike_m15:
        grade_text += " | DIQQAT: BOZORDA KUCHLI YANGILIK TEBRANISHI BOR!"

    per_tahlil = int((per_d1 + per_h4 + per_h1 + per_m15) / 4)
    per_vaqt, now_str, time_text = get_tashkent_time_data()

    return {
        "price": price, "direction": dir_h1, "per_h1": per_h1,
        "sl_h1": sl_h1, "tp_h1": tp_h1, "pips_h1": pips_h1, "det_h1": det_h1,
        "dir_m15": dir_m15, "per_m15": per_m15, "sl_m15": sl_m15, "tp_m15": tp_m15, "pips_m15": pips_m15, "det_m15": det_m15,
        "dir_h4": dir_h4, "per_h4": per_h4, "sl_h4": sl_h4, "tp_h4": tp_h4, "pips_h4": pips_h4, "det_h4": det_h4,
        "per_m5": per_m5, "per_tahlil": per_tahlil, "per_vaqt": per_vaqt,
        "grade_text": grade_text, "now": now_str, "time_text": time_text
    }

def start_auto_watcher(bot, menu_builder):
    global SENT_SIGNALS, ACTIVE_TRADE
    while True:
        try:
            chat_id = config.ADMIN_CHAT_ID
            if chat_id is not None:
                data = get_all_xm_full_scanner()

                # Teskari harakat (EXIT) himoyasi
                if ACTIVE_TRADE is not None and "KUTISH" not in data["direction"]:
                    if ACTIVE_TRADE["direction"] != data["direction"] and data["per_h1"] >= MIN_CONFIDENCE["EXIT"]:
                        exit_msg = (
                            f"DIQQAT! TESKARI HARAKAT (SAVDODAN CHIQING - EXIT)\n\n"
                            f"Avvalgi {ACTIVE_TRADE['direction']} ({ACTIVE_TRADE['entry']}$) signali o'zgardi.\n"
                            f"Joriy XM narxi: {data['price']}$\n"
                            f"Yangi yo'nalish: {data['direction']} ({data['per_h1']}%)\n"
                            f"Tavsiya: Zararni oldini olish uchun bitimni yoping!"
                        )
                        bot.send_message(chat_id, exit_msg)
                        ACTIVE_TRADE = None

                # 1-DARAJA: MAYDA SIGNAL (M15)
                if "KUTISH" not in data["dir_m15"] and data["per_m15"] >= MIN_CONFIDENCE["MAYDA"]:
                    key_m15 = f"{data['dir_m15']}_{round(data['price'], 0)}"
                    if SENT_SIGNALS["MAYDA"] != key_m15:
                        msg = (
                            f"1-DARAJA: YANGI MAYDA SIGNAL KELDI (M15 TEZKOR)\n\n"
                            f"Yo'nalish: {data['dir_m15']} ({data['per_m15']}%)\n"
                            f"Kirish (Entry): {data['price']}$\n"
                            f"Maqsad (TP): {data['tp_m15']}$ ({data['pips_m15']} pips)\n"
                            f"Himoya (SL): {data['sl_m15']}$\n"
                            f"Vaqt (Toshkent): {data['now']}\n"
                            f"Tahlil: {data['det_m15']}"
                        )
                        bot.send_message(chat_id, msg, reply_markup=menu_builder(data))
                        SENT_SIGNALS["MAYDA"] = key_m15

                # 2-DARAJA: KUCHLI SIGNAL (H1)
                if "KUTISH" not in data["direction"] and data["per_h1"] >= MIN_CONFIDENCE["KUCHLI"]:
                    key_h1 = f"{data['direction']}_{round(data['price'], 0)}"
                    if SENT_SIGNALS["KUCHLI"] != key_h1:
                        msg = (
                            f"2-DARAJA: YANGI KUCHLI SIGNAL KELDI (H1 ASOSIY)\n\n"
                            f"Yo'nalish: {data['direction']} ({data['per_h1']}%)\n"
                            f"Kirish (Entry): {data['price']}$\n"
                            f"Maqsad (TP): {data['tp_h1']}$ ({data['pips_h1']} pips)\n"
                            f"Himoya (SL): {data['sl_h1']}$\n"
                            f"Vaqt (Toshkent): {data['now']}\n"
                            f"Tahlil: {data['det_h1']}"
                        )
                        bot.send_message(chat_id, msg, reply_markup=menu_builder(data))
                        SENT_SIGNALS["KUCHLI"] = key_h1
                        ACTIVE_TRADE = {"direction": data["direction"], "entry": data["price"]}

                # 3-DARAJA: KATTA SIGNAL (H4)
                if "KUTISH" not in data["dir_h4"] and data["per_h4"] >= MIN_CONFIDENCE["KATTA"]:
                    key_h4 = f"{data['dir_h4']}_{round(data['price'], 0)}"
                    if SENT_SIGNALS["KATTA"] != key_h4:
                        msg = (
                            f"3-DARAJA: ENG KATTA SNAYPER SIGNAL KELDI (H4 GLOBAL)\n\n"
                            f"Yo'nalish: {data['dir_h4']} ({data['per_h4']}%)\n"
                            f"Kirish (Entry): {data['price']}$\n"
                            f"Maqsad (TP): {data['tp_h4']}$ ({data['pips_h4']} pips)\n"
                            f"Himoya (SL): {data['sl_h4']}$\n"
                            f"Vaqt (Toshkent): {data['now']}\n"
                            f"Tahlil: {data['det_h4']}"
                        )
                        bot.send_message(chat_id, msg, reply_markup=menu_builder(data))
                        SENT_SIGNALS["KATTA"] = key_h4
                        ACTIVE_TRADE = {"direction": data["direction"], "entry": data["price"]}

        except Exception:
            pass
        time.sleep(120)
