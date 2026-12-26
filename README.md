# My Stock Dashboard (free hosting)

A phone-friendly stock dashboard. GitHub Actions refreshes the data every weekday evening, and GitHub Pages hosts the page. Both are free.

## Setup (about 10 minutes, once)

1. **Create a GitHub account** at github.com if you don't have one.
2. **Create a new repository**, e.g. `stock-dashboard`. Public is fine, because your holdings stay in your phone's browser, not in the repo.
3. **Upload all files** in this folder, keeping the structure:
   - `index.html`
   - `stock_advisor.py`
   - `requirements.txt`
   - `README.md`
   - `.github/workflows/update.yml` (the `.github` folder must be included)
4. **Allow the workflow to write data:** go to Settings, then Actions, then General. Under "Workflow permissions", choose **Read and write permissions** and save.
5. **Run it once:** go to the Actions tab, pick "Update stock data", then "Run workflow". Wait about 2 minutes until it shows a green tick. This creates `data.json`.
6. **Turn on the website:** go to Settings, then Pages. Under "Build and deployment", choose "Deploy from a branch", select `main` and `/ (root)`, then save.
7. After about a minute, your site is live at `https://<your-username>.github.io/stock-dashboard/`. Open it on your phone, and add it to your home screen for an app-like icon.

## Using it

- **Top picks:** stocks that pass the buy rules today.
- **My holdings:** add each stock with your buy price and quantity. The page gives HOLD MORE, HOLD, TRIM, or EXIT. Set your budget, the max % per stock, and the stop-loss % in Settings. These are saved only on that phone and browser.
- **All stocks:** search any stock in the list for full details.

## Changing things

- **Which stocks are tracked:** edit `UNIVERSE` in `stock_advisor.py`. NSE stocks use the `.NS` suffix, e.g. `ZOMATO.NS`.
- **When it updates:** edit the `cron` line in `.github/workflows/update.yml`. It currently runs at 6:00 PM IST on weekdays.
- **Run the workflow again any time** from the Actions tab.

## Limits

- Data comes from Yahoo Finance, which tracks NSE prices. It can be delayed or missing for some stocks. Check important numbers on NSE.
- GitHub's scheduled runs can start a few minutes late. Yahoo may occasionally block the run; if so, run it again later.
- The analysis is rule-based. It is not a guarantee of returns, and the decisions and the money are yours. Check the company's latest filings before acting.

## Groww holdings sync (optional)

The workflow can read your Groww holdings each weekday and save them **encrypted**. Only you can open them, with your passphrase, in your browser.

1. **Get Groww API credentials:** log in at https://groww.in/trade-api, open the Trading APIs section, and generate an API key and secret. Use read-only access if Groww offers it. This app only reads holdings. It never places orders.
2. **Add three secrets:** go to repo Settings → Secrets and variables → Actions → New repository secret. Add:
   - `GROWW_API_KEY`: your API key
   - `GROWW_API_SECRET`: your API secret
   - `HOLDINGS_PASSPHRASE`: a passphrase of your choice (at least 12 characters). Keep a copy somewhere safe, because the data cannot be opened without it.
3. Run "Update stock data" once from the Actions tab.
4. On the site, open **My holdings**, type your passphrase, and tap **Unlock Groww holdings**.

Your API secret and passphrase are stored only as GitHub secrets. They are never written into the public files.
