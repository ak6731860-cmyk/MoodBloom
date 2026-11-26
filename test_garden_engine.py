import garden_engine as world

def test_garden_create_plant_water_harvest(tmp_path, monkeypatch):
    monkeypatch.setattr(world, "DATA_DIR", tmp_path)
    monkeypatch.setattr(world, "DATA_FILE", tmp_path / "group_world.json")
    snap = world.snapshot(-1001, "Test Garden")
    assert snap["level"] == 1
    assert snap["petals"] == 100
    planted = world.plant(-1001, 123, "Ankit", "daisy", "Test Garden")
    assert planted["ok"]
    assert planted["balance"] == 80
    watered = world.water(-1001, 456, "Friend", title="Test Garden")
    assert watered["ok"]
    assert watered["petals"] == 85
    assert world.snapshot(-1002, "Other Group")["petals"] == 100

def test_plant_limits_and_shared_balance(tmp_path, monkeypatch):
    monkeypatch.setattr(world, "DATA_DIR", tmp_path)
    monkeypatch.setattr(world, "DATA_FILE", tmp_path / "group_world.json")
    for i in range(3):
        result = world.plant(-1001, 1, "Gardener", "daisy", "Test")
        assert result["ok"]
    result = world.plant(-1001, 1, "Gardener", "daisy", "Test")
    assert not result["ok"]
    assert "limit" in result["error"].lower()

def test_quest_reward_only_once(tmp_path, monkeypatch):
    monkeypatch.setattr(world, "DATA_DIR", tmp_path)
    monkeypatch.setattr(world, "DATA_FILE", tmp_path / "group_world.json")
    world.quest_status(-1001, "Test")
    with world._LOCK:
        data=world._read()
        q=data["groups"]["-1001"]["quests"][world._now().date().isoformat()]
        q["progress"]={"water":10,"plant":5,"harvest":3}
        world._write(data)
    first=world.claim_quest(-1001,1,"Gardener","Test")
    second=world.claim_quest(-1001,2,"Friend","Test")
    assert first["ok"]
    assert not second["ok"]
