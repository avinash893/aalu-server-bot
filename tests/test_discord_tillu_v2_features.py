import os
import sys
import json
import tempfile
import unittest
from unittest.mock import AsyncMock, MagicMock

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import discord
from meme_engine import MemeEngine, COMEDY_ARCHETYPES, OVERUSED_MEME_VERSES
from bot_need_analyzer import analyze_operator_bot_need, apply_bot_blueprint_to_guild
from context_classifier import classify_intent, TargetSystem
from bot_orchestrator import BotOrchestrator
from prompt_manager import PromptManager
from self_reflection import TaskTelemetryLogger, SelfReflectionEngine


class TestAdaptiveComedyAndAntiRepetition(unittest.TestCase):
    def setUp(self):
        self.tmpdir = tempfile.TemporaryDirectory()
        self.state_file = os.path.join(self.tmpdir.name, "learned_comedy.json")
        self.engine = MemeEngine(state_path=self.state_file)

    def tearDown(self):
        self.tmpdir.cleanup()

    def test_archetype_rotation_never_repeats_immediately(self):
        seen = []
        for i in range(8):
            key, _ = self.engine.pick_comedy_archetype(f"test prompt {i}")
            seen.append(key)
        # First 4 picks must all be distinct because last 3 are blocked
        self.assertEqual(len(set(seen[:4])), 4)

    def test_repetition_detector_blocks_overused_verses_and_recent_echoes(self):
        is_rep, _ = self.engine.is_repetitive_reply("Bhai 25 din me paisa double kar dunga tera!")
        self.assertTrue(is_rep)

        self.engine.record_reply("Aalu jab clutch marta hai tab chat ke sab fans shock ho jaate hain!", archetype="observational_roast")
        is_rep2, _ = self.engine.is_repetitive_reply("Aalu jab clutch marta hai tab chat ke sab log confuse ho jaate hain!")
        self.assertTrue(is_rep2)

        is_rep_fresh, _ = self.engine.is_repetitive_reply("Tera aim dekh ke crosshair bhi resignation letter likh raha hai.")
        self.assertFalse(is_rep_fresh)

    def test_learning_persists_and_reaction_feedback_adjusts_scores(self):
        ok, _ = self.engine.learn_meme("Hostel ki chai jaisi ping hai teri, garam kam aur lag zyada!", author="Admin", style="gaming")
        self.assertTrue(ok)

        self.engine.record_reply("Ekdam crispy one-liner tha yeh toh!", archetype="deadpan_one_liner", message_id=999001)
        before_score = self.engine.archetype_scores["deadpan_one_liner"]
        self.engine.record_reaction_feedback(999001, is_positive=True)
        self.engine.record_reaction_feedback(999001, is_positive=True)
        after_score = self.engine.archetype_scores["deadpan_one_liner"]
        self.assertGreater(after_score, before_score)

        # Reload from disk and verify persistence
        reloaded = MemeEngine(state_path=self.state_file)
        self.assertEqual(len(reloaded.learned_jokes), 2)  # taught joke + auto-promoted joke
        self.assertAlmostEqual(reloaded.archetype_scores["deadpan_one_liner"], after_score, places=2)


class TestBotNeedAnalyzerAndProvisioner(unittest.IsolatedAsyncioTestCase):
    def test_analyzes_scrim_and_anti_raid_needs(self):
        analysis = analyze_operator_bot_need(
            "Operator needs an anti-raid security bot and scrim tournament scheduler",
            installed_bot_names=["Ticket Tool", "ServerStats"],
            existing_channel_names=["general-chat", "welcome"],
            existing_role_names=["Admin", "Moderator"],
        )
        rec_keys = [r["key"] for r in analysis["recommendations"]]
        self.assertTrue("wick" in rec_keys or "apollo" in rec_keys)
        self.assertFalse(analysis["recommendations"][0]["already_installed"])
        self.assertIn("https://discord.com/oauth2/authorize?client_id=", analysis["recommendations"][0]["invite_url"])
        self.assertGreaterEqual(len(analysis["blueprint"]["channels"]), 1)

    def test_marks_already_installed_bots(self):
        analysis = analyze_operator_bot_need(
            "We need support tickets and helpdesk panel",
            installed_bot_names=["Ticket Tool", "Green-Bot"],
            existing_channel_names=["tickets"],
        )
        top = analysis["recommendations"][0]
        self.assertEqual(top["key"], "ticket-tool")
        self.assertTrue(top["already_installed"])

    async def test_apply_bot_blueprint_creates_missing_items_without_duplicates(self):
        guild = MagicMock(spec=discord.Guild)
        me = MagicMock(spec=discord.Member)
        me.guild_permissions = discord.Permissions(administrator=True)
        guild.me = me
        guild.default_role = MagicMock(spec=discord.Role)
        guild.roles = []
        guild.categories = []
        existing_ch = MagicMock(spec=discord.TextChannel)
        existing_ch.name = "security-alerts"
        existing_ch.mention = "<#111>"
        guild.text_channels = [existing_ch]
        guild.voice_channels = []

        created_role = MagicMock(spec=discord.Role)
        created_role.name = "Security Guard"
        guild.create_role = AsyncMock(return_value=created_role)

        created_cat = MagicMock(spec=discord.CategoryChannel)
        created_cat.name = "🛡️ Anti-Raid & Security"
        guild.create_category = AsyncMock(return_value=created_cat)

        created_ch = MagicMock(spec=discord.TextChannel)
        created_ch.name = "captcha-verify"
        created_ch.mention = "<#222>"
        created_ch.send = AsyncMock()
        guild.create_text_channel = AsyncMock(return_value=created_ch)
        guild.create_voice_channel = AsyncMock()

        analysis = analyze_operator_bot_need("We need anti-raid and captcha security", [])
        ok, summary = await apply_bot_blueprint_to_guild(guild, analysis)
        self.assertTrue(ok)
        self.assertIn("<#222>", summary)
        self.assertIn("<#111>", summary)  # reused existing security-alerts
        guild.create_role.assert_awaited_once()
        guild.create_category.assert_awaited_once()
        guild.create_text_channel.assert_awaited_once()


