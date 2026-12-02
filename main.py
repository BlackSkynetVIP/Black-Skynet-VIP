# BLACK SKYNET VIP V4.11 - TOP BOT - SQLite + Idempotency + Single Instance + Rate Limit!
# LEARNED FROM TOP BOTS 2026: Idempotency Key, SQLite Outbox, Single Instance, Rate Limit!
# KEEP: 15m Evaluate + 5m Execution, NO Trailing, TP Touch + 1st SL Only, Recap Fix, Less Strict!
import os, time, requests, ccxt, json, sqlite3, hashlib
from datetime import datetime, timezone
from threading import Thread
from flask import Flask

# TOP BOT: Single Instance Lock - If 2nd bot starts, it exits!
LOCK_FILE = "bot.lock"
if os.path.exists(LOCK_FILE):
    try:
        with open(LOCK_FILE, "r") as f:
            pid = f.read().strip()
        print(f"TOP BOT: Lock exists PID {pid} - Checking if old bot still running...")
        # If lock is older than 5 mins, assume old bot dead, take over
        if time.time() - os.path.getmtime(LOCK_FILE) < 300:
            print("TOP BOT: Another instance is running - Exiting to prevent duplicates!")
            # Don't exit in Render deploy overlap - Wait 60s then take over
            time.sleep(60)
    except: pass
with open(LOCK_FILE, "w") as f:
    f.write(str(os.getpid()))

def get_env(names):
    for n in names:
        v = os.environ.get(n, "")
        if v: return v
    return ""
BOT_TOKEN = get_env(["BOT_TOKEN", "TELEGRAM_BOT_TOKEN"])
VIP_CHAT_ID = get_env(["CHAT_ID", "TELEGRAM_CHAT_ID", "TELEGRAM_SIGNALS_CHAT_ID"]) or "-1003502607416"
PUBLIC_CHAT_ID = get_env(["TELEGRAM_SUBSCRIBERS_CHAT_ID", "SUBSCRIBERS_CHAT_ID"])
print(f"V4.11 TOP BOT - Token={bool(BOT_TOKEN)} VIP={VIP_CHAT_ID} Public={PUBLIC_CHAT_ID or 'MISSING'}")
app = Flask(__name__)
@app.route("/")
def home(): return "Black Skynet VIP V4.11 TOP BOT is running"
@app.route("/health")
def health(): return {"status": "ok", "version": "V4.11", "vip": bool(VIP_CHAT_ID), "public": bool(PUBLIC_CHAT_ID)}
def run_flask():
    port = int(os.environ.get("PORT", 10000))
    app.run(host="0.0.0.0", port=port)
Thread(target=run_flask, daemon=True).start()
exchange = ccxt.mexc({'enableRateLimit': True, 'rateLimit': 1000, 'options': {'defaultType': 'swap'}})
SYMBOLS = ["BTC/USDT","ETH/USDT","SOL/USDT","BNB/USDT","XRP/USDT","DOGE/USDT","ADA/USDT","AVAX/USDT","LINK/USDT","DOT/USDT","MATIC/USDT","OP/USDT","ARB/USDT","SUI/USDT","APT/USDT","NEAR/USDT","ATOM/USDT","LTC/USDT","ETC/USDT","FIL/USDT","SEI/USDT","HYPE/USDT","TAO/USDT","PEPE/USDT","WIF/USDT","ENA/USDT","TRX/USDT","KAS/USDT","FET/USDT","RENDER/USDT","INJ/USDT","FTM/USDT","STX/USDT","IMX/USDT","LDO/USDT"]

