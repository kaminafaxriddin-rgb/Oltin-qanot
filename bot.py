import telebot
from telebot.types import InlineKeyboardMarkup, InlineKeyboardButton, ReplyKeyboardMarkup, KeyboardButton
from flask import Flask
import threading
import os
import config
from analyzer import clear_fast_cache
from tracker import get_all_xm_full_scanner, start_auto_watcher

bot = telebot.TeleBot(config.TOKEN)

# 2 QATORLI ZAMONAVIY RASMLI JONLI MENYU
def get_xm_live_menu(data):
    if "BUY" in data["direction"]:
        dot = "🟢"
    elif "SELL" in data["direction"]:
        dot = "🔴"
    else:
        dot = "🟡"

    markup = InlineKeyboardMarkup()
    
    row1 = InlineKeyboardButton(
        text=f"{dot} XM GOLD: {data['price']}$ • {data['direction']} {data['per_h1']}% 🔄", 
        callback_data="refresh_xm"
    )
    row2 = InlineKeyboardButton(
        text=(
            f"📊 TAHLIL {data['per_tahlil']}% • ⏳ VAQT {data['per_vaqt']}% • "
            f"🔹 MAYDA {data['per_m15']}% • 🔷 KATTA {data['per_h4']}% • "
            f"🔥 KUCHLI {data['per_h1']}% • ⚡ FAOL {data['per_m5']}%"
        ), 
        callback_data="refresh_xm"
    )
    
    markup.add(row1)
    markup.add(row2)
    return markup

# Oddiy yozma matn ko'rinishidagi to'liq tahlil hisoboti
def format_xm_full_report(data):
    if "BUY" in data["direction"]:
        move_word = "ko'tarilishi"
    elif "SELL" in data["direction"]:
        move_word = "tushishi"
    else:
        move_word = "tebranishi"
        
    diff_usd = round(data["pips_h1"] / 10.0, 2)
    
    return (
        f"XM GOLD TO'LIQ TERMINAL (MAYDADAN KATTAGACHA)\n\n"
        f"Joriy XM narxi: {data['price']}$\n"
        f"Asosiy yo'nalish: {data['direction']} ({data['per_h1']}%)\n"
        f"Holat: {data['grade_text']}\n"
        f"Kutilayotgan harakat: Narx {data['price']}$ dan {data['pips_h1']} pips ({diff_usd}$) {move_word} kutilmoqda.\n\n"
        f"1. MAYDA SIGNAL (M15 — TEZKOR):\n"
        f"Yo'nalish: {data['dir_m15']} ({data['per_m15']}%) | Maqsad: {data['pips_m15']} pips\n"
        f"Entry: {data['price']}$ | TP: {data['tp_m15']}$ | SL: {data['sl_m15']}$\n\n"
        f"2. KUCHLI SIGNAL (H1 — ASOSIY):\n"
        f"Yo'nalish: {data['direction']} ({data['per_h1']}%) | Maqsad: {data['pips_h1']} pips\n"
        f"Entry: {data['price']}$ | TP: {data['tp_h1']}$ | SL: {data['sl_h1']}$\n\n"
        f"3. KATTA SIGNAL (H4 — GLOBAL):\n"
        f"Yo'nalish: {data['dir_h4']} ({data['per_h4']}%) | Maqsad: {data['pips_h4']} pips\n"
        f"Entry: {data['price']}$ | TP: {data['tp_h4']}$ | SL: {data['sl_h4']}$\n\n"
        f"Indikatorlar: {data['det_h1']}\n"
        f"----------------------------------------\n"
        f"{data['time_text']}\n\n"
        f"24/7 Avtomatik ovchi faol: maydadan kattagacha birorta signalni o'tkazib yubormaydi."
    )

def get_bottom_keyboard():
    markup = ReplyKeyboardMarkup(resize_keyboard=True)
    markup.add(KeyboardButton("💎 XM GOLD TERMINAL"))
    return markup

@bot.message_handler(commands=['start'])
def send_welcome(message):
    config.ADMIN_CHAT_ID = message.chat.id
    data = get_all_xm_full_scanner()
    bot.send_message(
        message.chat.id,
        f"OLTIN QANOT XM GOLD TERMINAL ISHGA TUSHDI.\nSizning ID raqamingiz: {message.chat.id}",
        reply_markup=get_bottom_keyboard()
    )
    bot.send_message(
        message.chat.id,
        format_xm_full_report(data),
        reply_markup=get_xm_live_menu(data)
    )

@bot.message_handler(func=lambda message: message.text == "💎 XM GOLD TERMINAL")
def open_terminal(message):
    config.ADMIN_CHAT_ID = message.chat.id
    data = get_all_xm_full_scanner()
    bot.send_message(
        message.chat.id,
        format_xm_full_report(data),
        reply_markup=get_xm_live_menu(data)
    )

@bot.callback_query_handler(func=lambda call: call.data == "refresh_xm")
def refresh_xm_terminal(call):
    config.ADMIN_CHAT_ID = call.message.chat.id
    clear_fast_cache()
    data = get_all_xm_full_scanner()
    try:
        bot.edit_message_text(
            chat_id=call.message.chat.id,
            message_id=call.message.message_id,
            text=format_xm_full_report(data),
            reply_markup=get_xm_live_menu(data)
        )
        bot.answer_callback_query(call.id, f"XM GOLD YANGILANDI: {data['price']}$ ({data['now']})")
    except Exception:
        bot.answer_callback_query(call.id, "MA'LUMOT ALLAQACHON ENG SO'NGGI HOLATDA!")

# Render 24/7 ishlashi uchun Flask server
app = Flask(__name__)

@app.route('/')
def home():
    return "OLTIN QANOT XM GOLD PRO BOT 24/7 ISHLAYAPTI!"

def run_web():
    port = int(os.environ.get("PORT", 8080))
    app.run(host="0.0.0.0", port=port)

if __name__ == "__main__":
    threading.Thread(target=run_web, daemon=True).start()
    threading.Thread(target=start_auto_watcher, args=(bot, get_xm_live_menu), daemon=True).start()
    print("Oltin Qanot XM Gold Bot 24/7 ishga tushdi...")
    bot.infinity_polling(timeout=10, long_polling_timeout=5)
