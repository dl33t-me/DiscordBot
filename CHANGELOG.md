# Release notes

## 1.0.0 — Initial public release

- Send a message from Python with `send_update(channel, message)` or from the shell with `python3 DiscordBot.py --post CHANNEL MESSAGE`.
- Configure destination aliases in a private `discord.json`. Duplicate aliases stop delivery and can also be checked offline.
- Use named templates from `presets.json` for repeated updates, with optional destination overrides.
- Use `PostToDiscord(...)` for threads, timestamps, embeds, and webhook display overrides. Mention parsing is disabled.
- Delivery waits for Discord confirmation. Errors surface to the caller, and the helper avoids automatic retries after uncertain delivery.

### Migrating from an earlier script

Move webhook URLs into `discord.json` beside the module. Existing `PostToDiscord` calls can keep their argument order. Callers that need to keep running after notification failures should handle `DiscordDeliveryError` and configuration errors (`ValueError`).

### Verification

Run `python3 -m unittest -v` for the 12 offline tests. The README includes a live smoke test for a configured destination.
