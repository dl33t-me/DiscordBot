"""Send Discord webhook updates using an external JSON configuration."""

import argparse
import json
import re
import sys
from datetime import datetime
from http.client import HTTPException, HTTPSConnection
from pathlib import Path
from string import Formatter
from urllib.parse import urlencode


class DiscordDeliveryError(RuntimeError):
    """A delivery failure. Error messages omit the webhook URL."""


def _unique_channels(pairs):
    channels = {}
    for name, value in pairs:
        if name in channels:
            label = repr(name) if re.fullmatch(r"[A-Za-z0-9_-]+", name) else "(invalid alias)"
            raise ValueError(f"Duplicate channel name in discord.json: {label}")
        channels[name] = value
    return channels


def _load_channels():
    path = Path(__file__).resolve().with_name("discord.json")
    try:
        channels = json.loads(path.read_text(encoding="utf-8"), object_pairs_hook=_unique_channels)
    except OSError as exc:
        raise ValueError(f"Cannot read {path}: {exc.strerror}") from None
    except (UnicodeError, json.JSONDecodeError):
        raise ValueError(f"Invalid UTF-8 JSON in {path}") from None
    if not isinstance(channels, dict):
        raise ValueError("discord.json must map channel names to webhook URLs")
    return channels


def check_duplicate_channels():
    """Raise ValueError for duplicate channel names. No network access."""
    _load_channels()


def PostToDiscord(channel="", message="", thread_id="", imageurl="", usetime=False,
                  title="", color="", author="", description="", username="",
                  avatarurl="", thumburl=""):
    """Send one update, returning None on confirmed success."""
    if not re.fullmatch(r"[A-Za-z0-9_-]+", channel):
        raise ValueError("Provide a channel alias containing letters, digits, '_' or '-'.")
    channels = _load_channels()
    if channel not in channels:
        raise ValueError(f"Channel '{channel}' is missing from discord.json")
    url = channels[channel]
    match = re.fullmatch(
        r"https://(?:discord\.com|discordapp\.com)(/api/(?:v[0-9]+/)?webhooks/[0-9]+/[A-Za-z0-9._-]+)",
        url if isinstance(url, str) else "",
    )
    if not match:
        raise ValueError(f"Set '{channel}' in discord.json to a Discord webhook URL without query parameters.")

    query = {"wait": "true"}
    if thread_id != "" and thread_id is not None:
        if not re.fullmatch(r"[1-9][0-9]*", str(thread_id)):
            raise ValueError("thread_id must be a positive decimal Discord ID")
        query["thread_id"] = str(thread_id)

    embed = {}
    if title:
        embed["title"] = title
    if description:
        embed["description"] = description
    if author:
        embed["author"] = {"name": author}
    if imageurl:
        embed["image"] = {"url": imageurl}
    if thumburl:
        embed["thumbnail"] = {"url": thumburl}
    if color != "" and color is not None:
        if isinstance(color, str) and color.isascii() and color.isdecimal():
            color = int(color)
        if type(color) is not int or not 0 <= color <= 0xFFFFFF:
            raise ValueError("color must be a decimal RGB integer from 0 to 16777215")
        embed["color"] = color

    content = f"{datetime.now():%Y-%m-%d %H:%M:%S} {message}" if usetime else message
    if len(content) > 2000:
        raise ValueError("Message exceeds 2000 characters")
    if not content and not embed:
        raise ValueError("Provide message content or an embed")
    payload = {"allowed_mentions": {"parse": []}}
    if content:
        payload["content"] = content
    if embed:
        payload["embeds"] = [embed]
    if username:
        payload["username"] = username
    if avatarurl:
        payload["avatar_url"] = avatarurl

    connection = HTTPSConnection("discord.com", timeout=10)
    try:
        connection.request("POST", match[1] + "?" + urlencode(query),
                           body=json.dumps(payload).encode("utf-8"),
                           headers={"Content-Type": "application/json",
                                    "User-Agent": "discord-bot/1.0"})
        response = connection.getresponse()
        if response.status != 200:
            delay = response.getheader("Retry-After") if response.status == 429 else None
            hint = f" (retry after {delay} seconds)" if delay and re.fullmatch(r"[0-9.]+", delay) else ""
            raise DiscordDeliveryError(f"Discord returned HTTP {response.status}{hint}")
    except (OSError, HTTPException):
        raise DiscordDeliveryError("Discord connection failed. Delivery is unconfirmed.") from None
    finally:
        connection.close()


def send_update(channel=None, message=None, *, preset=None, **values):
    """Send literal text to a channel, or render a preset with a channel override."""
    if message is not None:
        if preset is not None or values:
            raise ValueError("Use either a literal message or a preset with template fields")
        if not isinstance(channel, str):
            raise ValueError("Provide a channel for the message")
        return PostToDiscord(channel, message)

    # Preserve the original single-argument preset calls.
    if preset is None:
        preset, channel = channel, None
    if not isinstance(preset, str) or not preset:
        raise ValueError("Provide a channel and message, or a preset name")
    path = Path(__file__).resolve().with_name("presets.json")
    try:
        presets = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeError, json.JSONDecodeError):
        raise ValueError(f"Cannot read valid JSON from {path}") from None
    if not isinstance(presets, dict) or preset not in presets:
        raise ValueError(f"Unknown Discord preset: {preset!r}")
    entry = presets[preset]
    if not isinstance(entry, dict) or not isinstance(entry.get("channel"), str):
        raise ValueError(f"Preset {preset!r} needs a channel")
    template = entry.get("message")
    if not isinstance(template, str) or not template:
        raise ValueError(f"Preset {preset!r} needs a message template")
    parts = []
    used = set()
    for literal, field, spec, conversion in Formatter().parse(template):
        parts.append(literal)
        if field is None:
            continue
        if not field.isidentifier() or spec or conversion:
            raise ValueError(f"Use simple named placeholders in preset {preset!r}")
        if field not in values:
            raise ValueError(f"Preset {preset!r} requires {field!r}")
        parts.append(str(values[field]))
        used.add(field)
    unused = values.keys() - used
    if unused:
        raise ValueError(f"Unexpected fields for preset {preset!r}: {', '.join(sorted(unused))}")
    return PostToDiscord(entry["channel"] if channel is None else channel, "".join(parts))


def main(argv=None):
    """Run a single PostToDiscord call from the command line."""
    parser = argparse.ArgumentParser(description="Send a message using discord.json.")
    parser.add_argument("--post", required=True, nargs=2, metavar=("CHANNEL", "MESSAGE"),
                        help="post MESSAGE to the configured CHANNEL alias")
    args = parser.parse_args(argv)
    try:
        PostToDiscord(*args.post)
    except (ValueError, DiscordDeliveryError) as exc:
        print(exc, file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
