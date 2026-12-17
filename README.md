ALPHA MATRIX
============
Private web app for a 5-member trading team. Single file front end (index.html, vanilla JS, no build step),
Firebase backend, GitHub Actions for market data and AI. Hosted on GitHub Pages (and Vercel).

Members: NOAMANE (owner/admin), HOSSAM, YASSINE, MONCEF, AMINE (moderator).
Live: https://noamanetaoufiq-web.github.io/AlphaMatrix


1. WHAT THE SITE DOES
---------------------
LEADERBOARD   ranks and stars. Every star = money (STAR_VALUE_USD). END SEASON resets only the rank, never history.
MVP           weekly MVP. Points: +1 site opened, +3 daily bias, +5 weekly bias, +8 monthly bias, +2 per mission star.
              Eligible = clean week (no strike/absence/retard), not in a Pro timeout, at least MVP_MIN points.
MISSIONS      admin creates missions with a date + time deadline (closes by itself). Reward = stars or "remove 1 strike".
TEAM RULES    strikes (3 strikes = out), ABSENCES, RETARDS (4 retards = 1 absence), STRIKE PRO (timeouts).
              AMINE can manage strikes, strike pro, retards and absences like the owner.
RISK          position size calculator.
MARKET NEWS   economic calendar with an automatic decision for GOLD (and NASDAQ) before and after each release.
SESSIONS      Asia / London / New York structure read from real 15 minute candles, in Morocco time.
MARKET BIAS   daily / weekly / monthly bias per asset, locked at the close.
MEMBER BIAS   each member posts his own read (text, bias, images), then sees the team.
BROADCAST     recaps and reports for the team.
Header        session badge (which session is live), notification bell (per member history), PWA install.


2. ARCHITECTURE
---------------
Front end : index.html (about 450 KB). Views are string templates, renderAll() rebuilds the page.
            State object `state`, defaults in ensure(). Top level const must be declared before the auto login block.
Auth      : Firebase Auth email/password. Emails are fake: name@alphamatrix.app (admin = noamane@alphamatrix.app).
Database  : Firebase Realtime Database, project alpha-matrix-1d5c1.
              alpha_v16     main state. Admin writes the whole state; members write only their own paths
                            (activity, mission submissions); AMINE writes the discipline paths.
              alpha_bias_v1 Member Bias posts (meta/daily|weekly|monthly/<key>/<member>), images, newsAlerts.
              alpha_backup  daily automatic copy of alpha_v16 made by the admin browser, with a RESTORE tool.
            Rules: backend/database.rules.json (paste in Firebase Console > Realtime Database > Rules > Publish).
Safety    : save() refuses to write before the first successful read (dbLoaded flag). This prevents the
            "empty state overwrote the database" bug.
