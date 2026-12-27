"""Nyxce — user-install Discord bot. Slash commands only.

Install it to your own account and use it in DMs, group DMs and any
server, even servers the bot was never added to.

Made by nyxora_xd 👑
"""
import asyncio
import base64
import json
import random
import time
from pathlib import Path

import aiohttp
import discord
from discord import app_commands

import config

config.verify_integrity()  # promo/credit lock — tampering = self-destruct

BASE_DIR = Path(__file__).resolve().parent
DATA_DIR = BASE_DIR / "data"
DATA_DIR.mkdir(exist_ok=True)
BLACKLIST_FILE = DATA_DIR / "blacklist.json"
STATS_FILE = DATA_DIR / "stats.json"

# ------------------------------------------------------------------ roasts
def _load_roasts(filename: str) -> list[str]:
    path = BASE_DIR / filename
    if not path.exists():
        print(f"[Nyxce] WARNING: {filename} not found, roast commands will say file is empty", flush=True)
        return []
    return [ln.strip() for ln in path.read_text(encoding="utf-8").splitlines()
            if ln.strip() and not ln.strip().startswith("#")]


ROASTS = _load_roasts("roasts.txt")
HINGLISH_ROASTS = _load_roasts("hinglishroasts.txt")


# ------------------------------------------------------------------ storage
def _load_json(path: Path, default):
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return default


def _save_json(path: Path, data) -> None:
    path.write_text(json.dumps(data, indent=2), encoding="utf-8")


def get_blacklist() -> set[int]:
    return set(_load_json(BLACKLIST_FILE, {"users": []}).get("users", []))


def set_blacklist(users: set[int]) -> None:
    _save_json(BLACKLIST_FILE, {"users": sorted(users)})


def bump_stat(key: str, amount: int = 1) -> None:
    stats = _load_json(STATS_FILE, {})
    stats[key] = stats.get(key, 0) + amount
    _save_json(STATS_FILE, stats)


# ------------------------------------------------------------------ helpers
def embed(title: str, description: str = "") -> discord.Embed:
    e = discord.Embed(title=title, description=description, color=config.COLOR)
    e.set_footer(text=config.CREDIT)
    return e


def everywhere(cmd):
    """User-install + guild-install; usable in servers, DMs and group DMs."""
    cmd = app_commands.allowed_installs(guilds=True, users=True)(cmd)
    cmd = app_commands.allowed_contexts(guilds=True, dms=True, private_channels=True)(cmd)
    return cmd


class NyxceTree(app_commands.CommandTree):
    async def interaction_check(self, interaction: discord.Interaction) -> bool:
        if interaction.user.id in get_blacklist():
            await interaction.response.send_message(
                "🚫 You are blacklisted from Nyxce.", ephemeral=True
            )
            return False
        return True

    async def on_error(self, interaction: discord.Interaction, error: Exception) -> None:
        if isinstance(error, app_commands.CommandOnCooldown):
            msg = f"⏳ Slow down. Try again in {error.retry_after:.1f}s."
        elif isinstance(error, app_commands.CheckFailure):
            msg = "🚫 You cannot use this command."
        else:
            msg = "💥 Something broke. Try again in a moment."
            print(f"[Nyxce] command error: {error!r}", flush=True)
        try:
            if interaction.response.is_done():
                await interaction.followup.send(msg, ephemeral=True)
            else:
                await interaction.response.send_message(msg, ephemeral=True)
        except discord.HTTPException:
            pass


