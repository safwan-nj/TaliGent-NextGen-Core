#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Tests for the WhatsApp connector access policy and manager commands (no real account)."""
import asyncio
import tempfile
import unittest
from pathlib import Path

from connectors.whatsapp.whatsapp_connector import WhatsAppConnector
from connectors.whatsapp.whatsapp_manager import WhatsAppManager

ME = {"id": "966500000001:7@s.whatsapp.net", "phone": "966500000001"}


def evt(**kw):
    base = {"id": "M1", "chat": "966511111111@s.whatsapp.net", "sender": "966511111111@s.whatsapp.net",
            "sender_pn": "", "from_me": False, "is_group": False, "text": "hi"}
    base.update(kw)
    return base


class PolicyTests(unittest.TestCase):
    def conn(self, **cfg):
        c = WhatsAppConnector({"mode": "bot", "allowed_users": ["+966511111111"], **cfg}, auth_dir=Path(tempfile.mkdtemp()))
        c.me = ME
        return c

    def test_bot_accepts_allowed(self):
        self.assertIsNone(self.conn().evaluate_message(evt()))

    def test_bot_rejects_other_number(self):
        self.assertEqual(self.conn().evaluate_message(evt(chat="201000000000@s.whatsapp.net", sender="201000000000@s.whatsapp.net")), "not_allowed")

    def test_rejects_group(self):
        self.assertEqual(self.conn().evaluate_message(evt(chat="123@g.us", is_group=True)), "group")

    def test_lid_sender_uses_sender_pn(self):
        c = self.conn()
        self.assertEqual(c.evaluate_message(evt(chat="999@lid", sender="999@lid")), "unknown_sender")
        self.assertIsNone(c.evaluate_message(evt(chat="999@lid", sender="999@lid", sender_pn="966511111111@s.whatsapp.net")))

    def test_bot_without_allowlist_rejects(self):
        self.assertEqual(self.conn(allowed_users=[]).evaluate_message(evt()), "no_allowlist")

    def test_self_chat(self):
        c = self.conn(mode="self-chat")
        self.assertIsNone(c.evaluate_message(evt(chat="966500000001@s.whatsapp.net", from_me=True)))
        self.assertEqual(c.evaluate_message(evt(from_me=True)), "not_self_chat")
        self.assertEqual(c.evaluate_message(evt()), "not_self")

    def test_duplicate_and_forwarding(self):
        c = self.conn()
        got = []
        c.set_message_callback(lambda m: got.append(m))
        asyncio.run(c._handle_incoming(evt()))
        asyncio.run(c._handle_incoming(evt()))
        asyncio.run(c._handle_incoming(evt(id="M2", chat="1@s.whatsapp.net", sender="1@s.whatsapp.net")))
        self.assertEqual(len(got), 1)
        self.assertEqual(got[0]["channel"], "whatsapp")
        self.assertEqual(c.stats, {"received": 3, "accepted": 1, "rejected": 1})

    def test_status_has_no_secrets(self):
        st = self.conn().get_status()
        self.assertNotIn("id", st["me"])
        self.assertIsNone(st["qr"])


class ManagerTests(unittest.TestCase):
    def setUp(self):
        d = Path(tempfile.mkdtemp())
        self.sent = []
        async def bc(p): self.sent.append(p)
        self.m = WhatsAppManager(bc, config_path=str(d / "cfg.json"), auth_dir=d / "auth")

    def test_save_config_validation(self):
        r = asyncio.run(self.m.handle_command("whatsapp_save_config", {"config": {"mode": "bot", "allowed_users": ["+966 51 111 1111", "+1222"], "forward_to_engine": True, "webhook_port": 1}}))
        self.assertTrue(r["ok"])
        self.assertEqual(r["config"]["allowed_users"], ["+966511111111"])
        self.assertNotIn("webhook_port", r["config"])
        bad = asyncio.run(self.m.handle_command("whatsapp_save_config", {"config": {"allowed_users": ["123"]}}))
        self.assertFalse(bad["ok"])
        bad = asyncio.run(self.m.handle_command("whatsapp_save_config", {"config": {"mode": "x"}}))
        self.assertFalse(bad["ok"])

    def test_forward_gated_by_config(self):
        goals = []
        self.m.goal_handler = goals.append
        asyncio.run(self.m._on_message({"text": "hello"}))
        self.assertEqual(goals, [])
        self.m.config_manager.update_platform_config("whatsapp", {"forward_to_engine": True})
        asyncio.run(self.m._on_message({"text": "hello"}))
        self.assertEqual(goals, ["hello"])


if __name__ == "__main__":
    unittest.main()

