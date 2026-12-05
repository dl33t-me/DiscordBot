# Discord Bot

Send a message to a Discord text channel from a Python program or a shell command. Each program supplies a channel alias and message. A local JSON file maps each alias to a Discord webhook URL.

## Installation

Clone or download this repository. Run the CLI with Python 3 from the repository directory. For use as a module, place `DiscordBot.py` on your Python import path, with `discord.json` beside it. Copy `presets.json` alongside the module if you use message templates. The helper uses only the Python standard library.

## Set up a destination

1. Open Discord on desktop or web. Select your server, then **Server Settings → Integrations → Webhooks**. Use an account with the **Manage Webhooks** permission for the destination channel.
2. Choose **Create Webhook** (or **New Webhook**), give it a display name, select the text channel that should receive messages, and save any changes. Click **Copy Webhook URL**. Repeat for each destination. [Discord webhook setup guide](https://support.discord.com/hc/en-us/articles/228383668-Intro-to-Webhooks)
3. For a new installation, copy `discord.example.json` to `discord.json` beside `DiscordBot.py`. On Linux or macOS, run `chmod 600 discord.json` as the account running the program. For an existing installation, edit the existing configuration.
4. Choose an alias for each destination and paste its entire copied webhook URL as the value. The URLs below are fictional. Anyone with a working webhook URL can post through it, so keep `discord.json` private. Git ignores this file.

```json
{
  "alerts": "https://discord.com/api/webhooks/123456789012345678/EXAMPLE_TOKEN_REPLACE_ME",
  "job-status": "https://discord.com/api/webhooks/234567890123456789/EXAMPLE_TOKEN_REPLACE_ME"
}
```

| JSON field | Accepted value |
| --- | --- |
| Key (name) | A local, case-sensitive alias containing one or more ASCII letters, digits, underscores, or hyphens. For example, `alerts`, `Job_2`, or `job-status`. Omit spaces and the Discord `#` prefix. Choose a unique key for each entry. |
| Value (channelURL) | The HTTPS **webhook URL** from step 2, including its numeric webhook ID and secret token. Paste the URL without a query string, fragment, or trailing slash. A channel link copied from Discord’s address bar points to the channel UI and cannot deliver messages. |

The alias belongs to your program. For example, `alerts` can point to a webhook in a Discord channel named `#operations`. The webhook settings determine where the message appears. The module reads the JSON on each send.

## Check for duplicate channel names

Every send checks the entire configuration for repeated aliases before contacting Discord. To run the same check offline, execute this beside `DiscordBot.py`:

```sh
python3 -c 'from DiscordBot import check_duplicate_channels; check_duplicate_channels()'
```

Success exits silently. A duplicate raises `ValueError` naming the alias, including when both entries have the same URL. Names are case-sensitive.

## Send from the command line

From the directory containing `DiscordBot.py`, run this once with your configured alias. It sends one real message. Check the channel selected in step 2 for the text.

```sh
python3 DiscordBot.py --post alerts "Webhook setup verified"
```

Use your channel alias from `discord.json` and quote a message containing spaces. The command exits with status 0 on confirmed delivery, 1 for configuration or delivery errors, and 2 for invalid command syntax. Run `python3 DiscordBot.py --help` for usage.

## Send from any Python program

```python
from DiscordBot import send_update

send_update("alerts", "Nightly backup finished")
send_update("alerts", preset="job_complete", job="nightly backup")
```

A direct message goes to the specified channel exactly as supplied, including literal braces. Direct calls need only the webhook configuration. For a templated call, an explicit channel overrides the preset destination.

## Preset updates

Edit `presets.json` beside the module to define each update once. Each entry has a channel alias and a message with optional named placeholders. A fixed message takes no arguments beyond the preset name. Use double braces for literal braces. Values are inserted as plain text. Missing or extra fields raise ValueError before delivery.

```python
from DiscordBot import send_update

send_update("job_complete", job="nightly backup")
send_update("service_alert", service="scheduler", status="offline")
```

## One-off updates

```python
from DiscordBot import PostToDiscord

PostToDiscord("job-status", "Backup complete", title="Nightly backup", color=0x2980B9)
```

Successful calls return None. Invalid input or missing configuration raises ValueError. HTTP and network failures raise DiscordDeliveryError. Calls request confirmation from Discord, use a 10-second socket timeout, and never automatically repeat a POST. After a network failure, delivery may already have occurred. A 429 error includes the retry delay when supplied in the Retry-After header.

Images, thumbnails, titles, authors, descriptions and color now form one embed. Mention parsing is disabled for automated updates. Run `python3 -m unittest -v` for offline checks.

## Release notes and license

[Release notes](CHANGELOG.md) · [GNU General Public License v3](LICENSE)
