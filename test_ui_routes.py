"""Static integration checks for the MoodBloom inline UI and command routes."""
import ast
import pathlib
import re

ROOT = pathlib.Path(__file__).resolve().parent


def _parse(name):
    return ast.parse((ROOT / name).read_text(encoding="utf-8"))


def test_every_keyboard_helper_used_by_bot_exists():
    keyboard_tree = _parse("keyboards.py")
    defined = {node.name for node in keyboard_tree.body if isinstance(node, ast.FunctionDef)}
    bot_text = (ROOT / "bot.py").read_text(encoding="utf-8")
    used = set(re.findall(r"keyboards\.([A-Za-z_][A-Za-z0-9_]*)", bot_text))
    assert not (used - defined), f"Missing keyboard helpers: {sorted(used - defined)}"


def test_reminder_studio_has_dedicated_callback_route():
    bot_text = (ROOT / "bot.py").read_text(encoding="utf-8")
    reminder_text = (ROOT / "reminder_engine.py").read_text(encoding="utf-8")
    assert 'pattern=r"^(home|menu_(?!group$|reminder$)' in bot_text
    assert 'pattern=r"^menu_reminder$"' in reminder_text
    assert 'pattern=r"^rem2\\|"' in reminder_text


def test_mystery_group_help_and_settings_commands_are_registered():
    bot_text = (ROOT / "bot.py").read_text(encoding="utf-8")
    extras = (ROOT / "group_extras.py").read_text(encoding="utf-8")
    assert 'CommandHandler("mystery", mystery_engine.mystery_command)' in bot_text
    assert 'CommandHandler("settings", settings_command)' in bot_text
    assert 'CommandHandler("grouphelp", grouphelp_command)' in extras
    assert 'CommandHandler(["chatrank", "rank"], chatrank_command)' in extras
    assert "garden.register_handlers(application)" in bot_text


def test_story_feature_is_fully_removed():
    assert not (ROOT / "story_engine.py").exists()
    for name in ("bot.py", "keyboards.py", "group_engine.py", "content_engine.py", "scheduler.py"):
        text = (ROOT / name).read_text(encoding="utf-8")
        assert "story_engine" not in text, name
        assert "mb_story" not in text, name
        assert "groupstory" not in text, name
        assert "Story Ticket" not in text, name


def test_no_literal_backslash_n_in_user_visible_text():
    for name in ("bot.py", "garden.py", "owner_tools.py", "welcome_engine.py", "reminder_engine.py", "mystery_engine.py"):
        assert "\\\\n" not in (ROOT / name).read_text(encoding="utf-8"), name


def test_text_handlers_do_not_share_a_handler_group():
    """PTB runs only the first matching handler per group, so message handlers need unique groups."""
    bot_text = (ROOT / "bot.py").read_text(encoding="utf-8")
    groups = re.findall(r"MessageHandler\((?:(?!MessageHandler\().)*?group=(-?\d+)", bot_text, re.S)
    assert len(groups) == len(set(groups)), f"Shared handler groups: {groups}"
    reminder_text = (ROOT / "reminder_engine.py").read_text(encoding="utf-8")
    assert "group=-3" in reminder_text


def test_personal_and_group_charts_are_separate():
    analytics_text = (ROOT / "analytics.py").read_text(encoding="utf-8")
    bot_text = (ROOT / "bot.py").read_text(encoding="utf-8")
    assert "def create_mood_chart(history):" in analytics_text
    assert "def create_weekly_mood_chart(history):" in analytics_text
    assert "async def group_chart_callback(" in bot_text
    assert "Group Mood Chart" in bot_text


def test_owner_only_broadcast_and_id_commands_are_registered():
    bot_text = (ROOT / "bot.py").read_text(encoding="utf-8")
    owner_text = (ROOT / "owner_tools.py").read_text(encoding="utf-8")
    config_text = (ROOT / "config.py").read_text(encoding="utf-8")
    assert "owner_tools.register_owner_handlers(application)" in bot_text
    assert 'CommandHandler("cast", cast_command)' in owner_text
    assert 'CommandHandler(["owner", "panel"], owner_command)' in owner_text
    assert 'CommandHandler("ownerstats", ownerstats_command)' in owner_text
    assert 'CommandHandler(["myid", "id"], myid_command)' in owner_text
    assert "OWNER_ID" in config_text and "def is_owner" in config_text
    assert 'pattern=r"^owner_"' in owner_text
    # every owner handler must be gated
    assert owner_text.count("if not is_owner_update(update):") >= 10


def test_personal_birthday_menu_does_not_use_global_upcoming_lists():
    bot_text = (ROOT / "bot.py").read_text(encoding="utf-8")
    start = bot_text.index("async def show_birthday_menu(")
    end = bot_text.index("async def birthday_command(", start)
    personal_menu = bot_text[start:end]
    assert "get_next_birthday()" not in personal_menu
    assert "Your birthday is" in personal_menu


def test_group_birthday_scheduler_is_scoped_to_each_group():
    scheduler_text = (ROOT / "scheduler.py").read_text(encoding="utf-8")
    assert "get_group_today_birthdays(group_id)" in scheduler_text
    assert "Group birthday notification error" in scheduler_text
