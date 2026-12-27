# Nyxce 🔥

User-install Discord bot — install it to **your own account** and use it in
DMs, group DMs and any server, even servers the bot was never added to.
Slash commands only. Made by **nyxora_xd** 👑

## Commands (21)

| Command | What it does |
|---|---|
| `/roastuser user amount` | Reusable button only you can see (click again and again, ~15 min) → sends that many random roasts from `roasts.txt` (default 5, max 10) |
| `/hindi-roast user amount` | Same, but random Hinglish roasts from `hinglishroasts.txt` |
| `/troll message amount` | Reusable button only you can see (click again and again, ~15 min) → sends the message that many times (default 5, max 10) |
| `/semoji amount` | Reusable button only you can see (click again and again, ~15 min) → sends that many messages packed full of animated Pepe dance emojis (~76-80 per message) (default 5, max 10) |
| `/voice-troll amount` | Reusable button only you can see (click again and again, ~15 min) → sends the 36s Redmi loud sound as a real voice note that many times (default 5, max 10) |
| `/say text` | Nyxce says it. Nobody sees who ran the command |
| `/blame user` | Pings the user: "Your Raid Is Completed ✅" |
| `/promo amount` | Reusable button only you can see → sends the server promo text + invite link (locked — see below) |
| `/kiss user` `/hug user` `/slap user` | Fun actions |
| `/ship user1 user2` | Love compatibility % |
| `/8ball question` `/coinflip` `/dice sides` | Random fun |
| `/translate text to` | Translate to 12 languages |
| `/avatar user` `/ping` `/help` | Utility |
| `/blacklist user` `/unblacklist user` | Bot owner only |

## Setup

1. Go to https://discord.com/developers/applications → **New Application** → name it `Nyxce`.
2. **Bot** tab → **Reset Token** → copy the token.
3. **Installation** tab → enable **User Install** and **Guild Install**.
   Under Default Install Settings, add scope `applications.commands`
   (and `bot` for Guild Install). Save.
4. Copy `.env.example` to `.env` and put your token in `DISCORD_TOKEN=`.
   Optionally set `OWNER_ID=` to your Discord user ID
   (empty = application owner automatically).
5. Fill `roasts.txt` and `hinglishroasts.txt` — one roast per line.
6. Install and run:

```bash
pip install -r requirements.txt
python main.py
```

Python 3.10+ required. No privileged intents needed.
Slash commands can take a few minutes to appear after the first sync.
Share the **Install Link** from the Installation tab so anyone can
install Nyxce to their own account.

## Files

```text
main.py              all commands
config.py            settings loader + locked /promo block
config.ini           name, colour, status, amount limits
configmanager.bun    promo/credit integrity manifest
.env.example         copy to .env, add your token
roasts.txt           English roasts, one per line (you fill this)
hinglishroasts.txt   Hinglish roasts, one per line (you fill this)
data/blacklist.json  blacklisted user IDs (auto-created)
data/stats.json      usage counters (auto-created)
assets/pepe_dance.gif animated Pepe dance emoji (auto-uploaded as :11: on first start)
assets/voice-troll.ogg 36s voice-note sound (18s original looped twice)
Licence              MIT, credit nyxora_xd
```

## Promo lock ⚠️

The `/promo` text and the `nyxora_xd` credit are locked in `config.py`
and verified against `configmanager.bun` on every startup.
If anyone edits/removes the promo or credit, Nyxce enters
**self-destruct mode**: it wipes `data/*.json` and refuses to start.
Do not touch that block.

## Notes

- `/say` and `/troll` never ping `@everyone`/`@here` (mentions are stripped).
- Roast/troll amount is capped at 10 with a cooldown, so Discord
  rate limits do not kill the bot.
- Blacklisted users cannot use any command.

Made by **nyxora_xd** 👑