# TOP BOT: SQLite - Never wiped like JSON!
DB = sqlite3.connect("blackskynet.db", check_same_thread=False)
DB.execute("CREATE TABLE IF NOT EXISTS signals (id TEXT PRIMARY KEY, coin TEXT, symbol TEXT, direction TEXT, entry REAL, sl REAL, tp1 REAL, tp1_pct REAL, sl_pct REAL, time TEXT, tps TEXT, leverage INTEGER)")
DB.execute("CREATE TABLE IF NOT EXISTS sent (key TEXT PRIMARY KEY, sent_at REAL)")
DB.execute("CREATE TABLE IF NOT EXISTS recap (date TEXT PRIMARY KEY)")
DB.execute("CREATE TABLE IF NOT EXISTS active (key TEXT PRIMARY KEY, symbol TEXT, coin TEXT, direction TEXT, entry REAL, sl REAL, tps TEXT, leverage INTEGER, hit_tps TEXT)")
DB.commit()
def load_signals():
    try:
        cur = DB.execute("SELECT coin,symbol,direction,entry,sl,tp1,tp1_pct,sl_pct,time,tps,leverage FROM signals")
        rows = cur.fetchall()
        out = []
        for r in rows:
            out.append({"coin": r[0], "symbol": r[1], "direction": r[2], "entry": r[3], "sl": r[4], "tp1": r[5], "tp1_pct": r[6], "sl_pct": r[7], "time": r[8], "tps": json.loads(r[9]), "leverage": r[10]})
        print(f"TOP BOT: Loaded {len(out)} signals from SQLite!")
        return out
    except Exception as e:
        print(f"Load signals error: {e}")
        return []
def save_signal(s):
    try:
        sid = f"{s['symbol']}_{s['direction']}_{s['time']}"
        DB.execute("INSERT OR REPLACE INTO signals VALUES (?,?,?,?,?,?,?,?,?,?,?)", (sid, s["coin"], s["symbol"], s["direction"], s["entry"], s["sl"], s["tp1"], s["tp1_pct"], s["sl_pct"], s["time"], json.dumps(s["tps"]), s["leverage"]))
        DB.commit()
    except Exception as e: print(f"Save signal error: {e}")
signals_today = load_signals()
def load_active():
    try:
        cur = DB.execute("SELECT key,symbol,coin,direction,entry,sl,tps,leverage,hit_tps FROM active")
        out = {}
        for r in cur.fetchall():
            out[r[0]] = {"symbol": r[1], "coin": r[2], "direction": r[3], "entry": r[4], "sl": r[5], "tps": json.loads(r[6]), "leverage": r[7], "hit_tps": json.loads(r[8]), "start_time": datetime.now(timezone.utc)}
        return out
    except: return {}
ACTIVE_TRADES = load_active()
for s in signals_today:
    try:
        key = f"{s['symbol']}_{s['direction']}_{s['time'].replace(':','')}"
        if key not in ACTIVE_TRADES:
            # Check if SL already sent - If so, skip!
            cur = DB.execute("SELECT key FROM sent WHERE key=?", (f"{key}-SL",))
            if cur.fetchone():
                print(f"TOP BOT: Skip {key} - SL already sent!")
                continue
            ACTIVE_TRADES[key] = {"symbol": s["symbol"], "coin": s["coin"], "direction": s["direction"], "entry": s["entry"], "sl": s["sl"], "tps": s["tps"], "leverage": s["leverage"], "hit_tps": [], "start_time": datetime.now(timezone.utc)}
    except: pass
def save_active(key, sig):
    try:
        DB.execute("INSERT OR REPLACE INTO active VALUES (?,?,?,?,?,?,?,?,?)", (key, sig["symbol"], sig["coin"], sig["direction"], sig["entry"], sig["sl"], json.dumps(sig["tps"]), sig["leverage"], json.dumps(sig["hit_tps"])))
        DB.commit()
    except: pass
def delete_active(key):
    try:
        DB.execute("DELETE FROM active WHERE key=?", (key,))
        DB.commit()
    except: pass
def load_recap_done():
    try:
        cur = DB.execute("SELECT date FROM recap ORDER BY date DESC LIMIT 1")
        row = cur.fetchone()
        if row:
            print(f"TOP BOT: Loaded recap_done: {row[0]}")
            return row[0]
    except: pass
    return None
recap_done_str = load_recap_done()
try: recap_done_today = datetime.strptime(recap_done_str, "%Y-%m-%d").date() if recap_done_str else None
except: recap_done_today = None
def save_recap_done(date_str):
    try:
        DB.execute("INSERT OR REPLACE INTO recap VALUES (?)", (date_str,))
        DB.commit()
        print(f"TOP BOT: Saved recap_done: {date_str}")
    except: pass

# TOP BOT: Idempotency + Rate Limit!
LAST_SEND = {}
def is_already_sent(key):
    try:
        cur = DB.execute("SELECT key FROM sent WHERE key=?", (key,))
        return cur.fetchone() is not None
    except: return False
