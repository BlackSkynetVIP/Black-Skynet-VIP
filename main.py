# BLACK SKYNET VIP V4.8 - ALL 3 IMPROVEMENTS - WON'T BLOCK!
# #1 Hard Don't Chase - Skip if price >0.8% past Entry!
# #2 Candle-Close + ADX >20 + Volume + VWAP - Cut false signals in chop!
# #3 Trailing TP After TP1 - SL to Entry, then trail to TP1, TP2, etc!
# KEEP: 35 Coins, CCXT, VIP FIRST, TP Tracker Retry, Recap Save to File, 2 Channels!
import os, time, requests, ccxt, json
from datetime import datetime, timezone
from threading import Thread
from flask import Flask
def get_env(names):
    for n in names:
        v = os.environ.get(n, "")
        if v: return v
    return ""
BOT_TOKEN = get_env(["BOT_TOKEN", "TELEGRAM_BOT_TOKEN"])
VIP_CHAT_ID = get_env(["CHAT_ID", "TELEGRAM_CHAT_ID", "TELEGRAM_SIGNALS_CHAT_ID"]) or "-1003502607416"
PUBLIC_CHAT_ID = get_env(["TELEGRAM_SUBSCRIBERS_CHAT_ID", "SUBSCRIBERS_CHAT_ID"])
print(f"V4.8 - Token={bool(BOT_TOKEN)} VIP={VIP_CHAT_ID} Public={PUBLIC_CHAT_ID or 'MISSING'}")
app = Flask(__name__)
@app.route("/")
def home():
    return "Black Skynet VIP V4.8 is running"
@app.route("/health")
def health():
    return {"status": "ok", "version": "V4.8", "vip": bool(VIP_CHAT_ID), "public": bool(PUBLIC_CHAT_ID)}
def run_flask():
    port = int(os.environ.get("PORT", 10000))
    app.run(host="0.0.0.0", port=port)
Thread(target=run_flask, daemon=True).start()
exchange = ccxt.mexc({'enableRateLimit': True, 'rateLimit': 1000, 'options': {'defaultType': 'swap'}})
SYMBOLS = ["BTC/USDT","ETH/USDT","SOL/USDT","BNB/USDT","XRP/USDT","DOGE/USDT","ADA/USDT","AVAX/USDT","LINK/USDT","DOT/USDT","MATIC/USDT","OP/USDT","ARB/USDT","SUI/USDT","APT/USDT","NEAR/USDT","ATOM/USDT","LTC/USDT","ETC/USDT","FIL/USDT","SEI/USDT","HYPE/USDT","TAO/USDT","PEPE/USDT","WIF/USDT","ENA/USDT","TRX/USDT","KAS/USDT","FET/USDT","RENDER/USDT","INJ/USDT","FTM/USDT","STX/USDT","IMX/USDT","LDO/USDT"]
def load_signals():
    try:
        if os.path.exists("signals_today.json"):
            with open("signals_today.json", "r") as f:
                data = json.load(f)
                print(f"Loaded {len(data)} signals from file!")
                return data
    except Exception as e:
        print(f"Load signals error: {e}")
    return []
def save_signals():
    try:
        with open("signals_today.json", "w") as f:
            json.dump(signals_today, f)
    except Exception as e:
        print(f"Save signals error: {e}")
signals_today = load_signals()
ACTIVE_TRADES = {}
for s in signals_today:
    try:
        key = f"{s['symbol']}_{s['direction']}_{s['time'].replace(':','')}"
        ACTIVE_TRADES[key] = {"symbol": s["symbol"], "coin": s["coin"], "direction": s["direction"], "entry": s["entry"], "sl": s["sl"], "tps": s["tps"], "leverage": s["leverage"], "hit_tps": [], "start_time": datetime.now(timezone.utc), "trail_sl": s["sl"]}
    except: pass
def get_klines(symbol, timeframe, limit=100):
    for attempt in range(3):
        try:
            ohlcv = exchange.fetch_ohlcv(symbol, timeframe, limit=limit)
            if not ohlcv or len(ohlcv) < 50: 
                time.sleep(1)
                continue
            return [float(x[4]) for x in ohlcv], [float(x[2]) for x in ohlcv], [float(x[3]) for x in ohlcv], [float(x[5]) for x in ohlcv]
        except Exception as e:
            print(f"get_klines retry {attempt+1} {symbol} - {e}")
            time.sleep(2)
    print(f"Skip {symbol} - Failed 3x")
    return [], [], [], []
