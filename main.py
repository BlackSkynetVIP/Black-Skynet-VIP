import os, json, time, threading, requests, asyncio
from datetime import datetime, timedelta
from flask import Flask
from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import Application, CommandHandler, CallbackQueryHandler, MessageHandler, filters, ContextTypes

BOT_TOKEN = os.getenv("BOT_TOKEN", "")
WALLET = "TXr38rRNzpaRUFnabeXfo1SKkJDBaXwoPD"
CHANNEL_ID = -1001234567890
GROUP_ID = -1001234567891
USDT_CONTRACT = "TR7NHqjeKQxGTCi8q8ZY4pL8otSzgjLj6t"

app = Flask(__name__)

@app.route("/")
def home():
    return "OK - BLACK SKYNET VIP BOT RUNNING"

@app.route("/health")
def health():
    return "ALIVE"

def run_flask():
    port = int(os.getenv("PORT", 10000))
    app.run(host="0.0.0.0", port=port)

def heartbeat():
    url = os.getenv("RENDER_EXTERNAL_URL", "")
    while True:
        try:
            if url:
                requests.get(url, timeout=10)
            requests.get("https://api.telegram.org", timeout=10)
        except:
            pass
        time.sleep(600)

PLANS = {
    "1m": ("1 Month", 29, 30),
    "3m": ("3 Months", 69, 90),
    "12m": ("12 Months", 249, 365),
    "life": ("Lifetime", 499, 36500),
}

def load_db():
    try:
        return json.load(open("db.json"))
    except:
        return {}

def save_db(d):
    json.dump(d, open("db.json", "w"))

def check_pay(txid, expected):
    try:
        r = requests.get(f"https://api.trongrid.io/v1/transactions/{txid}/events", timeout=15).json()
        for e in r.get("data", []):
            if e.get("contract_address") == USDT_CONTRACT:
                amt = int(e.get("result", {}).get("value", 0)) / 1000000
                if abs(amt - expected) < 0.01:
                    return True
        return False
    except:
        return False

async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    kb = [
        [InlineKeyboardButton("1 Month - $29", callback_data="plan_1m")],
        [InlineKeyboardButton("3 Months - $69", callback_data="plan_3m")],
        [InlineKeyboardButton("12 Months - $249", callback_data="plan_12m")],
        [InlineKeyboardButton("Lifetime - $499", callback_data="plan_life")],
    ]
    await update.message.reply_text("💎 BLACK SKYNET VIP\nChoose plan:", reply_markup=InlineKeyboardMarkup(kb))

async def plan_click(update: Update, context: ContextTypes.DEFAULT_TYPE):
    q = update.callback_query
    await q.answer()
    k = q.data.replace("plan_", "")
    name, price, days = PLANS[k]
    context.user_data["plan"] = k
    await q.message.reply_text(f"✅ {name} - ${price}\n\n1. Send EXACTLY ${price} USDT TRC20 to:\n`{WALLET}`\n\n2. Paste your TXID here.", parse_mode="Markdown")

async def check(update: Update, context: ContextTypes.DEFAULT_TYPE):
    txid = update.message.text.strip()
    if len(txid) < 30 or "plan" not in context.user_data:
        return
    name, price, days = PLANS[context.user_data["plan"]]
    await update.message.reply_text("⏳ Checking blockchain...")
    if not check_pay(txid, price):
        await update.message.reply_text("❌ Not found / wrong amount. Try again.")
        return
    try:
        ch = await context.bot.create_chat_invite_link(CHANNEL_ID, member_limit=1, expire_date=int(time.time()) + 3600)
        gr = await context.bot.create_chat_invite_link(GROUP_ID, member_limit=1, expire_date=int(time.time()) + 3600)
        db = load_db()
        db[str(update.effective_user.id)] = {"plan": name, "expiry": (datetime.now() + timedelta(days=days)).isoformat(), "txid": txid}
        save_db(db)
        await update.message.reply_text(f"✅ PAID\nChannel: {ch.invite_link}\nGroup: {gr.invite_link}")
    except Exception as e:
        await update.message.reply_text(f"✅ Paid, but make bot ADMIN in channel/group.\nError: {e}")

async def getid(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text(f"ID: {update.effective_chat.id}")

async def status(update: Update, context: ContextTypes.DEFAULT_TYPE):
    db = load_db()
    u = db.get(str(update.effective_user.id))
    if not u:
        await update.message.reply_text("No active plan.")
        return
    await update.message.reply_text(f"Plan: {u['plan']}\nExpiry: {u['expiry']}")

async def main_async():
    bot = Application.builder().token(BOT_TOKEN).build()
    bot.add_handler(CommandHandler("start", start))
    bot.add_handler(CommandHandler("getid", getid))
    bot.add_handler(CommandHandler("status", status))
    bot.add_handler(CallbackQueryHandler(plan_click, pattern="^plan_"))
    bot.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, check))
    await bot.initialize()
    await bot.start()
    await bot.updater.start_polling()
    while True:
        await asyncio.sleep(3600)

if __name__ == "__main__":
    threading.Thread(target=heartbeat, daemon=True).start()
    threading.Thread(target=run_flask, daemon=True).start()
    asyncio.run(main_async())