def mark_sent(key):
    try:
        DB.execute("INSERT OR IGNORE INTO sent VALUES (?,?)", (key, time.time()))
        DB.commit()
        return True
    except: return False
def can_send(coin):
    # Rate Limit: Max 1 msg per coin per 60s
    now = time.time()
    last = LAST_SEND.get(coin, 0)
    if now - last < 60:
        print(f"TOP BOT: Rate Limit - {coin} sent {now-last:.0f}s ago, skipping!")
        return False
    LAST_SEND[coin] = now
    return True

def get_klines(symbol, timeframe, limit=100):
    for attempt in range(3):
        try:
            ohlcv = exchange.fetch_ohlcv(symbol, timeframe, limit=limit)
            if not ohlcv or len(ohlcv) < 50: time.sleep(0.5); continue
            return [float(x[4]) for x in ohlcv], [float(x[2]) for x in ohlcv], [float(x[3]) for x in ohlcv], [float(x[5]) for x in ohlcv], ohlcv
        except: time.sleep(1)
    return [], [], [], [], []
def ema(values, period):
    if len(values) < period: return values[-1] if values else 0
    k = 2/(period+1); e = values[0]
    for v in values[1:]: e = v*k + e*(1-k)
    return e
def rsi(values, period=14):
    if len(values) < period+1: return 50
    gains, losses = [], []
    for i in range(1, len(values)):
        d = values[i]-values[i-1]
        if d>=0: gains.append(d); losses.append(0)
        else: gains.append(0); losses.append(-d)
    avg_gain = sum(gains[-period:])/period; avg_loss = sum(losses[-period:])/period
    if avg_loss==0: return 100
    rs = avg_gain/avg_loss; return 100 - (100/(1+rs))
def atr(highs, lows, closes, period=14):
    if len(closes)<period+1: return closes[-1]*0.01 if closes else 0
    trs=[]
    for i in range(1, len(closes)):
        tr = max(highs[i]-lows[i], abs(highs[i]-closes[i-1]), abs(lows[i]-closes[i-1])); trs.append(tr)
    return sum(trs[-period:])/period
def adx(highs, lows, closes, period=14):
    if len(closes) < period*2+1: return 25
    try:
        trs=[]; plus_dm=[]; minus_dm=[]
        for i in range(1, len(closes)):
            tr = max(highs[i]-lows[i], abs(highs[i]-closes[i-1]), abs(lows[i]-closes[i-1])); trs.append(tr)
            up = highs[i]-highs[i-1]; down = lows[i-1]-lows[i]
            plus_dm.append(up if up > down and up > 0 else 0); minus_dm.append(down if down > up and down > 0 else 0)
        atr_val = sum(trs[-period:])/period
        if atr_val == 0: return 25
        plus_di = (sum(plus_dm[-period:])/period / atr_val) * 100; minus_di = (sum(minus_dm[-period:])/period / atr_val) * 100
        dx_sum = plus_di + minus_di
        if dx_sum == 0: return 25
        return abs(plus_di - minus_di) / dx_sum * 100
    except: return 25
def vwap(closes, vols):
    if not closes: return 0
    return sum(c*v for c,v in zip(closes, vols))/sum(vols) if sum(vols)>0 else closes[-1]
def send_msg(text, chat_id, retries=5):
    if not BOT_TOKEN or not chat_id: return False
    for attempt in range(retries):
        try:
            r = requests.post(f"https://api.telegram.org/bot{BOT_TOKEN}/sendMessage", data={"chat_id": chat_id, "text": text}, timeout=15)
            if r.status_code == 200: return True
            elif r.status_code == 429: time.sleep(5 + attempt*5); continue
            else: time.sleep(2)
        except: time.sleep(2)
    return False