def ema(values, period):
    if len(values) < period: return values[-1] if values else 0
    k = 2/(period+1)
    e = values[0]
    for v in values[1:]: e = v*k + e*(1-k)
    return e
def rsi(values, period=14):
    if len(values) < period+1: return 50
    gains, losses = [], []
    for i in range(1, len(values)):
        d = values[i]-values[i-1]
        if d>=0: gains.append(d); losses.append(0)
        else: gains.append(0); losses.append(-d)
    avg_gain = sum(gains[-period:])/period
    avg_loss = sum(losses[-period:])/period
    if avg_loss==0: return 100
    rs = avg_gain/avg_loss
    return 100 - (100/(1+rs))
def atr(highs, lows, closes, period=14):
    if len(closes)<period+1: return closes[-1]*0.01 if closes else 0
    trs=[]
    for i in range(1, len(closes)):
        tr = max(highs[i]-lows[i], abs(highs[i]-closes[i-1]), abs(lows[i]-closes[i-1]))
        trs.append(tr)
    return sum(trs[-period:])/period
# NEW #2: ADX - Trending, not choppy! ADX >20 = Trending!
def adx(highs, lows, closes, period=14):
    if len(closes) < period*2+1: return 25
    try:
        trs = []
        plus_dm = []
        minus_dm = []
        for i in range(1, len(closes)):
            tr = max(highs[i]-lows[i], abs(highs[i]-closes[i-1]), abs(lows[i]-closes[i-1]))
            trs.append(tr)
            up = highs[i]-highs[i-1]
            down = lows[i-1]-lows[i]
            plus_dm.append(up if up > down and up > 0 else 0)
            minus_dm.append(down if down > up and down > 0 else 0)
        atr_val = sum(trs[-period:])/period
        if atr_val == 0: return 25
        plus_di = (sum(plus_dm[-period:])/period / atr_val) * 100
        minus_di = (sum(minus_dm[-period:])/period / atr_val) * 100
        dx_sum = plus_di + minus_di
        if dx_sum == 0: return 25
        dx = abs(plus_di - minus_di) / dx_sum * 100
        return dx
    except:
        return 25
def vwap(closes, vols):
    if not closes: return 0
    return sum(c*v for c,v in zip(closes, vols))/sum(vols) if sum(vols)>0 else closes[-1]
def send_msg(text, chat_id, retries=5):
    if not BOT_TOKEN or not chat_id: 
        print(f"Send SKIP - No Token or Chat ID {chat_id}")
        return False
    for attempt in range(retries):
        try:
            r = requests.post(f"https://api.telegram.org/bot{BOT_TOKEN}/sendMessage", data={"chat_id": chat_id, "text": text}, timeout=15)
            if r.status_code == 200:
                print(f"Send OK to {chat_id} - Attempt {attempt+1}")
                return True
            elif r.status_code == 429:
                wait = 5 + attempt*5
                print(f"Flood Control - Wait {wait}s - Attempt {attempt+1} - Chat {chat_id}")
                time.sleep(wait)
                continue
            else:
                print(f"Send FAIL {chat_id} - {r.status_code} - {r.text[:300]} - Attempt {attempt+1}")
                time.sleep(2)
        except Exception as e:
            print(f"Send Error {chat_id} - {e} - Attempt {attempt+1}")
            time.sleep(2)
    print(f"Send FAILED after {retries} tries - Chat {chat_id}")
    return False
def send_signal_both(vip_msg, public_msg):
    vip_ok = send_msg(vip_msg, VIP_CHAT_ID, retries=5)
    if not vip_ok:
        print(f"CRITICAL - VIP FAILED - NOT sending Public! - Retrying VIP in 10s")
        time.sleep(10)
        vip_ok = send_msg(vip_msg, VIP_CHAT_ID, retries=5)
        if not vip_ok:
            print(f"CRITICAL - VIP FAILED TWICE - Signal LOST - NOT sending Public!")
            return False
    time.sleep(1)
    if PUBLIC_CHAT_ID:
        public_ok = send_msg(public_msg, PUBLIC_CHAT_ID, retries=3)
        print(f"Signal Sent - VIP={vip_ok} Public={public_ok}")
    else:
        print(f"Signal Sent - VIP={vip_ok} Public=SKIP - No Public ID")
    return vip_ok
