#!/usr/bin/env python3
"""Runs at each session start (Asia 00:00, London 07:00, New York 13:00 UTC = Morocco time).
Reads the real 15m candles, summarises the session that just ended, asks the AI for 5 different notification texts
({name} is replaced by each member's name in the site) plus a short plan, and writes notif.json."""
import json, os, sys, urllib.request
from datetime import datetime, timezone, timedelta
sys.path.insert(0, os.path.dirname(__file__))
from ai_brief import ask

SESS = [("asia", 0, 7, "Asia"), ("london", 7, 13, "London"), ("ny", 13, 20, "New York")]
SYMS = {"Gold": ["XAUUSD=X", "GC=F"], "NASDAQ": ["NQ=F"]}  # gold: spot first (same levels as the broker), futures as fallback

def candles(sym):
    u = "https://query1.finance.yahoo.com/v8/finance/chart/%s?range=7d&interval=15m" % sym
    req = urllib.request.Request(u, headers={"User-Agent": "Mozilla/5.0"})
    q = json.load(urllib.request.urlopen(req, timeout=30))["chart"]["result"][0]
    z = q["indicators"]["quote"][0]
    out = []
    for i, t in enumerate(q.get("timestamp") or []):
        if None in (z["open"][i], z["high"][i], z["low"][i], z["close"][i]):
            continue
        out.append((datetime.fromtimestamp(t, timezone.utc), z["open"][i], z["high"][i], z["low"][i], z["close"][i]))
    return out

def stat(cs, day, a, b):
    w = [c for c in cs if c[0].date().isoformat() == day and a <= c[0].hour + c[0].minute / 60 < b]
    if len(w) < 2:
        return None
    return {"o": w[0][1], "h": max(c[2] for c in w), "l": min(c[3] for c in w), "c": w[-1][4]}

def prev_weekday(d):
    d -= timedelta(days=1)
    while d.weekday() >= 5:
        d -= timedelta(days=1)
    return d

def facts(name, cs, day, cur_idx):
    """facts about the session that just ended, as plain text"""
    today = datetime.fromisoformat(day).date()
    if cur_idx == 0:
        pd = prev_weekday(today).isoformat(); k = SESS[2]; st = stat(cs, pd, k[1], k[2]); ref = None; label = "yesterday's New York"
    else:
        k = SESS[cur_idx - 1]; st = stat(cs, day, k[1], k[2]); label = k[3]
        ref = stat(cs, day, SESS[0][1], SESS[0][2]) if cur_idx == 2 else None
    if not st:
        return "%s: no data for %s." % (name, label)
    rng = st["h"] - st["l"]
    dirn = "up" if st["c"] > st["o"] else "down"
    t = "%s %s session: high %.2f, low %.2f, range %.2f, closed %s (%.2f)." % (name, label, st["h"], st["l"], rng, dirn, st["c"])
    if cur_idx == 2:  # London just ended: compare with Asia
        asia = stat(cs, day, 0, 7)
        if asia:
            sh, sl = st["h"] > asia["h"], st["l"] < asia["l"]
            t += " London %s the Asia range (Asia %.2f-%.2f)." % ("swept both sides of" if sh and sl else "swept the high of" if sh else "swept the low of" if sl else "stayed inside", asia["l"], asia["h"])
    if cur_idx == 1:  # Asia just ended
        pass
    return t

def short(name, cs, day, idx):
    """one short plain sentence about the session that just ended"""
    today = datetime.fromisoformat(day).date()
    if idx == 0:
        st = stat(cs, prev_weekday(today).isoformat(), 13, 20); lab = "New York"
    else:
        st = stat(cs, day, SESS[idx - 1][1], SESS[idx - 1][2]); lab = SESS[idx - 1][3]
    if not st:
        return ""
    s = "%s: %s closed %s" % (name, lab, "higher" if st["c"] > st["o"] else "lower")
    if idx == 2:
        asia = stat(cs, day, 0, 7)
        if asia:
            sh, sl = st["h"] > asia["h"], st["l"] < asia["l"]
            if sh and sl: s += ", took both sides of Asia"
            elif sh: s += ", swept the Asia high"
            elif sl: s += ", swept the Asia low"
            else: s += ", stayed inside Asia"
    return s + "."

def main():
    now = datetime.now(timezone.utc)
    h = now.hour + now.minute / 60
    idx = next((i for i, s in enumerate(SESS) if s[1] <= h < s[1] + 3), None)
    manual = os.environ.get("GITHUB_EVENT_NAME") == "workflow_dispatch"
    if manual and (idx is None or now.weekday() >= 5):
        idx = next((i for i, s in enumerate(SESS) if s[1] <= h < s[2]), 2)  # manual test: use the session of the moment
        print("manual run, using session", SESS[idx][0])
    elif idx is None or now.weekday() >= 5:
        print("not a session start window"); return
    day = now.date().isoformat(); key = "%s_%s" % (day, SESS[idx][0])
    old = {}
    try: old = json.load(open("notif.json", encoding="utf-8"))
    except Exception: pass
    ses = old.get("sessions", {})
    if ses.get(key, {}).get("src") not in (None, "template"):
        print("already done", key); return
    fx = []; short_facts = []
    for n, syms in SYMS.items():
        try:
            cs = None
            for sym in syms:
                try:
                    c = candles(sym)
                    if len(c) >= 100:
                        cs = c; print(n, "source", sym); break
                except Exception as e:
                    print("candles failed", sym, e)
            if cs is None:
                raise RuntimeError("no candles")
            fx.append(facts(n, cs, day, idx)); short_facts.append(short(n, cs, day, idx))
        except Exception as e: fx.append("%s: data unavailable." % n); print("candles failed", n, e)
    name = SESS[idx][3]
    recap_facts = " ".join(fx)
    prompt = ("The %s trading session has just started (times are Morocco time). Facts about the previous session, use ONLY these, invent no numbers:\n%s\n\n"
              "Return ONLY JSON: {\"texts\": [5 different notification messages], \"recap\": \"one sentence\", \"plan\": \"max 30 words on what to watch in this session\"}.\n"
              "Rules for each text: English, max 230 characters, starts with a casual greeting using the literal placeholder {name} (e.g. 'Hey {name}'), says the %s session is now open, "
              "then one short recap sentence of the previous session in plain words. Vary the wording, rhythm and greeting in all 5. No emojis, no hashtags, no promises of profit.") % (name, recap_facts, name)
    txt, src = ask(prompt, "You write short, sharp trading-desk notifications for a small trading team.", 700)
    item = None
    if txt:
        try:
            a, b = txt.index("{"), txt.rindex("}")
            j = json.loads(txt[a:b + 1])
            tx = [t for t in j.get("texts", []) if isinstance(t, str) and "{name}" in t][:5]
            if tx:
                item = {"texts": tx, "recap": str(j.get("recap", ""))[:300], "plan": str(j.get("plan", ""))[:260], "src": src}
        except Exception as e:
            print("bad AI json", e)
    if not item:
        short = " ".join(f for f in short_facts if f)
        item = {"texts": ["Hey {name}, the %s session is now open. %s" % (name, short)[:230], "{name}, %s just started. %s" % (name, short)[:230]], "recap": short[:300], "plan": "", "src": "template"}
    item["at"] = now.isoformat(timespec="minutes")
    ses[key] = item
    for k in sorted(ses)[:-12]:
        ses.pop(k, None)
    json.dump({"updated": item["at"], "sessions": ses}, open("notif.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print("written", key, item["src"])

main()
