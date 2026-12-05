import asyncio
from types import SimpleNamespace as NS

import group_data
import welcome_engine as we
import character_system


class FakeBot:
    def __init__(self):
        self.photos, self.texts = [], []

    async def get_chat_member_count(self, chat_id): return 42
    async def get_user_profile_photos(self, user_id, limit=1): return NS(total_count=0, photos=[])
    async def send_photo(self, chat_id, photo, caption=None, caption_entities=None):
        self.photos.append((chat_id, caption, caption_entities, photo.read(8)))
    async def send_message(self, chat_id, text, entities=None): self.texts.append((chat_id, text, entities))


def _setup(monkeypatch, tmp_path):
    monkeypatch.setattr(group_data, "GROUP_DATA_PATH", tmp_path / "groups.json")
    monkeypatch.setattr(character_system, "DATA", tmp_path / "chars.json")
    we._SEEN.clear()


def _user(uid=7, name="Asha Rai", bot=False):
    return NS(id=uid, full_name=name, first_name=name.split()[0], username="asha", is_bot=bot)


def test_template_placeholders_and_mention_offsets():
    text, ents = we.render_template("Hi {mention}! Welcome to {group} #{count}", _user(), "Study Club", 42)
    assert text == "Hi Asha Rai! Welcome to Study Club #42"
    assert ents[0].offset == 3 and ents[0].length == len("Asha Rai")


def test_mention_offset_uses_utf16_units():
    text, ents = we.render_template("🌸🌸 {mention}", _user(), "G", 1)
    assert ents[0].offset == 5  # two emoji = 4 units + space


def test_long_text_is_trimmed_to_caption_limit():
    text, ents = we.render_template("x" * 3000 + " {mention}", _user(), "G", 1)
    assert we._u16(text) <= we.CAPTION_LIMIT and not ents


def test_join_sends_card_with_caption(monkeypatch, tmp_path):
    _setup(monkeypatch, tmp_path)
    bot = FakeBot()
    chat = NS(id=-100, title="Study Club", type="supergroup")
    asyncio.run(we.process_joins(bot, chat, [_user(), _user(9, "Bot Thing", bot=True)]))
    assert len(bot.photos) == 1 and not bot.texts
    chat_id, caption, ents, head = bot.photos[0]
    assert "Study Club" in caption and "#42" in caption and head.startswith(b"\x89PNG")
    assert str(7) in group_data.load_groups()["-100"]["members"]


def test_duplicate_join_is_ignored(monkeypatch, tmp_path):
    _setup(monkeypatch, tmp_path)
    bot = FakeBot()
    chat = NS(id=-100, title="Club", type="supergroup")
    asyncio.run(we.process_joins(bot, chat, [_user()]))
    asyncio.run(we.process_joins(bot, chat, [_user()]))
    assert len(bot.photos) == 1


def test_welcome_off_still_registers_member_but_sends_nothing(monkeypatch, tmp_path):
    _setup(monkeypatch, tmp_path)
    we.set_flag(-100, "welcome", False)
    bot = FakeBot()
    asyncio.run(we.process_joins(bot, NS(id=-100, title="Club", type="supergroup"), [_user()]))
    assert not bot.photos and not bot.texts
    assert "7" in group_data.load_groups()["-100"]["members"]


def test_card_off_falls_back_to_text(monkeypatch, tmp_path):
    _setup(monkeypatch, tmp_path)
    we.set_flag(-100, "card", False)
    bot = FakeBot()
    asyncio.run(we.process_joins(bot, NS(id=-100, title="Club", type="supergroup"), [_user()]))
    assert not bot.photos and len(bot.texts) == 1


def test_leave_sends_farewell_card_and_removes_member(monkeypatch, tmp_path):
    _setup(monkeypatch, tmp_path)
    bot = FakeBot()
    chat = NS(id=-100, title="Club", type="supergroup")
    asyncio.run(we.process_joins(bot, chat, [_user()]))
    asyncio.run(we.process_leave(bot, chat, _user()))
    assert len(bot.photos) == 2 and "chhod diya" in bot.photos[1][1]
    assert "7" not in group_data.load_groups()["-100"]["members"]


def test_goodbye_toggle_and_removed_variant(monkeypatch, tmp_path):
    _setup(monkeypatch, tmp_path)
    bot = FakeBot()
    chat = NS(id=-100, title="Club", type="supergroup")
    asyncio.run(we.process_leave(bot, chat, _user(), removed=True))
    assert "ka hissa nahi" in bot.photos[0][1]
    we.set_flag(-100, "goodbye", False)
    we._SEEN.clear()
    asyncio.run(we.process_leave(bot, chat, _user(8, "Other")))
    assert len(bot.photos) == 1


def test_custom_text_used(monkeypatch, tmp_path):
    _setup(monkeypatch, tmp_path)
    groups = group_data.load_groups()
    group_data.set_custom_welcome_message(groups, -100, "Yo {name}, #{count} in {group}!", "Club")
    group_data.save_groups(groups)
    bot = FakeBot()
    asyncio.run(we.process_joins(bot, NS(id=-100, title="Club", type="supergroup"), [_user()]))
    assert bot.photos[0][1] == "Yo Asha Rai, #42 in Club!"