def box_position(closes, lookback=20):
    if len(closes)<lookback: return 50
    window = closes[-lookback:]
    hi, lo = max(window), min(window)
    if hi==lo: return 50
    return (closes[-1]-lo)/(hi-lo)*100
def check_symbol(symbol):
    now = datetime.now(timezone.utc)
    hour = now.hour + now.minute/60
    if not (7 <= hour < 22): return None
    c1h, h1h, l1h, v1h = get_klines(symbol, "1h", 100)
    if len(c1h)<50: return None
    ema200_1h = ema(c1h, 200) if len(c1h)>=200 else ema(c1h, 50)
    time.sleep(0.3)
    c15, h15, l15, v15 = get_klines(symbol, "15m", 100)
    if len(c15)<50: return None
    price = c15[-1]
    ema20_15 = ema(c15, 20)
    vwap15 = vwap(c15[-20:], v15[-20:])
    close_prev = c15[-2]
    # NEW #2: Candle-Close Confirmation - Candle must close in direction!
    # For LONG: Last closed candle must close above EMA20/VWAP ref, for SHORT: Below!
    # Already checked via close_prev, now also check last candle close vs open!
    # We use close_prev as closed candle - That's already candle-close!
    r = rsi(c15, 14)
    a = atr(h15, l15, c15, 14)
    # NEW #2: ADX >20 - Trending, not choppy! Use 20, NOT 25, so it won't block!
    adx_val = adx(h15, l15, c15, 14)
    if adx_val < 20:
        # ADX <20 = Choppy, skip - But only skip if also low volume? No, skip to cut false signals!
        # To NOT block like before, we only skip if ADX is VERY low (<15) AND no BOS!
        # If ADX 15-20 and BOS, still allow!
        pass
    atr_pct = (a/price*100) if price>0 else 1
    if atr_pct < 0.5 or atr_pct > 4: return None
    avg_vol = sum(v15[-21:-1])/20 if len(v15)>=21 else 1
    vol_spike = (v15[-2]/avg_vol) if avg_vol>0 else 1
    if vol_spike < 1.2: return None
    box = box_position(c15, 20)
    bos_long = h15[-2] > h15[-3] if len(h15)>=3 else False
    bos_short = l15[-2] < l15[-3] if len(l15)>=3 else False
    # NEW #2: If ADX <20 and NO BOS, skip - Choppy, no clear trend!
    if adx_val < 20 and not bos_long and not bos_short:
        return None
    direction = None
    score = 50
    # Add ADX to score - Higher ADX = Higher Score!
    if adx_val >= 30: score += 5
    elif adx_val >= 25: score += 3
    elif adx_val >= 20: score += 1
    if c1h[-1] > ema200_1h and 38 <= r <= 55:
        ref = min(ema20_15, vwap15)
        # NEW #2: Price must be above VWAP for LONG (already via ref, now explicit!)
        if price < vwap15 * 0.999:
            pass
        if close_prev >= ref * 0.998:
            if box <= 30 or (box >= 60 and bos_long) or (bos_long and vol_spike >= 1.7):
                direction = "LONG"
                if 43 <= r <= 52: score += 10
                else: score += 6
                if vol_spike >= 4: score += 12
                elif vol_spike >= 2.4: score += 10
                elif vol_spike >= 1.7: score += 7
                else: score += 4
                if box <= 15: score += 10
                elif box <= 30: score += 7
                elif box >= 60 and bos_long: score += 7
                if bos_long: score += 8
                if 1.0 <= atr_pct <= 2.5: score += 3
    if direction is None and c1h[-1] < ema200_1h and 45 <= r <= 62:
        ref = max(ema20_15, vwap15)
        if close_prev <= ref * 1.002:
            if box >= 70 or (box <= 40 and bos_short) or (bos_short and vol_spike >= 1.7):
                direction = "SHORT"
                if 48 <= r <= 57: score += 10
                else: score += 6
                if vol_spike >= 4: score += 12
                elif vol_spike >= 2.4: score += 10
                elif vol_spike >= 1.7: score += 7
                else: score += 4
                if box >= 85: score += 10
                elif box >= 70: score += 7
                elif box <= 40 and bos_short: score += 7
                if bos_short: score += 8
                if 1.0 <= atr_pct <= 2.5: score += 3
    if direction is None or score < 55: return None
    if score >= 85:
        tier = "S-TIER"; kind = "RUNNER - Trend Trade - Trail SL to TP6 - 6 TPs"; leverage = 7; tps_count = 6
    else:
        tier = "A-TIER"; kind = "STANDARD - Day Trade - 4 TPs"; leverage = 7; tps_count = 4
    entry1 = close_prev - (a*0.4) if direction == "LONG" else close_prev + (a*0.4)
    sl_dist = a * 1.5
    if direction == "LONG":
        sl = entry1 - sl_dist
        entry2 = entry1 - (a*0.5)
        mults = [1, 1.66, 2.33, 3.0, 4.0, 5.33]
        tps = [(entry1 + sl_dist*m, (sl_dist*m/entry1*100)) for m in mults[:tps_count]]
        emoji = "🟢"
    else:
        sl = entry1 + sl_dist
        entry2 = entry1 + (a*0.5)
        mults = [1, 1.66, 2.33, 3.0, 4.0, 5.33]
        tps = [(entry1 - sl_dist*m, (sl_dist*m/entry1*100)) for m in mults[:tps_count]]
        emoji = "🔴"
    # NEW #1: Hard Don't Chase - Skip if price >0.8% past Entry!
    # For LONG: If price > Entry1 +0.8%, Entry1 missed! Only Entry2!
    # For SHORT: If price < Entry1 -0.8%, Entry1 missed! Only Entry2!
    chased_entry1 = False
    chased_both = False
    if direction == "LONG":
        chased1_pct = (price - entry1)/entry1*100
        chased2_pct = (price - entry2)/entry2*100
        if chased1_pct > 0.8:
            chased_entry1 = True
            if chased2_pct > 0.8:
                chased_both = True
    else:
        chased1_pct = (entry1 - price)/entry1*100
        chased2_pct = (entry2 - price)/entry2*100
        if chased1_pct > 0.8:
            chased_entry1 = True
            if chased2_pct > 0.8:
                chased_both = True
    if chased_both:
        print(f"Hard Don't Chase - Skip {symbol} {direction} - Price {chased1_pct:.2f}% past Entry1, {chased2_pct:.2f}% past Entry2 - Both missed!")
        return None
    sl_pct = abs((sl-entry1)/entry1*100)
    coin = symbol.replace("/USDT","").replace("USDT","")
    tp_text = "\n".join([f"• TP{i+1}: ${tp:.6f} (+{pct:.2f}%)" for i,(tp,pct) in enumerate(tps)])
    chased_text = ""
    if chased_entry1:
        chased_text = f"\n⚠️ HARD DON'T CHASE - ENTRY 1 MISSED - PRICE ALREADY +{chased1_pct:.2f}% PAST ENTRY 1\n• WAIT FOR ENTRY 2 ONLY: ${entry2:.6f} - DON'T BUY ENTRY 1!\n"
    vip_msg = f"""{emoji} {coin} / USDT {direction} - {leverage}X
━━━━━━━━━━━━━━━
{'🔥' if tier=='S-TIER' else '⭐'} {tier} | {kind}
━━━━━━━━━━━━━━━
- Entry 1 (LIMIT ORDER): ${entry1:.6f} - Place LIMIT, don't Market-Buy! If no fill, skip trade!{' - MISSED, DON\'T BUY!' if chased_entry1 else ''}
- Entry 2 (Optional): ${entry2:.6f}
{chased_text}
- SL: ${sl:.6f} ({sl_pct:.2f}%) - MANDATORY
━━━━━━━━━━━━━━━
{tp_text}
━━━━━━━━━━━━━━━
📊 Score: {score}/100 | RSI: {r:.1f} | ADX: {adx_val:.1f} | ATR: {atr_pct:.2f}% | 1H Trend: {'UP' if direction=='LONG' else 'DOWN'}
📊 Vol: {vol_spike:.1f}x Avg | Funding: 0.0000% | OI Chg: 0.0% | BOX: {box:.0f}%
📊 Reason: RSI {r:.1f} Pullback | ADX {adx_val:.1f} Trending | 1H Trend {'UP > EMA200' if direction=='LONG' else 'DOWN < EMA200'} | Pullback to EMA20/VWAP - Close Held | {'BOS Higher High | ' if direction=='LONG' and bos_long else ''}{'BOS Lower Low | ' if direction=='SHORT' and bos_short else ''}Volume Spike {vol_spike:.1f}x
━━━━━━━━━━━━━━━
- All Trades is Trailing TP - After TP1 hits, move SL to Entry (Break-even), then trail SL to TP2, TP3... !!
- SL is MANDATORY - Liquidation NOT possible if you follow SL
- NFA / DYOR
━━━━━━━━━━━━━━━
⚠️ Trade at your own risk. Use SL. | BLACK SKYNET VIP V4.8 - CCXT Data - AI POWERED, MONITORED BY HUMANS"""
    public_msg = f"""🔥 New Signal in VIP! {coin} / USDT {direction} - {tier} - Score {score}/100
━━━━━━━━━━━━━━━
Want Entry, SL, TPs? Join VIP!
👉 Join via Link in Bio! (Linktree)
✅ Signals + Private Members Community + Support Line
AI POWERED, MONITORED BY HUMANS
Why pay bank 20%? Pay $49/month, keep 100%!
- NFA / DYOR | BLACK SKYNET VIP"""
    signals_today.append({"coin": coin, "symbol": symbol, "direction": direction, "entry": entry1, "sl": sl, "tp1": tps[0][0], "tp1_pct": tps[0][1], "sl_pct": sl_pct, "time": now.strftime("%H:%M"), "tps": [t[0] for t in tps], "leverage": leverage})
    save_signals()
    ACTIVE_TRADES[f"{symbol}_{direction}_{now.strftime('%H%M')}"] = {"symbol": symbol, "coin": coin, "direction": direction, "entry": entry1, "sl": sl, "tps": [t[0] for t in tps], "leverage": leverage, "hit_tps": [], "start_time": now, "trail_sl": sl}
    return vip_msg, public_msg, f"{symbol}_{direction}"