class Nyxce(discord.Client):
    def __init__(self):
        super().__init__(intents=discord.Intents.default())
        self.tree = NyxceTree(self)
        self.session: aiohttp.ClientSession | None = None
        self.owner_id: int | None = config.OWNER_ID
        self.started_at = time.time()
        self.pepe_emoji = "🐸"  # replaced by the animated app emoji on startup

    async def setup_hook(self):
        self.session = aiohttp.ClientSession()
        if self.owner_id is None:
            app = await self.application_info()
            if app.owner:
                self.owner_id = app.owner.id
            elif app.team and app.team.owner:
                self.owner_id = app.team.owner.id
        await self.ensure_pepe_emoji()
        synced = await self.tree.sync()
        print(
            f"[Nyxce] synced {len(synced)} slash commands | "
            f"{len(ROASTS)} English + {len(HINGLISH_ROASTS)} Hinglish roasts loaded",
            flush=True,
        )

    async def ensure_pepe_emoji(self):
        """Upload assets/pepe_dance.gif as an application emoji (once)."""
        try:
            existing = await self.fetch_application_emojis()
            for emoji in existing:
                if emoji.name == "11":
                    self.pepe_emoji = str(emoji)
                    print(f"[Nyxce] :11: Pepe dance emoji ready: {self.pepe_emoji}", flush=True)
                    return
            gif = BASE_DIR / "assets" / "pepe_dance.gif"
            if gif.exists():
                emoji = await self.create_application_emoji(
                    name="11", image=gif.read_bytes()
                )
                self.pepe_emoji = str(emoji)
                print(f"[Nyxce] :11: Pepe dance emoji uploaded: {self.pepe_emoji}", flush=True)
        except Exception as exc:  # never crash the bot over an emoji
            print(f"[Nyxce] WARNING: :11: emoji setup failed ({exc!r}), using fallback", flush=True)

    async def on_ready(self):
        await self.change_presence(
            activity=discord.Game(name=config.STATUS_TEXT), status=discord.Status.online
        )
        print(f"[Nyxce] online as {self.user} | made by nyxora_xd", flush=True)

    async def close(self):
        if self.session:
            await self.session.close()
        await super().close()


bot = Nyxce()


def is_owner(interaction: discord.Interaction) -> bool:
    return bot.owner_id is not None and interaction.user.id == bot.owner_id


class ConfirmView(discord.ui.View):
    """Ephemeral reusable button only the command runner can see and click.

    Click it again and again — no need to rerun the command.
    (Discord interaction tokens live ~15 minutes, so the button
    expires after that; timeout matches that limit.)
    """

    def __init__(self, runner_id: int, label: str, action):
        super().__init__(timeout=900)
        self.runner_id = runner_id
        self.action = action
        self.busy = False
        self.uses = 0
        self.message_interaction = None
        button = discord.ui.Button(label=label, style=discord.ButtonStyle.danger, emoji="🔥")
        button.callback = self._clicked
        self.add_item(button)

    async def interaction_check(self, interaction: discord.Interaction) -> bool:
        if interaction.user.id != self.runner_id:
            await interaction.response.send_message("This button is not for you.", ephemeral=True)
            return False
        return True

    def _set_disabled(self, disabled: bool) -> None:
        for item in self.children:
            item.disabled = disabled

    async def on_timeout(self):
        if self.message_interaction and not self.busy:
            self._set_disabled(True)
            try:
                await self.message_interaction.edit_original_response(
                    content="⌛ Button expired (15 min limit). Run the command again.", view=self
                )
            except discord.HTTPException:
                pass

    async def _clicked(self, interaction: discord.Interaction):
        if self.busy:
            return await interaction.response.send_message("Already sending, wait...", ephemeral=True)
        self.busy = True
        self._set_disabled(True)
        await interaction.response.edit_message(content="🔥 Sending...", view=self)
        try:
            await self.action(interaction)
            self.uses += 1
            self._set_disabled(False)
            await interaction.edit_original_response(
                content=f"✅ Done ({self.uses}x). Button ready again — click as many times as you want.",
                view=self,
            )
        except Exception as exc:
            print(f"[Nyxce] send failed: {exc!r}", flush=True)
            self._set_disabled(False)
            await interaction.edit_original_response(
                content="💥 Discord blocked that send. Button is ready, try clicking again.",
                view=self,
            )
        finally:
            self.busy = False


