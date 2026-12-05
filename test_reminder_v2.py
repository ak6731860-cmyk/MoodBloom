import asyncio
from datetime import datetime, timedelta
from types import SimpleNamespace as NS

import pytest

import config
import reminder_engine as re_


def _setup(monkeypatch, tmp_path):
    monkeypatch.setattr(re_, "REMINDER_FILE", tmp_path / "reminders.json")


class FakeBot:
    def __init__(self, fail_for=()):
        self.sent, self.fail_for = [], set(fail_for)

    async def send_message(self, chat_id, text, **kw):
        if chat_id in self.fail_for:
            raise RuntimeError("Forbidden: bot can't initiate conversation")
        self.sent.append((chat_id, text, kw))

    async def get_chat(self, user_id):
        if user_id in self.fail_for:
            raise RuntimeError("chat not found")
        return NS(first_name="Ravi", last_name=None, username=None)


def _ctx(bot):
    return NS(bot=bot, user_data={})


def _creator(uid=1, name="Aman Gupta", username="aman"):
    return NS(id=uid, full_name=name, first_name=name.split()[0], username=username)


def _due_past():
    return datetime.now(config.TIMEZONE) - timedelta(minutes=1)


def _make(delivery="person", creator=None, recipient=2, origin=None, due=None, **kw):
    creator = creator or _creator()
    scope_id = str(creator.id)
    return re_.create_reminder(scope="personal", scope_id=scope_id, delivery=delivery, target_id=recipient if delivery == "person" else creator.id,
                               creator=creator, title="Paani peena", message="Ek glass paani", due=due or _due_past(),
                               recipient_id=recipient, recipient_name="Ravi", origin_chat_id=origin)


def _run(bot):
    asyncio.run(re_.dispatch_due_reminders(_ctx(bot)))


# ---------- parsing ----------
def test_relative_and_ampm_times():
    now = datetime.now(config.TIMEZONE)
    assert timedelta(minutes=29) < re_.parse_due_datetime("in 30m") - now < timedelta(minutes=31)
    assert timedelta(minutes=149) < re_.parse_due_datetime("2h30m") - now < timedelta(minutes=151)
    assert re_.parse_due_datetime("tomorrow 9pm").strftime("%H:%M") == "21:00"
    assert re_.parse_due_datetime("6:30pm").strftime("%H:%M") == "18:30"
    for bad in ("", "abc", "99:99", "25:00", "in 0m", "in 5x", "5"):
        with pytest.raises(ValueError):
            re_.parse_due_datetime(bad)


def test_split_time_and_text():
    due, text = re_.split_time_and_text("in 30m | Break lo")
    assert text == "Break lo"
    due, text = re_.split_time_and_text("tomorrow 09:15 Meeting hai")
    assert text == "Meeting hai" and due.strftime("%H:%M") == "09:15"
    due, text = re_.split_time_and_text("31-12-2099 18:30 Party")
    assert text == "Party"
    with pytest.raises(ValueError):
        re_.split_time_and_text("kuch bhi nahi")


# ---------- delivery: sender name + loud notification ----------
def test_person_reminder_shows_sender_and_is_not_silent(monkeypatch, tmp_path):
    _setup(monkeypatch, tmp_path)
    _make()
    bot = FakeBot()
    _run(bot)
    chat_id, text, kw = bot.sent[0]
    assert chat_id == 2
    assert "From: Aman Gupta (@aman)" in text and "REMINDER FOR YOU" in text
    assert kw["disable_notification"] is False
    buttons = [b.callback_data for row in kw["reply_markup"].inline_keyboard for b in row]
    assert any(b.startswith("rem2|done") for b in buttons) and "rem2|block|1" in buttons
    # sender receives a silent delivery receipt
    receipt = [m for m in bot.sent if m[0] == 1][0]
    assert "deliver ho gaya" in receipt[1] and receipt[2]["disable_notification"] is True
    assert re_._load()["personal"]["1"][0]["status"] == "sent"


def test_dm_failure_falls_back_to_group_mention(monkeypatch, tmp_path):
    _setup(monkeypatch, tmp_path)
    _make(origin=-500)
    bot = FakeBot(fail_for={2})
    _run(bot)
    group_msg = [m for m in bot.sent if m[0] == -500][0]
    assert "Aman Gupta" in group_msg[1] and group_msg[2]["entities"][0].type == "text_mention"
    assert group_msg[2]["disable_notification"] is False
    assert re_._load()["personal"]["1"][0]["via_group"] is True