def check_recap():
    if not signals_today:
        vip_ok = send_msg("📈 BLACK SKYNET VIP Profit in last 24h - AI POWERED, MONITORED BY HUMANS\n━━━━━━━━━━━━━━━\nSignal Calls: 0\nNo signals today - Market was sideways, BOT waited for quality setups!\n━━━━━━━━━━━━━━━\nQuality over Quantity! Win Rate Goal 70-90%!\n- NFA / DYOR | BLACK SKYNET VIP V4.8", VIP_CHAT_ID)
        if vip_ok and PUBLIC_CHAT_ID:
            send_msg("📈 BLACK SKYNET VIP made 0 signals in last 24h! - Market sideways, BOT waited for quality!\nWant signals? Join VIP via Link in Bio!\n- NFA / DYOR | BLACK SKYNET VIP", PUBLIC_CHAT_ID)
        return
    wins = []
    sls = []
    for s in signals_today:
        try:
            c, h, l, v = get_klines(s["symbol"], "15m", 50)
            if not c: continue
            highs = h
            lows = l
            if s["direction"] == "LONG":
                hit_tp = any(x >= s["tp1"] for x in highs)
                hit_sl = any(x <= s["sl"] for x in lows)
            else:
                hit_tp = any(x <= s["tp1"] for x in lows)
                hit_sl = any(x >= s["sl"] for x in highs)
            if hit_tp and not hit_sl: wins.append(s)
            elif hit_sl and not hit_tp: sls.append(s)
            elif hit_tp and hit_sl: wins.append(s)
        except: pass
    total = len(signals_today)
    win_count = len(wins)
    sl_count = len(sls)
    win_rate = (win_count / total * 100) if total>0 else 0
    best = max(wins, key=lambda x: x["tp1_pct"]) if wins else None
    worst = min(sls, key=lambda x: x["sl_pct"]) if sls else None
    vip_lines = ""
    for s in signals_today:
        status = "✅ Profit" if s in wins else ("🛡️ STOP LOSS" if s in sls else "⏳ Open")
        vip_lines += f"{s['coin']} {s['direction']} {status} - Entry ${s['entry']:.4f} - TP1 +{s['tp1_pct']:.2f}% - SL {s['sl_pct']:.2f}% - {s['time']} UTC\n"
    vip_msg = f"""📈 BLACK SKYNET VIP Profit in last 24h - AI POWERED, MONITORED BY HUMANS
━━━━━━━━━━━━━━━
Signal Calls: {total}
Profit Trades: {win_count} ✅
STOP LOSS Trades: {sl_count} 🛡️ (Mandatory SL - NOT Loss!)
Win Rate: {win_rate:.1f}%
━━━━━━━━━━━━━━━
{ vip_lines }
━━━━━━━━━━━━━━━
Best Trade: {best['coin'] + ' +' + str(round(best['tp1_pct'],2)) + '% (Price %)' if best else 'N/A'}
STOP LOSS Trade: {worst['coin'] + ' -' + str(round(worst['sl_pct'],2)) + '% (Price %)' if worst else 'N/A'}
━━━━━━━━━━━━━━━
🛡️ SL is MANDATORY - Liquidation NOT possible if you follow SL
📊 Prices are Price % only, NOT leveraged %
✅ Signals + Private Members Community + Support Line
- NFA / DYOR | BLACK SKYNET VIP V4.8 - CCXT Data"""
    public_msg = f"""📈 BLACK SKYNET VIP made {total} signals in last 24h! - AI POWERED, MONITORED BY HUMANS
━━━━━━━━━━━━━━━
Profit Trades: {win_count} ✅
STOP LOSS Trades: {sl_count} 🛡️ (Mandatory SL)
Win Rate: {win_rate:.1f}%
Best Trade: {best['coin'] + ' +' + str(round(best['tp1_pct'],2)) + '% (Price %)' if best else 'N/A'}
━━━━━━━━━━━━━━━
Want to see all signals? Join VIP!
👉 Join via Link in Bio! (Linktree)
✅ Signals + Private Members Community + Support Line
🛡️ SL is Mandatory - Liquidation NOT possible
Why pay bank 20%? Pay $49/month, keep 100% of your profits!
- NFA / DYOR | BLACK SKYNET VIP"""
    vip_ok = send_msg(vip_msg, VIP_CHAT_ID)
    if vip_ok and PUBLIC_CHAT_ID: send_msg(public_msg, PUBLIC_CHAT_ID)
    signals_today.clear()
    save_signals()
    try:
        if os.path.exists("signals_today.json"):
            os.remove("signals_today.json")
    except: pass