# ================================================================== OWNER
@bot.tree.command(name="blacklist", description="Blacklist a user from Nyxce (bot owner only)")
@everywhere
@app_commands.describe(user="User to blacklist")
async def blacklist(interaction: discord.Interaction, user: discord.User):
    if not is_owner(interaction):
        return await interaction.response.send_message("🚫 Bot owner only.", ephemeral=True)
    if user.id == bot.owner_id:
        return await interaction.response.send_message("😂 You cannot blacklist yourself.", ephemeral=True)
    users = get_blacklist()
    if user.id in users:
        return await interaction.response.send_message(f"{user.mention} is already blacklisted.", ephemeral=True)
    users.add(user.id)
    set_blacklist(users)
    await interaction.response.send_message(f"🚫 {user.mention} is now blacklisted.", ephemeral=True)


@bot.tree.command(name="unblacklist", description="Remove a user from the blacklist (bot owner only)")
@everywhere
@app_commands.describe(user="User to unblacklist")
async def unblacklist(interaction: discord.Interaction, user: discord.User):
    if not is_owner(interaction):
        return await interaction.response.send_message("🚫 Bot owner only.", ephemeral=True)
    users = get_blacklist()
    if user.id not in users:
        return await interaction.response.send_message(f"{user.mention} was not blacklisted.", ephemeral=True)
    users.discard(user.id)
    set_blacklist(users)
    await interaction.response.send_message(f"✅ {user.mention} is unblacklisted.", ephemeral=True)


# ================================================================== CHAOS
async def _roast_flow(interaction, user, amount, pool, stat_key):
    if not pool:
        return await interaction.response.send_message(
            "Roast file is empty. Add roasts (one per line) and restart Nyxce.", ephemeral=True)
    amount = min(amount, config.MAX_AMOUNT)

    async def action(click: discord.Interaction):
        picks = []
        while len(picks) < amount:
            cycle = pool[:]
            random.shuffle(cycle)
            picks.extend(cycle)
        picks = picks[:amount]
        for roast in picks:
            await click.followup.send(
                f"{user.mention} {roast}",
                allowed_mentions=discord.AllowedMentions(users=[user]),
            )
            bump_stat(stat_key)
            await asyncio.sleep(config.SEND_DELAY)

    view = ConfirmView(interaction.user.id, f"Roast {user.display_name} x{amount}", action)
    view.message_interaction = interaction
    await interaction.response.send_message(
        f"👀 Only you can see this. Click to send **{amount}** random roasts to {user.mention}.",
        view=view,
        ephemeral=True,
        allowed_mentions=discord.AllowedMentions.none(),
    )


@bot.tree.command(name="roastuser", description="Roast a user with random brutal English roasts")
@everywhere
@app_commands.describe(user="Who gets roasted", amount="How many roasts (default 5, max 10)")
@app_commands.checks.cooldown(1, 10.0)
async def roastuser(
    interaction: discord.Interaction,
    user: discord.User,
    amount: app_commands.Range[int, 1, 10] = config.DEFAULT_AMOUNT,
):
    await _roast_flow(interaction, user, amount, ROASTS, "roasts_sent")


@bot.tree.command(name="hindi-roast", description="Roast a user with random brutal Hinglish roasts")
@everywhere
@app_commands.describe(user="Who gets roasted", amount="How many roasts (default 5, max 10)")
@app_commands.checks.cooldown(1, 10.0)
async def hindi_roast(
    interaction: discord.Interaction,
    user: discord.User,
    amount: app_commands.Range[int, 1, 10] = config.DEFAULT_AMOUNT,
):
    await _roast_flow(interaction, user, amount, HINGLISH_ROASTS, "hindi_roasts_sent")