def test_dm_failure_without_group_marks_failed_and_tells_creator(monkeypatch, tmp_path):
    _setup(monkeypatch, tmp_path)
    _make()
    bot = FakeBot(fail_for={2})
    _run(bot)
    assert re_._load()["personal"]["1"][0]["status"] == "failed"
    assert bot.sent[0][0] == 1 and "deliver nahi ho paya" in bot.sent[0][1]


def test_blocked_sender_is_not_delivered(monkeypatch, tmp_path):
    _setup(monkeypatch, tmp_path)
    _make()
    re_._set_block(2, 1, True)
    bot = FakeBot()
    _run(bot)
    assert all(m[0] != 2 for m in bot.sent)
    assert re_._load()["personal"]["1"][0]["error"] == "blocked_by_recipient"
    re_._set_block(2, 1, False)
    assert not re_.is_blocked(2, 1)


def test_repeat_daily_reschedules_instead_of_finishing(monkeypatch, tmp_path):
    _setup(monkeypatch, tmp_path)
    item = _make(delivery="self", recipient=1)
    re_._update_item(item["id"], repeat="daily")
    _run(FakeBot())
    saved = re_._load()["personal"]["1"][0]
    assert saved["status"] == "pending" and saved["sent_count"] == 1
    assert datetime.fromisoformat(saved["due_at"]) > datetime.now(config.TIMEZONE)


def test_reminder_created_during_dispatch_is_not_lost(monkeypatch, tmp_path):
    """Regression: dispatcher used to save a stale DB after awaiting network calls."""
    _setup(monkeypatch, tmp_path)
    _make(delivery="self", recipient=1)

    class SlowBot(FakeBot):
        async def send_message(self, chat_id, text, **kw):
            _make(delivery="self", recipient=1, due=datetime.now(config.TIMEZONE) + timedelta(hours=5))  # user saves another one mid-send
            await super().send_message(chat_id, text, **kw)

    _run(SlowBot())
    items = re_._load()["personal"]["1"]
    assert len(items) == 2 and {i["status"] for i in items} == {"sent", "pending"}


# ---------- limits & commands ----------
def test_person_reminder_cap(monkeypatch, tmp_path):
    _setup(monkeypatch, tmp_path)
    for _ in range(re_.MAX_PENDING_PERSON_REMINDERS):
        _make(due=datetime.now(config.TIMEZONE) + timedelta(days=1))
    assert re_._pending_person_count(re_._load(), 1) == re_.MAX_PENDING_PERSON_REMINDERS


def test_remindme_command_creates_self_reminder(monkeypatch, tmp_path):
    _setup(monkeypatch, tmp_path)
    replies = []

    async def reply(text, **kw): replies.append(text)
    msg = NS(text="/remindme in 30m | Break lo", reply_text=reply, reply_to_message=None)
    upd = NS(effective_message=msg, effective_user=_creator(), effective_chat=NS(id=1, type="private"))
    asyncio.run(re_.remindme_command(upd, _ctx(FakeBot())))
    saved = re_._load()["personal"]["1"][0]
    assert saved["delivery"] == "self" and saved["title"] == "Break lo" and "save ho gaya" in replies[0]


def test_remindto_reply_targets_replied_user(monkeypatch, tmp_path):
    _setup(monkeypatch, tmp_path)
    replies = []

    async def reply(text, **kw): replies.append(text)
    target = NS(id=77, full_name="Ravi Kumar", first_name="Ravi", username=None, is_bot=False)
    msg = NS(text="/remindto 18:30 | Call karna", reply_text=reply, reply_to_message=NS(from_user=target))
    upd = NS(effective_message=msg, effective_user=_creator(), effective_chat=NS(id=-100, type="supergroup"))
    asyncio.run(re_.remindto_command(upd, _ctx(FakeBot(fail_for={77}))))  # target never started the bot
    saved = re_._load()["personal"]["1"][0]
    assert saved["delivery"] == "person" and saved["recipient_id"] == 77 and saved["origin_chat_id"] == -100
    assert "@mention" in replies[0]


def test_universal_cancel_clears_all_flows():
    replies = []

    async def reply(text, **kw): replies.append(text)
    ctx = NS(user_data={"awaiting_birthday_input": True, "waiting_for_study_custom": True, re_.FLOW_KEY: {"x": 1}, "last_mood": "happy"})
    asyncio.run(re_.cancel_reminder_flow(NS(effective_message=NS(reply_text=reply)), ctx))
    assert ctx.user_data == {"last_mood": "happy"} and "Cancel ho gaya" in replies[0]
