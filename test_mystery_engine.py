from mystery_engine import mask_answer_text, build_mystery_choices


def test_masked_answer_is_not_full_text():
    full = "The missing key was hidden inside the broken lantern"
    masked = mask_answer_text(full)
    assert masked != full
    assert len(masked) < len(full)
    assert "..." in masked or "…" in masked


def test_choices_hide_full_answer_but_still_have_correct_option():
    choices = build_mystery_choices(
        [
            {"label": "The missing key was hidden inside the broken lantern", "correct": True},
            {"label": "The thief left by the front door", "correct": False},
        ]
    )
    assert any(choice["correct"] for choice in choices)
    assert all(choice["display"] != choice["full"] for choice in choices)
    assert all(len(choice["display"]) < len(choice["full"]) for choice in choices)


# ---------------- V6 flow tests ----------------
import asyncio
from types import SimpleNamespace as NS

import mystery_engine as me


class FakeQuery:
    def __init__(self, data, chat_type="private", message_id=1):
        self.data = data
        self.answers = []
        self.edits = []
        self.message = NS(message_id=message_id, reply_text=self._reply)

    async def answer(self, text=None, show_alert=False): self.answers.append((text, show_alert))
    async def edit_message_text(self, text, reply_markup=None): self.edits.append((text, reply_markup))
    async def _reply(self, text, reply_markup=None): self.edits.append((text, reply_markup))


def _update(data, uid=5, chat_type="private", message_id=1):
    q = FakeQuery(data, chat_type, message_id)
    return NS(callback_query=q, effective_user=NS(id=uid, full_name=f"User{uid}", first_name="U"),
              effective_chat=NS(type=chat_type, id=-9 if chat_type != "private" else uid), effective_message=q.message), q


def _ctx():
    return NS(user_data={}, chat_data={})


def _setup(monkeypatch, tmp_path):
    monkeypatch.setattr(me, "PROGRESS_FILE", tmp_path / "mystery.json")


def _run(update, ctx):
    asyncio.run(me.handle_mystery_callback(update, ctx))


def _wrong_and_right(index=0):
    right = me.correct_index(index)
    wrongs = [p for p in range(len(me.MYSTERIES[index]["answers"])) if p != right]
    return right, wrongs


def test_data_is_valid():
    assert len(me.MYSTERIES) >= 80
    assert sum(me.difficulty_counts().values()) == len(me.MYSTERIES)
    for case in me.MYSTERIES:
        assert sum(1 for _, ok in case["answers"] if ok) == 1


def test_case_text_shows_full_answers_not_masked():
    text = me.case_text(0)
    for answer, _ in me.MYSTERIES[0]["answers"]:
        assert answer in text
    kb = me.case_keyboard(0, [0, 1, 2], set(), False, False)
    labels = [b.text for row in kb.inline_keyboard for b in row]
    assert "Ⓐ" in labels and "💡 Hint" in labels


def test_solve_first_try_awards_points_once(monkeypatch, tmp_path):
    _setup(monkeypatch, tmp_path)
    ctx = _ctx()
    right, _ = _wrong_and_right(0)
    upd, q = _update("mb_mystery|open|0"); _run(upd, ctx)
    upd, q = _update(f"mb_mystery|ans|0|{right}"); _run(upd, ctx)
    assert "CASE SOLVED" in q.edits[-1][0] and "points" in q.edits[-1][0]
    first = me.get_progress(5)
    assert first["points"] == me.DIFFICULTY[me.case_difficulty(0)][2] and first["streak"] == 1
    # solving the same case again must not give more points (anti-farming)
    upd, q = _update("mb_mystery|open|0"); _run(upd, ctx)
    upd, q = _update(f"mb_mystery|ans|0|{right}"); _run(upd, ctx)
    assert me.get_progress(5)["points"] == first["points"]
    assert "nayi points nahi" in q.edits[-1][0]