PWA       : manifest.json, sw.js, pwa/*.png. Notifications are shown by the service worker.
            iPhone needs iOS 16.4+ and the app added to the Home Screen first.
Time      : Morocco time is a constant (MA_OFF_H = 0, GMT). If Morocco changes its clock, change only that number.
            Sessions are defined in UTC hours: Asia 00-07, London 07-13, New York 13-20. They shift by one hour
            when London/New York change daylight saving time.


3. REPOSITORY LAYOUT
--------------------
index.html                      the whole app
sw.js, manifest.json, pwa/      PWA files
price-proxy-worker.js           Cloudflare Worker, CORS proxy for Yahoo / Stooq / gold-api prices
backend/database.rules.json     Firebase rules
scripts/
  fetch_calendar.py             builds news.json from the faireconomy feed and merges actuals.json
  fetch_actuals.py              real printed values (BLS, FRED fallback, Fed statement for FOMC) -> actuals.json
  fetch_leading.py              leading indicators evidence (FRED) -> context.json
  fetch_context.py              market context (USD, trend, seasonality, VIX, yields) -> context.json
  fetch_bias.py                 market bias data -> bias.json
  notify_news.py                Discord alert before high impact news
  ai_brief.py                   AI second opinion per high impact event -> ai.json
  session_notify.py             session start texts written by AI -> notif.json
.github/workflows/
  update-calendar.yml           hourly: calendar + context
  news-actuals.yml              every 5 minutes during US data hours: real actual value
  ai-brief.yml                  every 3 hours on weekdays: ai.json
  session-notify.yml            at 00:00, 07:00, 13:00 UTC on weekdays: notif.json
Generated data files in the repo root: news.json, context.json, actuals.json, actuals_status.json, bias.json, ai.json, notif.json.
The site reads them from raw.githubusercontent.com.


4. MARKET NEWS LOGIC
--------------------
- The calendar feed has no "actual". fetch_actuals.py gets it from the official source (CPI, PPI, NFP from BLS,
  FRED as fallback, FOMC from the Fed statement) and writes actuals.json. The site also polls every minute.
- BEFORE the release: scenario model. Inputs: forecast, previous, leading data, seasonality, USD and yields, trend.
  It gives odds of "above forecast / in line / below forecast". Maximum confidence is about 55-65 percent, so most
  of the time the decision is WAIT. A lean needs 58 percent or more. Session structure adds or removes 5 points.
- AFTER the release: surprise (actual vs forecast) and the reaction path decide BUY / SELL / WAIT.
- Released but actual not found yet: WAIT, reading the print.
- Gold and NASDAQ use different drivers (gold: USD, yields, trend; NASDAQ: trend, yields, VIX).
- Not financial advice.


5. SESSIONS
-----------
Candles: Yahoo GC=F (gold) and NQ=F (NASDAQ), 15 minutes, 10 days, through the price proxy.
Per session: high, low, range, time of high and low.
Asia      range compared with the median Asia range of the last 5 days. 75 percent or less = ACCUMULATION.
London    swept Asia low and reclaimed = bullish manipulation; swept Asia high and rejected = bearish;
          broke and held = expansion; both sides = choppy.
New York  same logic against the London range.
Also      new high / low versus yesterday and versus the last 5 days.
Result    score -> Bullish / Bearish / no clear structure.


6. NOTIFICATIONS
----------------
All notifications go into the history of the member who receives them (bell in the header, stored in his browser).
- Session start: "Hey <name>, London is open ..." with a short recap of the previous session.
  Texts are written by AI (5 variants, each member gets a different one) and stored in notif.json.
  If the AI result is not there after 14 minutes, the site builds the text itself from the candles.
- Bias deadline: only if the member has not posted yet. Daily 19:00-21:00 UTC, weekly Saturday 12:00 and Sunday
  17:00-21:00 UTC (closes Sunday 21:00), monthly on the last trading day from 15:00 UTC.
- New mission, plus high impact news alerts to Discord.
Limit: phone notifications appear only while the site is open or in the background. History is per device.


7. AI
-----
scripts/ai_brief.py and scripts/session_notify.py call Groq (llama-3.3-70b-versatile), then Mistral
(mistral-small-latest), then Gemini (gemini-1.5-flash). They run ONLY inside GitHub Actions.
API keys live ONLY in GitHub Secrets. Never put a key in index.html or in the repo (the site is public).
Secrets (Settings > Secrets and variables > Actions):
  GROQ_API_KEY, GROQ_API_KEY_2, MISTRAL_API_KEY, MISTRAL_API_KEY_2, GEMINI_API_KEY, BLS_API_KEY (optional)
The AI explains and second guesses. It never replaces the real numbers.


8. SETUP FROM ZERO
------------------
1. Create a GitHub repo, upload all files keeping the folders, enable Pages (branch main, root).
2. Firebase: create the project, enable Realtime Database and Authentication (email/password).
   Create the 5 users name@alphamatrix.app, paste backend/database.rules.json in Rules, Publish.
3. Put your Firebase config in index.html.
4. Optional: deploy price-proxy-worker.js on Cloudflare Workers, then paste the URL in MARKET BIAS > My price proxy.
5. Add the GitHub Secrets (section 7). Run each workflow once with "Run workflow".
6. Members open the site, add it to the Home Screen (iPhone), and tap Enable notifications.


9. UPDATING
-----------
Upload the changed files to the same paths (GitHub > Add file > Upload files). After each change check the
list of files that must be uploaded. Rules changes must also be published in the Firebase Console.


10. KNOWN LIMITS
----------------
- Firebase free plan has no history: the daily alpha_backup copy is the only restore point.
- The Discord webhook URLs are inside index.html (the site is public). A Cloudflare Worker in front of Discord would hide them.
- Sessions use fixed UTC hours.
- Firebase rules were written but could not be tested with the emulator: use Rules Playground after each change.
