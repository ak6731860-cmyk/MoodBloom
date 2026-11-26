import character_system as cs


def test_positive_phrase_awards_once_per_day(tmp_path, monkeypatch):
    monkeypatch.setattr(cs, "DATA", tmp_path / "profiles.json")
    first = cs.observe_message(100, "Tester", "Thank you for helping")
    duplicate = cs.observe_message(100, "Tester", "Thank you again")
    assert first["points"] == 5
    assert duplicate is None
    assert cs.get_profile(100)["xp"] == 5


def test_daily_positive_cap(tmp_path, monkeypatch):
    monkeypatch.setattr(cs, "DATA", tmp_path / "profiles.json")
    phrases = ["Thank you", "Please", "Good morning", "Take care", "Sorry", "Appreciate", "Grateful"]
    results = [cs.observe_message(101, "Tester", phrase) for phrase in phrases]
    assert sum(1 for item in results if item) == 6
    assert cs.get_profile(101)["xp"] == 30


def test_negative_phrase_deducts_but_never_below_zero(tmp_path, monkeypatch):
    monkeypatch.setattr(cs, "DATA", tmp_path / "profiles.json")
    result = cs.observe_message(102, "Tester", "You are an idiot")
    assert result["points"] == -3
    assert cs.get_profile(102)["xp"] == 0


def test_card_is_png_and_keeps_stylized_unicode_name(tmp_path, monkeypatch):
    monkeypatch.setattr(cs, "DATA", tmp_path / "profiles.json")
    fancy = "꧁༺ 𝓐𝓷𝓴𝓲𝓽 ✦ ᴷᴵᴺᴳ ♛ ༻꧂"
    output = cs.render_card(103, fancy)
    assert output.getvalue().startswith(b"\x89PNG\r\n\x1a\n")
    assert cs.get_profile(103)["name"] == fancy