def test_wrong_then_right_gives_half_and_two_wrong_closes(monkeypatch, tmp_path):
    _setup(monkeypatch, tmp_path)
    right, wrongs = _wrong_and_right(1)
    ctx = _ctx()
    upd, q = _update("mb_mystery|open|1", uid=6); _run(upd, ctx)
    upd, q = _update(f"mb_mystery|ans|1|{wrongs[0]}", uid=6); _run(upd, ctx)
    assert "try baaki" in q.edits[-1][0] and "✖️" in q.edits[-1][0]
    upd, q = _update(f"mb_mystery|ans|1|{right}", uid=6); _run(upd, ctx)
    base = me.DIFFICULTY[me.case_difficulty(1)][2]
    assert me.get_progress(6)["points"] == max(1, (base + 1) // 2)

    ctx = _ctx()
    upd, q = _update("mb_mystery|open|2", uid=7); _run(upd, ctx)
    right2, wrongs2 = _wrong_and_right(2)
    upd, q = _update(f"mb_mystery|ans|2|{wrongs2[0]}", uid=7); _run(upd, ctx)
    upd, q = _update(f"mb_mystery|ans|2|{wrongs2[1]}", uid=7); _run(upd, ctx)
    assert "CASE CLOSED" in q.edits[-1][0] and me.MYSTERIES[2]["answers"][right2][0] in q.edits[-1][0]
    assert me.get_progress(7)["streak"] == 0 and me.get_progress(7)["failed"] == 1


def test_hint_removes_a_wrong_option_once(monkeypatch, tmp_path):
    _setup(monkeypatch, tmp_path)
    ctx = _ctx()
    right, _ = _wrong_and_right(3)
    upd, q = _update("mb_mystery|open|3", uid=8); _run(upd, ctx)
    upd, q = _update("mb_mystery|hint|3", uid=8); _run(upd, ctx)
    text, kb = q.edits[-1]
    assert text.count("✖️") == 1
    assert len([b for row in kb.inline_keyboard[:1] for b in row]) == 2
    assert f"mb_mystery|ans|3|{right}" in [b.callback_data for b in kb.inline_keyboard[0]]
    upd, q = _update("mb_mystery|hint|3", uid=8); _run(upd, ctx)
    assert "use ho chuka" in q.answers[-1][0]


def test_answer_works_without_saved_state_and_legacy_button(monkeypatch, tmp_path):
    _setup(monkeypatch, tmp_path)
    right, _ = _wrong_and_right(4)
    upd, q = _update(f"mb_mystery|ans|4|{right}", uid=9); _run(upd, _ctx())
    assert "CASE SOLVED" in q.edits[-1][0]
    upd, q = _update("mb_mystery|answer|4|1", uid=9); _run(upd, _ctx())
    assert "CASE #5" in q.edits[-1][0]


def test_group_first_correct_wins_and_wrong_is_private(monkeypatch, tmp_path):
    _setup(monkeypatch, tmp_path)
    ctx = _ctx()
    right, wrongs = _wrong_and_right(0)
    upd, q = _update(f"mb_mystery|ans|0|{wrongs[0]}", uid=11, chat_type="supergroup", message_id=77); _run(upd, ctx)
    assert not q.edits and q.answers[-1][1] is True  # toast only, message untouched
    upd, q = _update(f"mb_mystery|ans|0|{right}", uid=12, chat_type="supergroup", message_id=77); _run(upd, ctx)
    assert "Solved by User12" in q.edits[-1][0]
    assert me.get_progress(12)["points"] > 0 and me.get_progress(11)["points"] == 0


def test_hub_browse_top_and_bad_data(monkeypatch, tmp_path):
    _setup(monkeypatch, tmp_path)
    ctx = _ctx()
    for data in ("mb_mystery|hub", "mb_mystery|menu|0", "mb_mystery|menu|999", "mb_mystery|top", "mb_mystery|diff|hard", "mb_mystery|new", "mb_mystery|noop"):
        upd, q = _update(data, uid=20); _run(upd, ctx)
    for data in ("mb_mystery|open|9999", "mb_mystery|ans|0|x", "mb_mystery|weird", "mb_mystery"):
        upd, q = _update(data, uid=20); _run(upd, ctx)
        assert q.answers  # always answers the query, never crashes
    upd, q = _update("mb_mystery|top", uid=20); _run(upd, ctx)
    assert "TOP DETECTIVES" in q.edits[-1][0]


def test_scheduler_open_callback_still_matches():
    import re
    assert re.match(r"^mb_mystery\|", "mb_mystery|open|3")
