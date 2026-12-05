import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from DiscordBot import DiscordDeliveryError, PostToDiscord, check_duplicate_channels, main, send_update


class DeliveryTests(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.path = Path(temp.name, "discord.json")
        self.path.write_text(json.dumps({"alerts":
                             "https://discordapp.com/api/webhooks/123/test-only"}))
        module = patch("DiscordBot.__file__", str(self.path.with_name("DiscordBot.py")))
        module.start()
        self.addCleanup(module.stop)
        network = patch("DiscordBot.HTTPSConnection")
        self.factory = network.start()
        self.addCleanup(network.stop)
        self.conn = self.factory.return_value
        self.response = self.conn.getresponse.return_value
        self.response.status = 200

    def test_existing_positional_call(self):
        result = PostToDiscord("alerts", "hello", 123, "image", True, "title",
                               0, "author", "description", "sender", "avatar", "thumb")
        self.assertIsNone(result)
        self.factory.assert_called_once_with("discord.com", timeout=10)
        args, kwargs = self.conn.request.call_args
        self.assertEqual(args, ("POST", "/api/webhooks/123/test-only?wait=true&thread_id=123"))
        payload = json.loads(kwargs["body"])
        self.assertTrue(payload["content"].endswith(" hello"))
        self.assertEqual(payload["username"], "sender")
        self.assertEqual(payload["embeds"], [{"image": {"url": "image"}, "color": 0,
                         "author": {"name": "author"}, "description": "description",
                         "thumbnail": {"url": "thumb"}, "title": "title"}])
        self.assertEqual(payload["allowed_mentions"], {"parse": []})

    def test_invalid_input_never_sends(self):
        for args in ({}, {"channel": "missing"}, {"channel": "alerts"},
                     {"channel": "alerts", "message": "x" * 2001},
                     {"channel": "alerts", "thread_id": "?bad"}):
            with self.subTest(args=list(args)), self.assertRaises(ValueError):
                PostToDiscord(**args)
        self.factory.assert_not_called()

    def test_rate_limit(self):
        self.response.status = 429
        self.response.getheader.return_value = "1.5"
        with self.assertRaisesRegex(DiscordDeliveryError, "429.*1.5 seconds"):
            PostToDiscord("alerts", "update")
        self.conn.request.assert_called_once()
        self.conn.close.assert_called_once()

    def test_uncertain_delivery_is_not_retried(self):
        self.conn.getresponse.side_effect = TimeoutError("test-only")
        with self.assertRaisesRegex(DiscordDeliveryError, "unconfirmed") as caught:
            PostToDiscord("alerts", "update")
        self.assertNotIn("test-only", str(caught.exception))
        self.conn.request.assert_called_once()
        self.conn.close.assert_called_once()

    def test_config_errors_prevent_delivery(self):
        for contents in (None, "{", "[]", '{"alerts": 1}', '{"alerts": "secret"}'):
            with self.subTest(contents=contents):
                if contents is None:
                    self.path.unlink()
                else:
                    self.path.write_text(contents)
                with self.assertRaisesRegex(ValueError, "discord.json") as caught:
                    PostToDiscord("alerts", "hello")
                self.assertNotIn("secret", str(caught.exception))
        self.factory.assert_not_called()

    def test_shipped_preset_through_transport(self):
        presets = Path(__file__).with_name("presets.json").read_bytes()
        self.path.with_name("presets.json").write_bytes(presets)
        self.path.write_text(json.dumps({"job-status": "https://discord.com/api/webhooks/123/test-only"}))
        send_update("job_complete", job="bracket{v2}.gcode")
        payload = json.loads(self.conn.request.call_args[1]["body"])
        self.assertEqual(payload["content"], "Job complete: bracket{v2}.gcode")

    def test_invalid_preset_calls_never_send(self):
        self.path.with_name("presets.json").write_text(json.dumps({
            "ready": {"channel": "alerts", "message": "Ready"},
            "state": {"channel": "alerts", "message": "{state}"},
        }))
        for name, fields in (("missing", {}), ("state", {}), ("ready", {"typo": 1})):
            with self.subTest(name=name), self.assertRaises(ValueError):
                send_update(name, **fields)
        self.factory.assert_not_called()
        send_update("ready")
        self.conn.request.assert_called_once()

    def test_direct_call_needs_no_presets(self):
        send_update(channel="alerts", message="Custom {text} from caller")
        self.assertEqual(json.loads(self.conn.request.call_args[1]["body"])["content"],
                         "Custom {text} from caller")

    def test_preset_destination_override(self):
        self.path.with_name("presets.json").write_bytes(Path(__file__).with_name("presets.json").read_bytes())
        send_update("alerts", preset="job_complete", job="job")
        self.assertEqual(json.loads(self.conn.request.call_args[1]["body"])["content"],
                         "Job complete: job")

    def test_duplicate_alias_blocks_check_and_unrelated_send(self):
        self.path.write_text('{"other":"first-secret","alerts":"unused","other":"second-secret"}')
        for operation in (check_duplicate_channels, lambda: send_update("alerts", "hello")):
            with self.assertRaisesRegex(ValueError, "Duplicate channel name.*'other'") as caught:
                operation()
            self.assertNotIn("secret", str(caught.exception))
        self.factory.assert_not_called()

    def test_unique_case_sensitive_aliases_pass_offline(self):
        self.path.write_text('{"alerts":"same","Alerts":"same"}')
        self.assertIsNone(check_duplicate_channels())
        self.factory.assert_not_called()

    def test_command_switch_posts_one_literal_message(self):
        self.assertEqual(main(["--post", "alerts", "hello {world}"]), 0)
        self.conn.request.assert_called_once()
        self.assertEqual(json.loads(self.conn.request.call_args[1]["body"])["content"],
                         "hello {world}")