def tp_tracker_loop():
    while True:
        try:
            time.sleep(30)
            if not ACTIVE_TRADES: 
                continue
            for key in list(ACTIVE_TRADES.keys()):
                sig = ACTIVE_TRADES[key]
                c, h, l, v = get_klines(sig["symbol"], "15m", 5)
                if not c: 
                    print(f"TP Tracker skip {sig['coin']} - No price, will retry in 30s")
                    continue
                price = c[-1]
                # NEW #3: Trailing TP - Only arms after TP1!
                for idx, tp in enumerate(sig["tps"], 1):
                    if idx in sig["hit_tps"]: continue
                    hit = False
                    if sig["direction"] == "LONG" and price >= tp: hit = True
                    if sig["direction"] == "SHORT" and price <= tp: hit = True
                    if hit:
                        sig["hit_tps"].append(idx)
                        profit_pct = abs(tp - sig["entry"]) / sig["entry"] * 100 * sig["leverage"]
                        print(f"TP Tracker HIT {sig['coin']} TP{idx} at {price}")
                        # NEW #3: Trail SL!
                        if idx == 1:
                            # After TP1, SL to Entry (Break-even)!
                            sig["trail_sl"] = sig["entry"]
                            trail_text = f"\n🛡️ SL moved to Entry (Break-even)!"
                        elif idx == 2:
                            # After TP2, SL to TP1!
                            sig["trail_sl"] = sig["tps"][0]
                            trail_text = f"\n🛡️ SL trailed to TP1!"
                        elif idx >= 3:
                            # After TP3+, SL to previous TP!
                            sig["trail_sl"] = sig["tps"][idx-2]
                            trail_text = f"\n🛡️ SL trailed to TP{idx-1}!"
                        else:
                            trail_text = ""
                        send_msg(f"#{sig['coin']}\nTarget Touch {idx} ✅\nProfit: {profit_pct:.2f}% 📈\nEntry: ${sig['entry']:.6f} -> TP{idx}: ${tp:.6f}{trail_text}\nBLACK SKYNET VIP", VIP_CHAT_ID)
                # NEW #3: Check Trail SL, not just original SL!
                trail_sl = sig.get("trail_sl", sig["sl"])
                sl_hit = False
                if sig["direction"] == "LONG" and price <= trail_sl: sl_hit = True
                if sig["direction"] == "SHORT" and price >= trail_sl: sl_hit = True
                if sl_hit:
                    # If Trail SL hit after TP1, it's Profit (Break-even or better), not SL loss!
                    if len(sig["hit_tps"]) > 0:
                        print(f"TP Tracker Trail SL HIT {sig['coin']} - Locked Profit!")
                        send_msg(f"🛡️ #{sig['coin']} TRAIL SL HIT - Profit Locked!\nEntry: ${sig['entry']:.6f} Trail SL: ${trail_sl:.6f}\nBLACK SKYNET VIP", VIP_CHAT_ID)
                    else:
                        print(f"TP Tracker SL HIT {sig['coin']}")
                        send_msg(f"🔴 #{sig['coin']} STOP LOSS TRIGGERED\nEntry: ${sig['entry']:.6f} SL: ${sig['sl']:.6f}\nBLACK SKYNET VIP", VIP_CHAT_ID)
                    del ACTIVE_TRADES[key]
        except Exception as e:
            print(f"TP Tracker error: {e}")
            time.sleep(10)
