#!/usr/bin/env python3
"""Writes ai.json: a short AI read for each upcoming high-impact event (next 36h).
Keys come ONLY from GitHub Secrets (GROQ_API_KEY, MISTRAL_API_KEY, GEMINI_API_KEY). Never put them in the repo or index.html.
The AI only explains/second-guesses the existing scenario model: it never replaces the real numbers."""
import json, os, re, sys, time, urllib.request, urllib.error
from datetime import datetime, timezone, timedelta

def load(p):
    try:
        return json.load(open(p, encoding="utf-8"))
    except Exception:
        return None

def post(url, headers, body, timeout=40):
    req = urllib.request.Request(url, data=json.dumps(body).encode(), headers={"Content-Type": "application/json", "User-Agent": "alpha-matrix/1.0", **headers})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return json.load(r)
    except urllib.error.HTTPError as e:
        raise RuntimeError("HTTP %s %s" % (e.code, e.read()[:200].decode("utf-8", "ignore")))

SYS = "You are a cautious macro analyst for gold (XAUUSD) and NASDAQ. Be concrete and short (max 70 words). English only. Never give a certainty; state what would invalidate the view."

def ask(prompt, system=None, max_tokens=220):
    ks = [n for n in ("GROQ_API_KEY","GROQ_API_KEY_2","MISTRAL_API_KEY","MISTRAL_API_KEY_2","GEMINI_API_KEY") if os.environ.get(n)]
    print("AI keys visible to the script:", ks or "NONE (add them in GitHub Secrets)")
    msgs = [{"role": "system", "content": system or SYS}, {"role": "user", "content": prompt}]
    def keys(n):
        return [v for v in (os.environ.get(n), os.environ.get(n + "_2")) if v]
    for k in keys("GROQ_API_KEY"):
        try:
            j = post("https://api.groq.com/openai/v1/chat/completions", {"Authorization": "Bearer " + k}, {"model": "llama-3.3-70b-versatile", "messages": msgs, "temperature": 0.2, "max_tokens": max_tokens})
            return j["choices"][0]["message"]["content"].strip(), "groq"
        except Exception as e:
            print("groq key failed", e)
    for k in keys("MISTRAL_API_KEY"):
        try:
            j = post("https://api.mistral.ai/v1/chat/completions", {"Authorization": "Bearer " + k}, {"model": "mistral-small-latest", "messages": msgs, "temperature": 0.2, "max_tokens": max_tokens})
            return j["choices"][0]["message"]["content"].strip(), "mistral"
        except Exception as e:
            print("mistral key failed", e)
    for k in keys("GEMINI_API_KEY"):
        try:
            j = post("https://generativelanguage.googleapis.com/v1beta/models/gemini-2.0-flash:generateContent?key=" + k, {}, {"contents": [{"parts": [{"text": msgs[0]["content"] + "\n\n" + prompt}]}]})
            return j["candidates"][0]["content"]["parts"][0]["text"].strip(), "gemini"
        except Exception as e:
            print("gemini key failed", e)
    return None, None

def main():
    news = load("news.json") or []
    if isinstance(news, dict):
        news = news.get("events") or news.get("items") or []
    ctx = load("context.json") or {}
    old = load("ai.json") or {}
    notes = old.get("notes", {})
    now = datetime.now(timezone.utc)
    done = 0
    for it in news:
        try:
            if str(it.get("impact", it.get("imp", ""))).lower() != "high" or str(it.get("country", "USD")) != "USD":
                continue
            when = datetime.fromisoformat(str(it["date"]).replace("Z", "+00:00"))
            if not (now - timedelta(hours=1) <= when <= now + timedelta(hours=36)):
                continue
            key = re.sub(r"[^A-Za-z0-9]+", "_", str(it.get("title")) + "_" + str(it.get("date")))
            sig = "|".join(str(it.get(x)) for x in ("forecast", "previous", "actual")) + "|" + str(ctx.get("updated"))
            if notes.get(key, {}).get("sig") == sig:
                continue
            prompt = ("Event: %s (%s UTC)\nPrevious: %s | Forecast: %s | Actual: %s\nMarket context: %s\n"
                      "Give: 1) likely surprise direction and why 2) effect on gold and NASDAQ 3) what would invalidate it. "
                      "If the actual is printed, judge the reaction instead.") % (
                it.get("title"), it.get("date"), it.get("previous"), it.get("forecast"), it.get("actual") or "not yet",
                json.dumps({k: ctx.get(k) for k in ("f_usd", "f_trend", "f_gs", "n_trend", "n_yld", "n_vix", "lead_notes")}, ensure_ascii=False)[:900])
            txt, src = ask(prompt)
            if txt:
                notes[key] = {"text": txt, "src": src, "sig": sig, "at": now.isoformat(timespec="minutes")}
                done += 1
            time.sleep(2)
        except Exception as e:
            print("skip", e)
    # keep file small
    for k in sorted(notes, key=lambda x: notes[x].get("at", ""))[:-30]:
        notes.pop(k, None)
    json.dump({"updated": now.isoformat(timespec="minutes"), "notes": notes}, open("ai.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print("notes written:", done)

if __name__ == "__main__":
    main()
