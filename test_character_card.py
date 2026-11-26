import character_card

def test_character_card_empty(monkeypatch):
    monkeypatch.setattr(character_card.database, "get_user_history", lambda uid: [])
    card=character_card.build_character_card(1)
    assert not card["has_data"]

def test_character_card_uses_saved_mood_history(monkeypatch):
    history=[{"mood":"happy","date":"2026-11-25"},{"mood":"happy","date":"2026-11-26"},{"mood":"tired","date":"2026-11-26"}]
    monkeypatch.setattr(character_card.database, "get_user_history", lambda uid: history)
    monkeypatch.setattr(character_card.database, "get_user_profile", lambda uid: {"level":3})
    card=character_card.build_character_card(1)
    assert card["dominant"]=="happy"
    assert card["total"]==3
    assert "not a psychological assessment" in character_card.format_card(card).lower()