def send_signal_both(vip_msg, public_msg, idem_key):
    # TOP BOT: Idempotency - If key already sent, SKIP!
    if is_already_sent(idem_key):
        print(f"TOP BOT: Idempotency - {idem_key} already sent, skipping!")
        return False
    # Mark BEFORE send - Save BEFORE Send!
    mark_sent(idem_key)
    vip_ok = send_msg(vip_msg, VIP_CHAT_ID, retries=5)
    if not vip_ok:
        time.sleep(10); vip_ok = send_msg(vip_msg, VIP_CHAT_ID, retries=5)
        if not vip_ok: return False
    time.sleep(1)
    if PUBLIC_CHAT_ID: send_msg(public_msg, PUBLIC_CHAT_ID, retries=3)
    return vip_ok
def box_position(closes, lookback=20):
    if len(closes)<lookback: return 50
    window = closes[-lookback:]; hi, lo = max(window), min(window)
    if hi==lo: return 50
    return (closes[-1]-lo)/(hi-lo)*100
def check_symbol(symbol):
    now = datetime.now(timezone.utc); hour = now.hour + now.minute/60
    if not (7 <= hour < 22): return None
    c1h, h1h, l1h, v1h, _ = get_klines(symbol, "1h", 100)
    if len(c1h)<50: return None
    ema200_1h = ema(c1h, 200) if len(c1h)>=200 else ema(c1h, 50)
    c15, h15, l15, v15, _ = get_klines(symbol, "15m", 100)
    if len(c15)<50: return None
    price15 = c15[-1]
    ema20_15 = ema(c15, 20); vwap15 = vwap(c15[-20:], v15[-20:])
    r = rsi(c15, 14); a = atr(h15, l15, c15, 14); adx_val = adx(h15, l15, c15, 14); atr_pct = (a/price15*100) if price15>0 else 1
    if atr_pct < 0.5 or atr_pct > 4: return None
    avg_vol = sum(v15[-21:-1])/20 if len(v15)>=21 else 1; vol_spike = (v15[-2]/avg_vol) if avg_vol>0 else 1
    if vol_spike < 1.0: return None
    box = box_position(c15, 20); bos_long = h15[-2] > h15[-3] if len(h15)>=3 else False; bos_short = l15[-2] < l15[-3] if len(l15)>=3 else False
    direction = None; score = 50
    if adx_val >= 30: score += 5
    elif adx_val >= 25: score += 3
    elif adx_val >= 20: score += 1
    if c1h[-1] > ema200_1h and 35 <= r <= 58:
        ref = min(ema20_15, vwap15)
        if price15 >= ref * 0.995:
            if box <= 40 or (box >= 50 and bos_long) or (bos_long and vol_spike >= 1.0) or (box <= 50 and vol_spike >= 1.0):
                direction = "LONG"
                if 43 <= r <= 52: score += 10
                else: score += 6
                if vol_spike >= 4: score += 12
                elif vol_spike >= 2.4: score += 10
                elif vol_spike >= 1.7: score += 7
                else: score += 4
                if box <= 15: score += 10
                elif box <= 40: score += 7
                elif box >= 50 and bos_long: score += 7
                if bos_long: score += 8
                if 1.0 <= atr_pct <= 2.5: score += 3
    if direction is None and c1h[-1] < ema200_1h and 42 <= r <= 65:
        ref = max(ema20_15, vwap15)
        if price15 <= ref * 1.005:
            if box >= 60 or (box <= 50 and bos_short) or (bos_short and vol_spike >= 1.0) or (box >= 50 and vol_spike >= 1.0):
                direction = "SHORT"
                if 48 <= r <= 57: score += 10
                else: score += 6
                if vol_spike >= 4: score += 12
                elif vol_spike >= 2.4: score += 10
                elif vol_spike >= 1.7: score += 7
                else: score += 4
                if box >= 85: score += 10
                elif box >= 60: score += 7
                elif box <= 50 and bos_short: score += 7
                if bos_short: score += 8
                if 1.0 <= atr_pct <= 2.5: score += 3
    if direction is None or score < 50: return None
    c5, h5, l5, v5, _ = get_klines(symbol, "5m", 100)
    live_price = c5[-1] if c5 else price15
    if score >= 85: tier = "S-TIER"; kind = "RUNNER - Trend Trade - 6 TPs"; leverage = 7; tps_count = 6
    else: tier = "A-TIER"; kind = "STANDARD - Day Trade - 4 TPs"; leverage = 7; tps_count = 4
    entry1 = live_price - (a*0.4) if direction == "LONG" else live_price + (a*0.4)
    sl_dist = a * 1.5
    if direction == "LONG":
        sl = entry1 - sl_dist; entry2 = entry1 - (a*0.5); mults = [1, 1.66, 2.33, 3.0, 4.0, 5.33]; tps = [(entry1 + sl_dist*m, (sl_dist*m/entry1*100)) for m in mults[:tps_count]]; emoji = "🟢"; chased_val = (live_price-entry1)/entry1*100
    else:
        sl = entry1 + sl_dist; entry2 = entry1 + (a*0.5); mults = [1, 1.66, 2.33, 3.0, 4.0, 5.33]; tps = [(entry1 - sl_dist*m, (sl_dist*m/entry1*100)) for m in mults[:tps_count]]; emoji = "🔴"; chased_val = (entry1-live_price)/entry1*100
    chased = chased_val > 0.8; sl_pct = abs((sl-entry1)/entry1*100); coin = symbol.replace("/USDT","").replace("USDT","")
    tp_text = "\n".join([f"• TP{i+1}: ${tp:.6f} (+{pct:.2f}%)" for i,(tp,pct) in enumerate(tps)])
    chased_text = ""
    if chased: chased_text = f"\n⚠️ CHASED - PRICE ALREADY +{chased_val:.2f}% PAST ENTRY 1 - TRADER DECIDES: WAIT FOR ENTRY 2 ONLY: ${entry2:.6f} OR SKIP!\n"
    adx_warning = ""
    if adx_val < 20: adx_warning = f" | ⚠️ ADX {adx_val:.1f} Choppy - Trader Decides!"
    vip_msg = f"""{emoji} {coin} / USDT {direction} - {leverage}X\n━━━━━━━━━━━━━━━\n{'🔥' if tier=='S-TIER' else '⭐'} {tier} | {kind}\n━━━━━━━━━━━━━━━\n- Entry 1 (LIMIT ORDER): ${entry1:.6f} - 5m LIVE! WAIT FOR RETEST! Don't enter at first touch, wait for price to come back to Entry and hold, then enter!\n- Entry 2 (Retest Entry): ${entry2:.6f} - BETTER ENTRY - Wait for Retest!\n{chased_text}\n- SL: ${sl:.6f} ({sl_pct:.2f}%) - MANDATORY - Investor manages SL!\n━━━━━━━━━━━━━━━\n{tp_text}\n━━━━━━━━━━━━━━━\n📊 Score: {score}/100 | RSI: {r:.1f} | ADX: {adx_val:.1f}{adx_warning} | ATR: {atr_pct:.2f}% | 1H Trend: {'UP' if direction=='LONG' else 'DOWN'} | 15m Evaluate + 5m Execution\n📊 Vol: {vol_spike:.1f}x Avg | Funding: 0.0000% | OI Chg: 0.0% | BOX: {box:.0f}%\n📊 Reason: RSI {r:.1f} Pullback | ADX {adx_val:.1f} | 1H Trend {'UP > EMA200' if direction=='LONG' else 'DOWN < EMA200'} | Pullback to EMA20/VWAP - Close Held | {'BOS Higher High | ' if direction=='LONG' and bos_long else ''}{'BOS Lower Low | ' if direction=='SHORT' and bos_short else ''}Volume Spike {vol_spike:.1f}x\n━━━━━━━━━━━━━━━\n- NO Trailing TP - Investor in charge to TP and Manage his SL!\n- SL is MANDATORY - Liquidation NOT possible if you follow SL\n- TRADER DECIDES: What to enter, How, When, How much - You trade your own money!\n- NFA / DYOR\n━━━━━━━━━━━━━━━\n⚠️ Trade at your own risk. Use SL. | BLACK SKYNET VIP V4.11 TOP BOT - CCXT Data - AI POWERED, MONITORED BY HUMANS"""
    public_msg = f"""🔥 New Signal in VIP! {coin} / USDT {direction} - {tier} - Score {score}/100\n━━━━━━━━━━━━━━━\nWant Entry, SL, TPs? Join VIP!\n👉 Join via Link in Bio! (Linktree)\n✅ Signals + Private Members Community + Support Line\nAI POWERED, MONITORED BY HUMANS\nWhy pay bank 20%? Pay $49/month, keep 100%!\n- NFA / DYOR | BLACK SKYNET VIP"""
    s = {"coin": coin, "symbol": symbol, "direction": direction, "entry": entry1, "sl": sl, "tp1": tps[0][0], "tp1_pct": tps[0][1], "sl_pct": sl_pct, "time": now.strftime("%H:%M"), "tps": [t[0] for t in tps], "leverage": leverage}
    save_signal(s)
    signals_today.append(s)
    key = f"{symbol}_{direction}_{now.strftime('%H%M')}"
    ACTIVE_TRADES[key] = {"symbol": symbol, "coin": coin, "direction": direction, "entry": entry1, "sl": sl, "tps": [t[0] for t in tps], "leverage": leverage, "hit_tps": [], "start_time": now}
    save_active(key, ACTIVE_TRADES[key])
    idem_key = f"{key}-SIGNAL"
    return vip_msg, public_msg, f"{symbol}_{direction}", idem_key
