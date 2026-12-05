import asyncio
from types import SimpleNamespace as NS

import pytest
import owner_tools as ot


class FakeBot:
    def __init__(self, fail=None):
        self.sent = []
        self.fail = fail or {}
        self.pinned = []

    async def _rec(self, kind, chat_id, **kw):
        err = self.fail.get(chat_id)
        if err:
            raise err
        self.sent.append((kind, chat_id, kw))
        return NS(message_id=len(self.sent))

    async def send_message(self, chat_id, **kw): return await self._rec("text", chat_id, **kw)
    async def copy_message(self, chat_id, **kw): return await self._rec("copy", chat_id, **kw)
    async def send_photo(self, chat_id, **kw): return await self._rec("photo", chat_id, **kw)
    async def pin_chat_message(self, chat_id, message_id, **kw): self.pinned.append(chat_id)


def test_strip_command_keeps_newlines():
    assert ot._strip_command("/cast Hello\nWorld") == "Hello\nWorld"
    assert ot._strip_command("/cast@MoodBloomBot  hi") == "hi"
    assert ot._strip_command("/cast") == ""


def test_pending_text_reply_and_media():
    text_msg = NS(text="/cast Happy New Year", caption=None, reply_to_message=None)
    p = ot.build_pending_from_message(text_msg)
    assert p["mode"] == "text" and p["text"] == "Happy New Year"

    replied = NS(chat=NS(id=5), message_id=9, photo=[NS(file_id="x")], caption="c", text=None, poll=None)
    p = ot.build_pending_from_message(NS(text="/cast", caption=None, reply_to_message=replied))
    assert p["mode"] == "copy" and p["message_id"] == 9 and "Photo" in p["label"]

    media = NS(text=None, caption="/cast Look!", reply_to_message=None, photo=[NS(file_id="small"), NS(file_id="big")])
    p = ot.build_pending_from_message(media)
    assert p["mode"] == "media" and p["file_id"] == "big" and p["caption"] == "Look!"

    assert ot.build_pending_from_message(NS(text="/cast", caption=None, reply_to_message=None)) is None


def test_run_cast_counts_blocked_and_failed():
    from telegram.error import Forbidden, TelegramError
    ot.SEND_DELAY = 0
    bot = FakeBot(fail={2: Forbidden("blocked"), 3: TelegramError("boom")})
    pending = {"mode": "text", "text": "hi", "label": "t", "pin": True}
    ot._RUNNING.update({"active": True, "stop": False})
    stats = asyncio.run(ot.run_cast(bot, 1, None, pending, [1, 2], [3, -100]))
    assert stats["sent_users"] == 1 and stats["sent_groups"] == 1
    assert stats["blocked"] == 1 and stats["failed"] == 1
    assert stats["pinned"] == 1
    assert "COMPLETE" in ot._report_text("t", stats)


def test_stop_switch_halts_cast():
    ot.SEND_DELAY = 0
    bot = FakeBot()
    ot._RUNNING.update({"active": True, "stop": True})
    stats = asyncio.run(ot.run_cast(bot, 1, None, {"mode": "text", "text": "x", "label": "t"}, [1, 2, 3], []))
    ot._RUNNING.update({"active": False, "stop": False})
    assert stats["stopped"] and not bot.sent


def test_media_cast_uses_file_id_and_caption():
    ot.SEND_DELAY = 0
    bot = FakeBot()
    pending = {"mode": "media", "kind": "photo", "method": "send_photo", "file_id": "F", "caption": "cap", "label": "p"}
    asyncio.run(ot.run_cast(bot, 1, None, pending, [10], []))
    kind, chat, kw = bot.sent[0]
    assert kind == "photo" and kw["photo"] == "F" and kw["caption"] == "cap"


def test_ban_and_gate(tmp_path, monkeypatch):
    monkeypatch.setattr(ot, "STATE_FILE", tmp_path / "state.json")
    monkeypatch.setattr(ot, "_BANNED_CACHE", None)
    ot.ban_user(555, "spam")
    assert 555 in ot.banned_ids()
    from telegram.ext import ApplicationHandlerStop
    upd = NS(effective_user=NS(id=555), callback_query=None)
    with pytest.raises(ApplicationHandlerStop):
        asyncio.run(ot.ban_gate(upd, None))
    assert ot.unban_user(555) and 555 not in ot.banned_ids()


def test_stats_text_has_all_sections(monkeypatch):
    monkeypatch.setattr(ot, "_all_users", lambda active_only=False: [
        {"user_id": "1", "active": True, "registered_at": "2020-01-01 10:00:00", "last_seen": "2020-01-01 10:00:00"},
        {"user_id": "2", "active": False}])
    monkeypatch.setattr(ot, "_all_groups", lambda active_only=False: [{"chat_id": "-5", "active": True}])
    monkeypatch.setattr(ot, "_group_analytics_map", lambda: {"-5": {"members": {"1": {"messages": 7, "daily": {}}}}})
    s = ot.collect_stats()
    assert s["users_total"] == 2 and s["users_active"] == 1 and s["groups_active"] == 1
    assert s["messages_total"] == 7 and s["members_tracked"] == 1
    text = ot.build_stats_text(s)
    assert "USERS" in text and "GROUPS" in text and "REMINDERS" in text


def test_non_owner_is_denied(monkeypatch):
    monkeypatch.setattr(ot.config, "OWNER_IDS", frozenset({42}))
    assert ot.is_owner_update(NS(effective_user=NS(id=42)))
    assert not ot.is_owner_update(NS(effective_user=NS(id=43)))
