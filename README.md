# 𝐓𝐇𝐄 𝐅𝐈𝐋𝐄 𝐁𝐎𝐓 — ARX ANAMUL

A Telegram digital-file store bot with a file catalog, manual Nagad payment review, Telegram Stars purchases, credit purchases, referrals, redeem codes, manager accounts and permission controls.

## Requirements
- Python 3.11
- Dependencies from `requirements.txt`

## Run locally
```bash
pip install -r requirements.txt
python bot.py
```

## Environment variables
Set these in your hosting dashboard:

| Variable | Required | Description |
|---|---|---|
| `BOT_TOKEN` | Yes | Token from Telegram BotFather |
| `ADMIN_ID` | Yes | Your numeric Telegram user ID |
| `NAGAD_NUMBER` | For Nagad payments | Nagad receiving number shown to buyers |

The SQLite database is created automatically as `store.db` in the app's working directory. On hosting, attach persistent storage if you need records to survive redeploys/restarts.

## Render
- Create a **Background Worker**.
- Build command: `pip install -r requirements.txt`
- Start command: `python bot.py`
- Add the environment variables above.
- For persistent order/file/user records, attach a persistent disk and configure the database path in the code before deployment.

## Main features
- Browse Files and My Purchases
- Upload file with cover photo, title, description and prices
- Manual Nagad payment using Transaction ID; Admin approves or rejects
- Telegram Stars checkout
- Credit balance and credit-based file purchase
- Referral rewards: referrer gets 10 credits and the new user gets 5 credits once
- Redeem codes with usage limits
- Admin can gift credits and create redeem codes
- Admin can add/remove managers and control manager permissions
- Channel promotion requests sent to Admin for review after 3 referrals

## Important payment note
Nagad payments are **manual**. The bot collects a Transaction ID and sends it to Admin for review; it does not automatically verify payments with Nagad. Telegram Stars payments use Telegram's payment flow. Test with a separate bot before public launch.