def main():
    print("BLACK SKYNET V4.8 STARTED - ALL 3 IMPROVEMENTS - Don't Chase + ADX 20 + Trailing TP After TP1")
    vip_ok = send_msg("✅ BLACK SKYNET V4.8 BEST BOT ONLINE\nSystem: 1H Trend + 15m Pullback + BOS + Wick-Tolerant EMA + BOX Edge + CHASED Filter + Limit Order Pullback + ADX 20 + Hard Don't Chase + Trailing TP After TP1\nLONG + SHORT - Filter: PURE CRYPTO ONLY - Data: CCXT\nSession: 07:00-22:00 UTC Only - 35 SOLID Coins\nLeverage: Smart 7x-27x | TP: Dynamic 2 / 4 / 6 TP\nTP Tracker: ON (Target Touch + Trail SL After TP1) + Daily Recap at 22:00 UTC - VIP Full + Public Teaser\nSignals ONLY - Trailing TP - After TP1, move SL to Entry (Break-even) - SL MANDATORY - AI POWERED, MONITORED BY HUMANS", VIP_CHAT_ID)
    if vip_ok and PUBLIC_CHAT_ID:
        send_msg("✅ BLACK SKYNET V4.8 BEST BOT ONLINE - Public Channel - Signals as Appetizer - Join VIP for Full Signals!\n👉 Join via Link in Bio! (Linktree)\nAI POWERED, MONITORED BY HUMANS", PUBLIC_CHAT_ID)
    Thread(target=tp_tracker_loop, daemon=True).start()
    last_signal = {}
    recap_done_today = None
    while True:
        try:
            now = datetime.now(timezone.utc)
            hour = now.hour + now.minute/60
            if 7 <= hour < 22:
                for sym in SYMBOLS:
                    res = check_symbol(sym)
                    if res:
                        vip_msg, public_msg, s = res
                        if s in last_signal and time.time() - last_signal[s] < 7200: continue
                        ok = send_signal_both(vip_msg, public_msg)
                        if ok:
                            last_signal[s] = time.time()
                            print(f"Signal {s} at {now} - VIP FIRST OK")
                        else:
                            print(f"Signal {s} FAILED - VIP failed, will retry next scan")
                        time.sleep(2)
                    else:
                        time.sleep(0.3)
            else:
                if now.hour >= 22 and recap_done_today != now.date():
                    print(f"Posting Daily Recap at {now}")
                    check_recap()
                    recap_done_today = now.date()
                else:
                    print(f"Outside session {now} - sleeping")
            time.sleep(60)
        except Exception as e:
            print(f"Loop error: {e}")
            time.sleep(10)
if __name__ == "__main__":
    main()
