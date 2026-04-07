import json
import math
import os
from pathlib import Path

import discord
from discord import app_commands
from discord.ext import commands

TOKEN = os.getenv("DISCORD_BOT_TOKEN")
DEV_USER_ID = 1283175775201132567
CONFIG_PATH = Path("cc_config.json")

DEFAULT_CONFIG = {
    "total_characters": 101259,
    "max_edition": 7,
    "drop_modes": {
        "Normal": 3,
        "Abundance": 4
    }
}


def load_config() -> dict:
    if not CONFIG_PATH.exists():
        save_config(DEFAULT_CONFIG)
        return DEFAULT_CONFIG.copy()

    with CONFIG_PATH.open("r", encoding="utf-8") as f:
        return json.load(f)


def save_config(data: dict) -> None:
    with CONFIG_PATH.open("w", encoding="utf-8") as f:
        json.dump(data, f, indent=2)


def triangular_sum(n: int) -> int:
    return n * (n + 1) // 2


def calculate_drop_odds(
    total_characters: int,
    max_edition: int,
    edition: int,
    cards_per_drop: int,
) -> tuple[float, float]:
    if total_characters <= 0:
        raise ValueError("total_characters must be greater than 0")
    if max_edition <= 0:
        raise ValueError("max_edition must be greater than 0")
    if cards_per_drop <= 0:
        raise ValueError("cards_per_drop must be greater than 0")
    if edition < 1 or edition > max_edition:
        raise ValueError(f"edition must be between 1 and {max_edition}")

    total_weight = triangular_sum(max_edition)
    probability = (cards_per_drop / total_characters) * (edition / total_weight)
    one_in_x = math.inf if probability == 0 else (1 / probability)
    return probability, one_in_x


intents = discord.Intents.default()
intents.message_content = True

bot = commands.Bot(command_prefix="!", intents=intents, help_command=None)


@bot.event
async def on_ready() -> None:
    try:
        await bot.tree.sync()
        print(f"Logged in as {bot.user} | Commands synced")
    except Exception as e:
        print(e)

@bot.event
async def on_message(message: discord.Message) -> None:
    if message.author.bot:
        return

    content = message.content.strip()
    if not content.lower().startswith("ccd "):
        return

    args = content[4:].strip()
    cfg = load_config()

    try:
        if "e:" not in args:
            await message.channel.send("Usage: ccd momo ayase e:4")
            return

        name_part, edition_part = args.rsplit("e:", 1)
        character = name_part.strip()
        edition = int(edition_part.strip())

        lines = [f"**{character} e{edition}**", ""]

        for mode_name, cards_per_drop in cfg["drop_modes"].items():
            _, one_in_x = calculate_drop_odds(
                total_characters=cfg["total_characters"],
                max_edition=cfg["max_edition"],
                edition=edition,
                cards_per_drop=cards_per_drop,
            )
            lines.append(f"{mode_name}: **1 in {one_in_x:,.0f}**")

        await message.channel.send("\n".join(lines))

    except ValueError:
        await message.channel.send("Usage: ccd momo ayase e:4")
    except Exception as e:
        await message.channel.send(f"Something went wrong: {e}")


@bot.tree.command(name="ccset", description="Developer only: update pool and edition settings")
@app_commands.describe(
    total="Total characters in the pool",
    editions="Highest available edition"
)
async def ccset(
    interaction: discord.Interaction,
    total: app_commands.Range[int, 1, 999999999] | None = None,
    editions: app_commands.Range[int, 1, 99] | None = None,
) -> None:
    if interaction.user.id != DEV_USER_ID:
        await interaction.response.send_message("You cannot use this command.", ephemeral=True)
        return

    cfg = load_config()

    if total is not None:
        cfg["total_characters"] = total
    if editions is not None:
        cfg["max_edition"] = editions

    save_config(cfg)

    await interaction.response.send_message(
        "Updated config:\n"
        f"- total_characters: `{cfg['total_characters']}`\n"
        f"- max_edition: `{cfg['max_edition']}`\n"
        f"- drop_modes: `{cfg['drop_modes']}`",
        ephemeral=True,
    )


@bot.tree.command(name="ccsetmode", description="Developer only: update a drop mode")
@app_commands.describe(
    name="Mode name, e.g. Abundance",
    cards="Cards per drop for that mode"
)
async def ccsetmode(
    interaction: discord.Interaction,
    name: str,
    cards: app_commands.Range[int, 1, 20]
) -> None:
    if interaction.user.id != DEV_USER_ID:
        await interaction.response.send_message("You cannot use this command.", ephemeral=True)
        return

    cfg = load_config()
    cfg.setdefault("drop_modes", {})[name] = cards
    save_config(cfg)

    await interaction.response.send_message(
        f"Set mode `{name}` to `{cards}` cards per drop.",
        ephemeral=True,
    )

@bot.tree.command(name="ccd", description="Calculate card drop odds")
@app_commands.describe(
    character="Character name, e.g. momo ayase",
    edition="Wanted edition, e.g. 4"
)
async def ccd_slash(
    interaction: discord.Interaction,
    character: str,
    edition: app_commands.Range[int, 1, 99]
) -> None:
    cfg = load_config()

    try:
        lines = [f"**{character} e{edition}**", ""]

        for mode_name, cards_per_drop in cfg["drop_modes"].items():
            _, one_in_x = calculate_drop_odds(
                total_characters=cfg["total_characters"],
                max_edition=cfg["max_edition"],
                edition=edition,
                cards_per_drop=cards_per_drop,
            )
            lines.append(f"{mode_name}: **1 in {one_in_x:,.0f}**")

        await interaction.response.send_message("\n".join(lines))

    except ValueError:
        await interaction.response.send_message(
            "Edition is invalid for the current max edition.",
            ephemeral=True
        )
    except Exception as e:
        await interaction.response.send_message(
            f"Something went wrong: {e}",
            ephemeral=True
        )
if __name__ == "__main__":
    if not TOKEN:
        raise RuntimeError("Set DISCORD_BOT_TOKEN as an environment variable.")

    bot.run(TOKEN)