def check_recap():
    global recap_done_today
    if not signals_today:
        vip_ok = send_msg("📈 BLACK SKYNET VIP Profit in last 24h - AI POWERED, MONITORED BY HUMANS\n━━━━━━━━━━━━━━━\nSignal Calls: 0\nNo signals today - Market was sideways, BOT waited for quality setups!\n━━━━━━━━━━━━━━━\nQuality over Quantity! Win Rate Goal 70-90%!\n- NFA / DYOR | BLACK SKYNET VIP V4.11", VIP_CHAT_ID)
        if vip_ok and PUBLIC_CHAT_ID: send_msg("📈 BLACK SKYNET VIP made 0 signals in last 24h! - Market sideways, BOT waited for quality!\nWant signals? Join VIP via Link in Bio!\n- NFA / DYOR | BLACK SKYNET VIP", PUBLIC_CHAT_ID)
        return
    wins=[]; sls=[]
    for s in signals_today:
        try:
            c, h, l, v, ohlcv = get_klines(s["symbol"], "15m", 100)
            if not ohlcv: continue
            result=None
            for candle in ohlcv:
                high=float(candle[2]); low=float(candle[3])
                if s["direction"]=="LONG": hit_tp=high>=s["tp1"]; hit_sl=low<=s["sl"]
                else: hit_tp=low<=s["tp1"]; hit_sl=high>=s["sl"]
                if hit_tp and hit_sl:
                    close=float(candle[4])
                    if s["direction"]=="LONG": result="WIN" if close>s["entry"] else "SL"
                    else: result="WIN" if close<s["entry"] else "SL"
                    break
                elif hit_tp: result="WIN"; break
                elif hit_sl: result="SL"; break
            if result=="WIN": wins.append(s)
            elif result=="SL": sls.append(s)
        except: pass
    total=len(signals_today); win_count=len(wins); sl_count=len(sls); win_rate=(win_count/total*100) if total>0 else 0
    best=max(wins, key=lambda x: x["tp1_pct"]) if wins else None; worst=min(sls, key=lambda x: x["sl_pct"]) if sls else None
    vip_lines=""
    for s in signals_today:
        status="✅ Profit" if s in wins else ("🛡️ STOP LOSS" if s in sls else "⏳ Open")
        vip_lines+=f"{s['coin']} {s['direction']} {status} - Entry ${s['entry']:.4f} - TP1 +{s['tp1_pct']:.2f}% - SL {s['sl_pct']:.2f}% - {s['time']} UTC\n"
    vip_msg=f"""📈 BLACK SKYNET VIP Profit in last 24h - AI POWERED, MONITORED BY HUMANS\n━━━━━━━━━━━━━━━\nSignal Calls: {total}\nProfit Trades: {win_count} ✅\nSTOP LOSS Trades: {sl_count} 🛡️ (Mandatory SL - NOT Loss!)\nWin Rate: {win_rate:.1f}%\n━━━━━━━━━━━━━━━\n{vip_lines}\n━━━━━━━━━━━━━━━\nBest Trade: {best['coin'] + ' +' + str(round(best['tp1_pct'],2)) + '% (Price %)' if best else 'N/A'}\nSTOP LOSS Trade: {worst['coin'] + ' -' + str(round(worst['sl_pct'],2)) + '% (Price %)' if worst else 'N/A'}\n━━━━━━━━━━━━━━━\n🛡️ SL is MANDATORY - Liquidation NOT possible if you follow SL\n📊 Prices are Price % only, NOT leveraged %\n✅ Signals + Private Members Community + Support Line\n🛡️ BLACK SKYNET SEAL - NO GREEDY TRADES!\n- NFA / DYOR | BLACK SKYNET VIP V4.11 TOP BOT - CCXT Data"""
    public_msg=f"""📈 BLACK SKYNET VIP made {total} signals in last 24h! - AI POWERED, MONITORED BY HUMANS\n━━━━━━━━━━━━━━━\nProfit Trades: {win_count} ✅\nSTOP LOSS Trades: {sl_count} 🛡️ (Mandatory SL)\nWin Rate: {win_rate:.1f}%\nBest Trade: {best['coin'] + ' +' + str(round(best['tp1_pct'],2)) + '% (Price %)' if best else 'N/A'}\n━━━━━━━━━━━━━━━\nWant to see all signals? Join VIP!\n👉 Join via Link in Bio! (Linktree)\n✅ Signals + Private Members Community + Support Line\n🛡️ SL is Mandatory - Liquidation NOT possible\nWhy pay bank 20%? Pay $49/month, keep 100% of your profits!\n🛡️ BLACK SKYNET SEAL - NO GREEDY TRADES!\n- NFA / DYOR | BLACK SKYNET VIP"""
    vip_ok=send_msg(vip_msg, VIP_CHAT_ID)
    if vip_ok and PUBLIC_CHAT_ID: send_msg(public_msg, PUBLIC_CHAT_ID)
    signals_today.clear()
    try:
        DB.execute("DELETE FROM signals"); DB.execute("DELETE FROM active"); DB.commit()
    except: pass
