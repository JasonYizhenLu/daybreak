# Daybreak · A three-story market brief

The browser version previews a fictional portfolio. The standard-library Python worker fetches Yahoo Finance RSS and daily charts. It ranks 48 hours of normalized, deduplicated headlines, includes daily price changes, and sends an HTML and plain text email. The watchlist is unweighted. Prices may be delayed. This is a reading aid, not investment advice.

## Local setup

Use Python 3.10+ with timezone data. From the repository root in a Bash terminal, set your own symbols and mailbox. Replace all examples. Use an SMTP app password with an account that allows it. Keep values out of Git.

```bash
worker="$PWD/brief.py"
mkdir -p "$HOME/.daybreak"
cd "$HOME/.daybreak"
umask 077
export TICKERS='MSFT,AAPL,NVDA'
export SMTP_HOST='smtp.gmail.com' SMTP_PORT=465
export SMTP_USER='your-mailbox@example.com' MAIL_TO='recipient@example.com'
read -rs -p 'SMTP app password: ' SMTP_PASSWORD
export SMTP_PASSWORD
python3 "$worker"
```

The dry run writes daybreak.json to the current directory. Use **Import run** in the dashboard. Never publish this file. When ready use `python3 "$worker" --send` for immediate delivery or `python3 "$worker" --daily` for one run daily at or after 08:00 Toronto time. Run a single instance on an always-on device with persistent home storage. Starting it after 08:00 triggers today's delivery. It polls every 15 minutes, records the last success in ~/.daybreak-sent and retries failures. Port 465 uses implicit TLS and other ports use STARTTLS. There is no hosted scheduler. No OAuth support.

Yahoo availability and terms depend on network and region. Empty responses skip delivery, partial data is labeled. Run `python3 test_brief.py` in this folder to test against offline fixtures and a mock SMTP server.

## Preview

![Product screenshot](preview.png)