class TestClassifierAndBugFixes(unittest.IsolatedAsyncioTestCase):
    def test_classifier_detects_bot_need_analysis(self):
        res = classify_intent("tillu analyze what bot our admin needs for Valorant scrims and add it to discord")
        self.assertEqual(res.system, TargetSystem.INTER_BOT)
        self.assertEqual(res.action, "analyze_bot_need")

    async def test_execute_bot_command_two_arg_signature_works(self):
        tmpdir = tempfile.TemporaryDirectory()
        orch = BotOrchestrator(catalog_path=os.path.join(tmpdir.name, "catalog.json"))
        ch = MagicMock(spec=discord.TextChannel)
        ch.send = AsyncMock()
        ok, msg = await orch.execute_bot_command(ch, "!tts hello")
        self.assertTrue(ok)
        ch.send.assert_awaited_once_with("!tts hello")
        tmpdir.cleanup()

    def test_sanitize_discord_reply_strips_internal_tokens(self):
        from bot import sanitize_discord_reply
        raw = "<think>hmm</think>\nDISCORD_INTENT: create channel test\nHello dost, ho gaya kaam!"
        cleaned = sanitize_discord_reply(raw)
        self.assertNotIn("DISCORD_INTENT:", cleaned)
        self.assertNotIn("<think>", cleaned)
        self.assertIn("Hello dost, ho gaya kaam!", cleaned)


class TestSelfAuditAndPromptCleanup(unittest.IsolatedAsyncioTestCase):
    def test_prompt_manager_purges_stars_obsolete_and_duplicates(self):
        with tempfile.TemporaryDirectory() as td:
            p_file = os.path.join(td, "tillu_personality.json")
            with open(p_file, "w", encoding="utf-8") as f:
                json.dump({
                    "active_tone": "Witty",
                    "custom_instructions": [
                        {"instruction": "**", "author": "TilluSelfAudit"},
                        {"instruction": "[Self-Audit #336] Hamesha ADMIN_INTENT use karein for alphanumeric IGN.", "author": "TilluSelfAudit"},
                        {"instruction": "Always greet new members warmly.", "author": "Admin"},
                        {"instruction": "[Daily-Audit #340] Always greet new members warmly.", "author": "TilluSelfAudit"},
                    ],
                }, f)
            pm = PromptManager(file_path=p_file, token="")
            self.assertEqual(len(pm.custom_instructions), 1)
            self.assertEqual(pm.custom_instructions[0]["instruction"], "Always greet new members warmly.")
            # Adding duplicate or obsolete must return False
            self.assertFalse(pm.add_instruction("[Self-Audit #345] Always greet new members warmly!", author="TilluSelfAudit"))
            self.assertFalse(pm.add_instruction("**", author="TilluSelfAudit"))

    async def test_self_reflection_skips_idle_and_rejects_star_capture(self):
        with tempfile.TemporaryDirectory() as td:
            tel = TaskTelemetryLogger(file_path=os.path.join(td, "tel.json"))
            sr = SelfReflectionEngine(
                telemetry=tel,
                reflection_path=os.path.join(td, "sr.json"),
                report_md_path=os.path.join(td, "rep.md"),
                token="",
            )
            # Zero new tasks -> skip_if_idle must return skipped=True
            idle_res = await sr.execute_audit_cycle(skip_if_idle=True, llm_reflection_fn=lambda _: "should not run")
            self.assertTrue(idle_res.get("skipped"))

            # Log 1 failed task and simulate LLM returning '**\nNext line' after Instruction:
            tel.log_task("bad cmd", "Mod", 1, "gen", 2, "DISCORD", "test", success=False, error_message="boom")
            res = await sr.execute_audit_cycle(
                skip_if_idle=True,
                llm_reflection_fn=lambda _: "Summary ok.\nInstruction: **\n",
            )
            self.assertNotEqual(res.get("auto_learned_improvement"), "**")
            self.assertEqual(res.get("auto_learned_improvement"), "")

    def test_negative_review_detector_and_critique_cooldown(self):
        from bot import detect_negative_review
        self.assertTrue(detect_negative_review("same meme again stop repeating", is_reply_to_bot=True, is_addressed_to_tillu=True))
        self.assertTrue(detect_negative_review("tillu bakwas reply tha", is_reply_to_bot=False, is_addressed_to_tillu=True))
        self.assertFalse(detect_negative_review("tillu roast me", is_reply_to_bot=False, is_addressed_to_tillu=True))

        with tempfile.TemporaryDirectory() as td:
            me = MemeEngine(state_path=os.path.join(td, "lc.json"))
            me.record_reply("Purana boring line jo sabko pakata hai!", archetype="pop_culture_remix", message_id=555)
            before = me.archetype_scores["pop_culture_remix"]
            me.record_text_critique("stop repeating same joke", message_id=555)
            self.assertLess(me.archetype_scores["pop_culture_remix"], before)
            blocked, _ = me.is_repetitive_reply("Purana boring line jo aaj bhi chal raha hai!")
            self.assertTrue(blocked)


if __name__ == "__main__":
    unittest.main()
