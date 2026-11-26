import group_analytics

def test_period_ranking_uses_correct_counters(monkeypatch):
    monkeypatch.setattr(group_analytics, "today_key", lambda: "2026-11-26")
    monkeypatch.setattr(group_analytics, "week_key", lambda: "2026-W47")
    monkeypatch.setattr(group_analytics, "month_key", lambda: "2026-11")
    data={"members":{
      "1":{"first_name":"A","messages":100,"daily":{"2026-11-26":2},"weekly":{"2026-W47":10},"monthly":{"2026-11":40}},
      "2":{"first_name":"B","messages":50,"daily":{"2026-11-26":8},"weekly":{"2026-W47":5},"monthly":{"2026-11":20}}
    }}
    monkeypatch.setattr(group_analytics, "get_group", lambda chat_id: data)
    assert group_analytics.get_top_members(-100,period="today")[0]["user_id"]=="2"
    assert group_analytics.get_top_members(-100,period="week")[0]["user_id"]=="1"
    assert group_analytics.get_top_members(-100,period="month")[0]["user_id"]=="1"
    assert group_analytics.get_top_members(-100,period="all")[0]["user_id"]=="1"