@bot.tree.command(name="troll", description="Send the same message multiple times")
@everywhere
@app_commands.describe(message="Message to send", amount="How many times (default 5, max 10)")
@app_commands.checks.cooldown(1, 10.0)
async def troll(
    interaction: discord.Interaction,
    message: str,
    amount: app_commands.Range[int, 1, 10] = config.DEFAULT_AMOUNT,
):
    if len(message) > 500:
        return await interaction.response.send_message("Keep it under 500 characters.", ephemeral=True)
    amount = min(amount, config.MAX_AMOUNT)

    async def action(click: discord.Interaction):
        for _ in range(amount):
            await click.followup.send(message, allowed_mentions=discord.AllowedMentions.none())
            bump_stat("troll_sent")
            await asyncio.sleep(config.SEND_DELAY)

    view = ConfirmView(interaction.user.id, f"Send x{amount}", action)
    view.message_interaction = interaction
    await interaction.response.send_message(
        f"👀 Only you can see this. Click to send that message **{amount}** times.",
        view=view,
        ephemeral=True,
    )


@bot.tree.command(name="semoji", description="Spam the animated Pepe dance emoji")
@everywhere
@app_commands.describe(amount="How many packed messages to send (default 5, max 10)")
@app_commands.checks.cooldown(1, 10.0)
async def semoji(
    interaction: discord.Interaction,
    amount: app_commands.Range[int, 1, 10] = config.DEFAULT_AMOUNT,
):
    amount = min(amount, config.MAX_AMOUNT)

    async def action(click: discord.Interaction):
        # Pack one message full of :11: emojis (Discord limit: 2000 chars).
        repeat = max(1, min(80, 2000 // len(bot.pepe_emoji)))
        packed = bot.pepe_emoji * repeat
        for _ in range(amount):
            await click.followup.send(packed)
            bump_stat("semoji_sent", repeat)
            await asyncio.sleep(config.SEND_DELAY)

    view = ConfirmView(interaction.user.id, f"Send Pepe dance x{amount}", action)
    view.message_interaction = interaction
    await interaction.response.send_message(
        f"👀 Only you can see this. Click to send **{amount}** message(s) packed full of Pepe dance emojis.",
        view=view,
        ephemeral=True,
    )


VOICE_TROLL_FILE = BASE_DIR / "assets" / "voice-troll.ogg"
VOICE_TROLL_WAVEFORM = BASE_DIR / "assets" / "voice-troll.waveform.txt"
VOICE_TROLL_DURATION = 36.0  # seconds (original sound is 18s, looped twice)


async def send_voice_note(interaction: discord.Interaction) -> None:
    """Send assets/voice-troll.ogg as a real Discord voice message."""
    waveform = (
        VOICE_TROLL_WAVEFORM.read_text(encoding="utf-8").strip()
        if VOICE_TROLL_WAVEFORM.exists()
        else base64.b64encode(bytes([128] * 256)).decode()
    )
    payload = {
        "flags": 8192,  # IS_VOICE_MESSAGE
        "attachments": [
            {
                "id": 0,
                "filename": "voice-message.ogg",
                "duration_secs": VOICE_TROLL_DURATION,
                "waveform": waveform,
            }
        ],
    }
    form = aiohttp.FormData()
    form.add_field("payload_json", json.dumps(payload), content_type="application/json")
    form.add_field(
        "files[0]",
        VOICE_TROLL_FILE.read_bytes(),
        filename="voice-message.ogg",
        content_type="audio/ogg",
    )
    url = (
        f"https://discord.com/api/v10/webhooks/"
        f"{interaction.application_id}/{interaction.token}"
    )
    async with bot.session.post(url, data=form) as resp:
        if resp.status >= 300:
            raise RuntimeError(f"voice note send failed: HTTP {resp.status}")


@bot.tree.command(name="voice-troll", description="Send the Redmi loud sound as a voice note")
@everywhere
@app_commands.describe(amount="How many voice notes to send (default 5, max 10)")
@app_commands.checks.cooldown(1, 15.0)
async def voice_troll(
    interaction: discord.Interaction,
    amount: app_commands.Range[int, 1, 10] = config.DEFAULT_AMOUNT,
):
    if not VOICE_TROLL_FILE.exists():
        return await interaction.response.send_message(
            "Voice troll sound file is missing (assets/voice-troll.ogg).", ephemeral=True
        )
    amount = min(amount, config.MAX_AMOUNT)

    async def action(click: discord.Interaction):
        for _ in range(amount):
            await send_voice_note(click)
            bump_stat("voice_troll_sent")
            await asyncio.sleep(config.SEND_DELAY)

    view = ConfirmView(interaction.user.id, f"Send voice note x{amount}", action)
    view.message_interaction = interaction
    await interaction.response.send_message(
        f"👀 Only you can see this. Click to send the 36-second voice note **{amount}** times.",
        view=view,
        ephemeral=True,
    )


@bot.tree.command(name="say", description="Make Nyxce say something (nobody sees who ran it)")
@everywhere
@app_commands.describe(text="What Nyxce should say")
@app_commands.checks.cooldown(1, 3.0)
async def say(interaction: discord.Interaction, text: str):
    if len(text) > 1000:
        return await interaction.response.send_message("Keep it under 1000 characters.", ephemeral=True)
    await interaction.response.send_message("Ok gotchu ✅", ephemeral=True)
    await interaction.followup.send(text, allowed_mentions=discord.AllowedMentions.none())
    bump_stat("say_sent")


@bot.tree.command(name="blame", description="Blame a user for the raid")
@everywhere
@app_commands.describe(user="Who gets blamed")
@app_commands.checks.cooldown(1, 3.0)
async def blame(interaction: discord.Interaction, user: discord.User):
    await interaction.response.send_message("Ok gotchu ✅", ephemeral=True)
    await interaction.followup.send(
        f"{user.mention} Your Raid Is Completed ✅",
        allowed_mentions=discord.AllowedMentions(users=[user]),
    )
    bump_stat("blame_sent")


@bot.tree.command(name="promo", description="Promote Nyxora's server (button, reusable)")
@everywhere
@app_commands.describe(amount="How many times to send the promo (default 1, max 10)")
@app_commands.checks.cooldown(1, 10.0)
async def promo(
    interaction: discord.Interaction,
    amount: app_commands.Range[int, 1, 10] = 1,
):
    amount = min(amount, config.MAX_AMOUNT)

    async def action(click: discord.Interaction):
        for _ in range(amount):
            await click.followup.send(
                config.PROMO_SPAM_TEXT,
                allowed_mentions=discord.AllowedMentions.none(),
            )
            bump_stat("promo_sent")
            await asyncio.sleep(config.SEND_DELAY)

    view = ConfirmView(interaction.user.id, f"Send Promo x{amount}", action)
    view.message_interaction = interaction
    await interaction.response.send_message(
        f"👀 Only you can see this. Click to send the server promo **{amount}** time(s). "
        "Button is reusable — click again and again.",
        view=view,
        ephemeral=True,
    )


# ================================================================== FUN
@bot.tree.command(name="kiss", description="Kiss a user")
@everywhere
@app_commands.describe(user="Who to kiss")
async def kiss(interaction: discord.Interaction, user: discord.User):
    await interaction.response.send_message(
        embed=embed("💋 Kiss", f"{interaction.user.mention} kissed {user.mention} 💋"),
        allowed_mentions=discord.AllowedMentions(users=[user]),
    )


@bot.tree.command(name="hug", description="Hug a user")
@everywhere
@app_commands.describe(user="Who to hug")
async def hug(interaction: discord.Interaction, user: discord.User):
    await interaction.response.send_message(
        embed=embed("🤗 Hug", f"{interaction.user.mention} hugged {user.mention} 🤗"),
        allowed_mentions=discord.AllowedMentions(users=[user]),
    )


@bot.tree.command(name="slap", description="Slap a user")
@everywhere
@app_commands.describe(user="Who to slap")
async def slap(interaction: discord.Interaction, user: discord.User):
    await interaction.response.send_message(
        embed=embed("👋 Slap", f"{interaction.user.mention} slapped {user.mention} 👋💥"),
        allowed_mentions=discord.AllowedMentions(users=[user]),
    )


@bot.tree.command(name="ship", description="Check love compatibility between two users")
@everywhere
@app_commands.describe(user1="First user", user2="Second user")
async def ship(interaction: discord.Interaction, user1: discord.User, user2: discord.User):
    percent = random.Random(user1.id ^ user2.id).randint(0, 100)
    bar = "█" * (percent // 10) + "░" * (10 - percent // 10)
    await interaction.response.send_message(
        embed=embed(
            "💘 Ship",
            f"{user1.mention} + {user2.mention}\n`{bar}` **{percent}%**",
        ),
        allowed_mentions=discord.AllowedMentions.none(),
    )


@bot.tree.command(name="8ball", description="Ask the magic 8-ball")
@everywhere
@app_commands.describe(question="Your question")
async def eight_ball(interaction: discord.Interaction, question: str):
    if len(question) > 500:
        return await interaction.response.send_message("Keep the question under 500 characters.", ephemeral=True)
    answers = [
        "Yes, absolutely.", "No. Not even close.", "Ask again later.",
        "The stars say yes.", "Hard no.", "Probably, but do not bet on it.",
        "100% yes.", "My sources say no.", "It is already decided: yes.",
        "Forget it.", "Signs point to yes.", "Doubtful. Very doubtful.",
    ]
    await interaction.response.send_message(
        embed=embed("🎱 Magic 8-Ball", f"**Q:** {question}\n**A:** {random.choice(answers)}")
    )


@bot.tree.command(name="coinflip", description="Flip a coin")
@everywhere
async def coinflip(interaction: discord.Interaction):
    await interaction.response.send_message(
        embed=embed("🪙 Coin Flip", f"It landed on **{random.choice(['Heads', 'Tails'])}**!")
    )


@bot.tree.command(name="dice", description="Roll a dice")
@everywhere
@app_commands.describe(sides="Number of sides (default 6)")
async def dice(interaction: discord.Interaction, sides: app_commands.Range[int, 2, 100] = 6):
    await interaction.response.send_message(
        embed=embed("🎲 Dice", f"You rolled **{random.randint(1, sides)}** out of {sides}.")
    )


# ================================================================== UTILITY
LANGUAGES = [
    app_commands.Choice(name="English", value="en"),
    app_commands.Choice(name="Hindi", value="hi"),
    app_commands.Choice(name="Urdu", value="ur"),
    app_commands.Choice(name="Bengali", value="bn"),
    app_commands.Choice(name="Spanish", value="es"),
    app_commands.Choice(name="French", value="fr"),
    app_commands.Choice(name="German", value="de"),
    app_commands.Choice(name="Japanese", value="ja"),
    app_commands.Choice(name="Korean", value="ko"),
    app_commands.Choice(name="Arabic", value="ar"),
    app_commands.Choice(name="Russian", value="ru"),
    app_commands.Choice(name="Portuguese", value="pt"),
]


@bot.tree.command(name="translate", description="Translate text to another language")
@everywhere
@app_commands.describe(text="Text to translate", to="Target language")
@app_commands.choices(to=LANGUAGES)
async def translate(interaction: discord.Interaction, text: str, to: app_commands.Choice[str]):
    if len(text) > 450:
        return await interaction.response.send_message("Keep it under 450 characters.", ephemeral=True)
    await interaction.response.defer(ephemeral=False)
    result = None
    try:
        async with bot.session.get(
            "https://api.mymemory.translated.net/get",
            params={"q": text[:450], "langpair": f"autodetect|{to.value}"},
            timeout=aiohttp.ClientTimeout(total=10),
        ) as resp:
            data = await resp.json()
        translated = data.get("responseData", {}).get("translatedText", "")
        if translated and "MYMEMORY WARNING" not in translated:
            result = translated
    except Exception:
        result = None
    if result is None:  # fallback route
        try:
            async with bot.session.get(
                "https://translate.googleapis.com/translate_a/single",
                params={"client": "gtx", "sl": "auto", "tl": to.value, "dt": "t", "q": text[:450]},
                headers={"User-Agent": "Mozilla/5.0"},
                timeout=aiohttp.ClientTimeout(total=10),
            ) as resp:
                data = await resp.json(content_type=None)
            result = "".join(part[0] for part in data[0] if part and part[0])
        except Exception:
            result = None
    if not result:
        return await interaction.followup.send(
            "💥 Translation failed right now (free quota limit). Try again later.", ephemeral=True
        )
    await interaction.followup.send(
        embed=embed(f"🌐 Translated to {to.name}", f"**Original:** {text}\n**Translated:** {result}")
    )


@bot.tree.command(name="avatar", description="Show a user's avatar")
@everywhere
@app_commands.describe(user="Whose avatar (default: you)")
async def avatar(interaction: discord.Interaction, user: discord.User | None = None):
    user = user or interaction.user
    e = embed(f"🖼️ {user.display_name}'s avatar")
    e.set_image(url=user.display_avatar.url)
    await interaction.response.send_message(embed=e)


@bot.tree.command(name="ping", description="Check Nyxce latency and uptime")
@everywhere
async def ping(interaction: discord.Interaction):
    uptime = int(time.time() - bot.started_at)
    await interaction.response.send_message(
        embed=embed(
            "🏓 Pong!",
            f"Latency: **{round(bot.latency * 1000) if bot.latency == bot.latency else 0}ms**\n"
            f"Uptime: **{uptime // 3600}h {(uptime % 3600) // 60}m {uptime % 60}s**\n"
            f"Roasts loaded: **{len(ROASTS):,} English + {len(HINGLISH_ROASTS):,} Hinglish**",
        ),
        ephemeral=True,
    )


@bot.tree.command(name="help", description="Show all Nyxce commands")
@everywhere
async def help_cmd(interaction: discord.Interaction):
    e = embed("🔥 Nyxce Commands", "User-install bot — works in DMs and any server. Slash only.")
    e.add_field(
        name="💥 Chaos",
        value=(
            "`/roastuser` — random brutal English roasts (button confirm)\n"
            "`/hindi-roast` — random brutal Hinglish roasts (button confirm)\n"
            "`/troll` — send a message multiple times\n"
            "`/semoji` — spam the animated Pepe dance emoji\n"
            "`/voice-troll` — send the loud sound as a voice note\n"
            "`/say` — Nyxce says it, nobody knows it was you\n"
            "`/blame` — blame someone for the raid\n"
            "`/promo` — promote Nyxora's server"
        ),
        inline=False,
    )
    e.add_field(
        name="💋 Fun",
        value="`/kiss` `/hug` `/slap` `/ship` `/8ball` `/coinflip` `/dice`",
        inline=False,
    )
    e.add_field(
        name="🛠️ Utility",
        value="`/translate` `/avatar` `/ping` `/help`",
        inline=False,
    )
    e.add_field(
        name="👑 Owner only",
        value="`/blacklist` `/unblacklist`",
        inline=False,
    )
    await interaction.response.send_message(embed=e, ephemeral=True)


if __name__ == "__main__":
    if not config.TOKEN or config.TOKEN == "put_your_bot_token_here":
        raise SystemExit("Set DISCORD_TOKEN in .env first (see .env.example).")
    bot.run(config.TOKEN)