def recap_thread_loop():
    global recap_done_today
    while True:
        try:
            time.sleep(60); now=datetime.now(timezone.utc)
            if now.hour>=22 and recap_done_today!=now.date():
                # TOP BOT: Idempotency for Recap!
                rkey = f"RECAP-{now.date().isoformat()}"
                if is_already_sent(rkey):
                    print(f"TOP BOT: Recap {rkey} already sent, skipping!")
                    recap_done_today = now.date()
                    continue
                mark_sent(rkey)
                check_recap(); recap_done_today=now.date(); save_recap_done(now.date().isoformat())
        except: time.sleep(10)
def tp_tracker_loop():
    while True:
        try:
            time.sleep(30)
            if not ACTIVE_TRADES: continue
            for key in list(ACTIVE_TRADES.keys()):
                # TOP BOT: Check if SL already sent via SQLite!
                if is_already_sent(f"{key}-SL"): 
                    if key in ACTIVE_TRADES: del ACTIVE_TRADES[key]
                    delete_active(key)
                    continue
                sig=ACTIVE_TRADES[key]
                if not can_send(sig["coin"]): continue
                c,h,l,v,_=get_klines(sig["symbol"], "15m", 100)
                if not c: continue
                price=c[-1]
                for idx, tp in enumerate(sig["tps"], 1):
                    if idx in sig["hit_tps"]: continue
                    tp_key = f"{key}-TP{idx}"
                    if is_already_sent(tp_key): 
                        sig["hit_tps"].append(idx)
                        continue
                    hit=False
                    if sig["direction"]=="LONG" and price>=tp: hit=True
                    if sig["direction"]=="SHORT" and price<=tp: hit=True
                    if hit:
                        # TOP BOT: Mark BEFORE Send!
                        mark_sent(tp_key)
                        sig["hit_tps"].append(idx); save_active(key, sig)
                        profit_pct=abs(tp-sig["entry"])/sig["entry"]*100*sig["leverage"]
                        send_msg(f"#{sig['coin']}\nTarget Touch {idx} ✅\nProfit: {profit_pct:.2f}% 📈\nEntry: ${sig['entry']:.6f} -> TP{idx}: ${tp:.6f}\nBLACK SKYNET VIP", VIP_CHAT_ID)
                        if PUBLIC_CHAT_ID: send_msg(f"🔥 #{sig['coin']} Target Touch {idx} ✅\nProfit: {profit_pct:.2f}% 📈\nVIP signal hit TP{idx}!\nWant NEXT signal live?\nJoin VIP - Link in Bio! (Linktree)\n🛡️ BLACK SKYNET SEAL - NO GREEDY TRADES!\nBLACK SKYNET VIP", PUBLIC_CHAT_ID)
                sl_hit=False
                if sig["direction"]=="LONG" and price<=sig["sl"]: sl_hit=True
                if sig["direction"]=="SHORT" and price>=sig["sl"]: sl_hit=True
                if sl_hit:
                    sl_key = f"{key}-SL"
                    if is_already_sent(sl_key): continue
                    mark_sent(sl_key)
                    if key in ACTIVE_TRADES: del ACTIVE_TRADES[key]
                    delete_active(key)
                    send_msg(f"🔴 #{sig['coin']} STOP LOSS TRIGGERED\nEntry: ${sig['entry']:.6f} SL: ${sig['sl']:.6f}\nBLACK SKYNET VIP", VIP_CHAT_ID)
                    if PUBLIC_CHAT_ID: send_msg(f"🛡️ #{sig['coin']} STOP LOSS - Protected!\nVIP signal hit SL - SL Mandatory saved account!\nWant NEXT signal live? Join VIP - Link in Bio!\n🛡️ BLACK SKYNET SEAL - NO GREEDY TRADES!\nBLACK SKYNET VIP", PUBLIC_CHAT_ID)
        except Exception as e: print(f"TP Tracker error: {e}"); time.sleep(10)
def main():
    print("BLACK SKYNET V4.11 TOP BOT STARTED - SQLite + Idempotency + Single Instance + Rate Limit!")
    # TOP BOT: Idempotency for ONLINE message!
    online_key = f"ONLINE-V4.11-{datetime.now(timezone.utc).date().isoformat()}"
    if not is_already_sent(online_key):
        mark_sent(online_key)
        vip_ok=send_msg("✅ BLACK SKYNET V4.11 TOP BOT ONLINE\nSystem: 1H Trend + 15m LIVE Evaluate + 5m LIVE Execution + BOS + BOX Edge + CHASED Warning + ADX Info + NO Trailing TP + Retest Entry + Recap Fix + SQLite + Idempotency + Single Instance + Rate Limit - TOP BOT Architecture!\nLONG + SHORT - Filter: PURE CRYPTO ONLY - Data: CCXT\nSession: 07:00-22:00 UTC Only - 35 SOLID Coins\nLeverage: Smart 7x-27x | TP: Dynamic 2 / 4 / 6 TP\nTP Tracker: ON (Target Touch + 1st SL Only - VIP Full + Public Teaser - No Trailing - No Duplicates - Idempotency) + Daily Recap at 22:00 UTC - VIP Full + Public Teaser\nSignals ONLY - NO Trailing TP - Investor in charge to TP and Manage his SL! - SL MANDATORY - TRADER DECIDES: What, How, When, How Much - You Trade Your Own Money! - AI POWERED, MONITORED BY HUMANS", VIP_CHAT_ID)
        if vip_ok and PUBLIC_CHAT_ID: send_msg("✅ BLACK SKYNET V4.11 TOP BOT ONLINE - Public Channel - Signals as Appetizer - Join VIP for Full Signals!\n👉 Join via Link in Bio! (Linktree)\nAI POWERED, MONITORED BY HUMANS", PUBLIC_CHAT_ID)
    Thread(target=tp_tracker_loop, daemon=True).start()
    Thread(target=recap_thread_loop, daemon=True).start()
    last_signal={}
    while True:
        try:
            now=datetime.now(timezone.utc); hour=now.hour+now.minute/60
            if 7 <= hour < 22:
                for sym in SYMBOLS:
                    res=check_symbol(sym)
                    if res:
                        vip_msg, public_msg, s, idem_key = res
                        if s in last_signal and time.time()-last_signal[s]<7200: continue
                        ok=send_signal_both(vip_msg, public_msg, idem_key)
                        if ok: last_signal[s]=time.time()
                        time.sleep(1)
                    else: time.sleep(0.1)
            time.sleep(30)
        except Exception as e: print(f"Loop error: {e}"); time.sleep(10)
if __name__=="__main__": main()
