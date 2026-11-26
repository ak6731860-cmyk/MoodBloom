"""MoodBloom World: group-only cooperative magical garden."""
from __future__ import annotations
import json, os, tempfile, threading, uuid, random
from datetime import datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

BASE = Path(__file__).resolve().parent
DATA_DIR = BASE / "data"
DATA_FILE = DATA_DIR / "group_world.json"
TZ = ZoneInfo("Asia/Kolkata")
_LOCK = threading.RLock()

SEEDS = {
    "daisy": {"name":"Daisy", "emoji":"🌼", "cost":20, "grow_minutes":30, "rarity":"Common"},
    "sakura": {"name":"Sakura", "emoji":"🌸", "cost":45, "grow_minutes":90, "rarity":"Uncommon"},
    "moonflower": {"name":"Moonflower", "emoji":"🌙", "cost":100, "grow_minutes":240, "rarity":"Rare"},
    "crystal_rose": {"name":"Crystal Rose", "emoji":"💎", "cost":180, "grow_minutes":480, "rarity":"Epic"},
    "eternal_bloom": {"name":"Eternal Bloom", "emoji":"✨", "cost":350, "grow_minutes":720, "rarity":"Legendary"},
}
RARITY = [("Common",55),("Uncommon",25),("Rare",13),("Epic",5),("Legendary",2)]
FLOWERS = {
    "Common":[("Daisy","🌼"),("Bluebell","🪻"),("Clover","🍀")],
    "Uncommon":[("Sakura","🌸"),("Lavender","💜"),("Sunpetal","🌻")],
    "Rare":[("Moonflower","🌙"),("Stardrop","⭐"),("Dream Lily","🪷")],
    "Epic":[("Crystal Rose","💎"),("Aurora Orchid","🪻"),("Celestial Iris","🌺")],
    "Legendary":[("Eternal Bloom","✨"),("Lunar Crown","🌕"),("Phoenix Blossom","🔥")],
}
DAILY_LIMITS = {"water":5, "plant":3, "harvest":5}

def _now():
    return datetime.now(TZ)

def _read():
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    if not DATA_FILE.exists():
        return {"version":1,"groups":{}}
    try:
        data=json.loads(DATA_FILE.read_text(encoding="utf-8"))
        if not isinstance(data,dict): raise ValueError("invalid root")
        data.setdefault("groups",{})
        return data
    except Exception:
        # Keep a damaged file for recovery rather than overwriting it.
        backup=DATA_FILE.with_suffix(".corrupt.json")
        try: DATA_FILE.replace(backup)
        except Exception: pass
        return {"version":1,"groups":{}}

def _write(data):
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    fd,tmp=tempfile.mkstemp(prefix="group_world_",suffix=".tmp",dir=str(DATA_DIR))
    try:
        with os.fdopen(fd,"w",encoding="utf-8") as f:
            json.dump(data,f,ensure_ascii=False,separators=(",",":"))
            f.flush(); os.fsync(f.fileno())
        os.replace(tmp,DATA_FILE)
    finally:
        try:
            if os.path.exists(tmp): os.unlink(tmp)
        except OSError: pass

def _group(data, chat_id, title="Your Group"):
    gid=str(chat_id)
    g=data["groups"].setdefault(gid,{
        "title":str(title or "Your Group"),"enabled":True,"level":1,"xp":0,
        "petals":100,"members":{},"plants":[],"collection":{},"quests":{},
        "created_at":_now().isoformat(),"updated_at":_now().isoformat(),
        "contributions":0,"decorations":["🌙 Crescent Moon"]
    })
    g["title"]=str(title or g.get("title") or "Your Group")
    if isinstance(g.get("quests"), dict):
        cutoff=(_now().date()-timedelta(days=30)).isoformat()
        current_week="week:"+_now().strftime("%Y-W%W")
        g["quests"]={k:v for k,v in g["quests"].items() if str(k)>=cutoff or str(k)==current_week}
    for key,default in (("members",{}),("plants",[]),("collection",{}),("quests",{}),("decorations",[])):
        if not isinstance(g.get(key),type(default)): g[key]=default
    return g

def _member(g,user_id,name="Gardener"):
    uid=str(user_id)
    m=g["members"].setdefault(uid,{"name":str(name or "Gardener"),"contribution":0,"petals_earned":0,"flowers_planted":0,"flowers_harvested":0,"daily":{}})
    m["name"]=str(name or m.get("name") or "Gardener")[:64]
    if not isinstance(m.get("daily"),dict): m["daily"]={}
    return m

def _action(m, action):
    day=_now().date().isoformat()
    daily=m["daily"].setdefault(day,{})
    count=int(daily.get(action,0))
    if count >= DAILY_LIMITS[action]: return False
    daily[action]=count+1
    return True

def _award(g,m,petals=0,xp=0,contribution=0):
    g["petals"]=max(0,int(g.get("petals",0))+int(petals))
    g["xp"]=max(0,int(g.get("xp",0))+int(xp))
    m["petals_earned"]=int(m.get("petals_earned",0))+max(0,int(petals))
    m["contribution"]=int(m.get("contribution",0))+max(0,int(contribution))
    g["contributions"]=int(g.get("contributions",0))+max(0,int(contribution))
    leveled=[]
    while True:
        level=int(g.get("level",1))
        need=100 if level<=5 else 250 if level<=10 else 450 if level<=15 else 700 if level<=20 else 1000
        if int(g["xp"]) < need: break
        g["xp"]-=need; g["level"]=level+1; g["petals"]+=25
        leveled.append(level+1)
    g["updated_at"]=_now().isoformat()
    return leveled

def snapshot(chat_id,title="Your Group"):
    with _LOCK:
        d=_read(); g=_group(d,chat_id,title); _write(d)
        members=sorted(g["members"].items(),key=lambda kv:int(kv[1].get("contribution",0)),reverse=True)
        need=100 if g["level"]<=5 else 250 if g["level"]<=10 else 450 if g["level"]<=15 else 700 if g["level"]<=20 else 1000
        return {"title":g["title"],"enabled":g.get("enabled",True),"level":g["level"],"xp":g["xp"],"next_xp":need,"petals":g["petals"],"members":len(g["members"]),"flowers":sum(g["collection"].values()),"plants":len(g["plants"]),"top":members[:5],"quests":g["quests"]}

def plant(chat_id,user_id,name,seed_key,title="Your Group"):
    seed=SEEDS.get(seed_key)
    if not seed: return {"ok":False,"error":"Unknown seed."}
    with _LOCK:
        d=_read(); g=_group(d,chat_id,title); m=_member(g,user_id,name)
        if not g.get("enabled",True): return {"ok":False,"error":"Garden is paused by an admin."}
        if int(g["petals"]) < seed["cost"]:
            return {"ok":False,"error":"Not enough shared petals."}
        if not _action(m,"plant"):
            return {"ok":False,"error":"Daily planting limit reached (3)."}
        g["petals"]-=seed["cost"]
        now=_now()
        plant={"id":uuid.uuid4().hex[:10],"owner":str(user_id),"owner_name":m["name"],"seed":seed_key,"seed_name":seed["name"],"emoji":seed["emoji"],"planted_at":now.isoformat(),"ready_at":(now+timedelta(minutes=seed["grow_minutes"])).isoformat(),"watered_by":[]}
        g["plants"].append(plant); m["flowers_planted"]+=1
        levels=_award(g,m,petals=0,xp=5,contribution=5); _write(d)
        return {"ok":True,"plant":plant,"levels":levels,"balance":g["petals"]}

def water(chat_id,user_id,name,plant_id=None,title="Your Group"):
    with _LOCK:
        d=_read(); g=_group(d,chat_id,title); m=_member(g,user_id,name)
        if not g.get("enabled", True): return {"ok":False,"error":"Garden is paused by an admin."}
        candidates=[p for p in g["plants"] if (not plant_id or p["id"]==plant_id) and str(user_id) not in p.get("watered_by",[])]
        if not candidates:
            if g["plants"]: return {"ok":False,"error":"You have already watered every growing plant. Let another member help, or plant another seed."}
            return {"ok":False,"error":"No plant found. Plant a seed first."}
        if not _action(m,"water"):
            return {"ok":False,"error":"Daily watering limit reached (5)."}
        p=min(candidates,key=lambda item:item.get("ready_at",""))
        p.setdefault("watered_by",[])
        p["watered_by"].append(str(user_id))
        # Each distinct member watering a plant shortens its wait by 10 minutes.
        ready=datetime.fromisoformat(p["ready_at"])
        p["ready_at"]=max(_now(),ready-timedelta(minutes=10)).isoformat()
        levels=_award(g,m,petals=5,xp=5,contribution=5); _write(d)
        return {"ok":True,"plant":p,"levels":levels,"petals":g["petals"]}

def harvest(chat_id,user_id,name,plant_id=None,title="Your Group"):
    with _LOCK:
        d=_read(); g=_group(d,chat_id,title); m=_member(g,user_id,name)
        if not g.get("enabled", True): return {"ok":False,"error":"Garden is paused by an admin."}
        now=_now()
        candidates=[p for p in g["plants"] if (not plant_id or p["id"]==plant_id) and datetime.fromisoformat(p["ready_at"])<=now]
        if not candidates:
            return {"ok":False,"error":"No flowers are ready yet. Check back after they grow."}
        if not _action(m,"harvest"):
            return {"ok":False,"error":"Daily harvest limit reached (5)."}
        p=candidates[0]; g["plants"].remove(p)
        rarity=random.choices([x[0] for x in RARITY],weights=[x[1] for x in RARITY],k=1)[0]
        flower,emoji=random.choice(FLOWERS[rarity])
        key=f"{rarity}:{flower}"; g["collection"][key]=int(g["collection"].get(key,0))+1
        m["flowers_harvested"]+=1
        levels=_award(g,m,petals=8,xp=8,contribution=8); _write(d)
        return {"ok":True,"flower":flower,"emoji":emoji,"rarity":rarity,"levels":levels,"petals":g["petals"]}

def quest_status(chat_id,title="Your Group"):
    with _LOCK:
        d=_read(); g=_group(d,chat_id,title)
        day=_now().date().isoformat()
        q=g["quests"].get(day)
        if not q:
            q={"date":day,"targets":{"water":10,"plant":5,"harvest":3},"progress":{"water":0,"plant":0,"harvest":0},"claimed":False}
            g["quests"][day]=q; _write(d)
        return json.loads(json.dumps(q))

def collection(chat_id,title="Your Group"):
    with _LOCK:
        d=_read(); g=_group(d,chat_id,title); _write(d)
        return dict(g["collection"])

def member_rank(chat_id,user_id,title="Your Group"):
    with _LOCK:
        d=_read(); g=_group(d,chat_id,title)
        rows=sorted(g["members"].items(),key=lambda kv:int(kv[1].get("contribution",0)),reverse=True)
        for i,(uid,m) in enumerate(rows,1):
            if uid==str(user_id): return {"rank":i,"total":len(rows),"contribution":m.get("contribution",0),"petals_earned":m.get("petals_earned",0)}
        return {"rank":None,"total":len(rows),"contribution":0,"petals_earned":0}

def leaderboard(chat_id,title="Your Group"):
    return snapshot(chat_id,title)["top"]

def record_quest_progress(chat_id,action,title="Your Group"):
    if action not in ("water","plant","harvest"): return
    with _LOCK:
        d=_read(); g=_group(d,chat_id,title)
        day=_now().date().isoformat()
        q=g["quests"].setdefault(day,{"date":day,"targets":{"water":10,"plant":5,"harvest":3},"progress":{"water":0,"plant":0,"harvest":0},"claimed":False})
        q["progress"][action]=min(q["targets"][action],int(q["progress"].get(action,0))+1)
        week=_now().strftime("%Y-W%W")
        w=g["quests"].setdefault("week:"+week,{"date":week,"targets":{"water":50,"plant":20,"harvest":10},"progress":{"water":0,"plant":0,"harvest":0},"claimed":False})
        w["progress"][action]=min(w["targets"][action],int(w["progress"].get(action,0))+1)
        _write(d)

def weekly_quest_status(chat_id,title="Your Group"):
    with _LOCK:
        d=_read(); g=_group(d,chat_id,title)
        week=_now().strftime("%Y-W%W")
        key="week:"+week
        q=g["quests"].get(key)
        if not q:
            q={"date":week,"targets":{"water":50,"plant":20,"harvest":10},"progress":{"water":0,"plant":0,"harvest":0},"claimed":False}
            g["quests"][key]=q; _write(d)
        return json.loads(json.dumps(q))

def claim_weekly_quest(chat_id,user_id,name,title="Your Group"):
    with _LOCK:
        d=_read(); g=_group(d,chat_id,title); m=_member(g,user_id,name)
        week=_now().strftime("%Y-W%W"); key="week:"+week
        q=g["quests"].setdefault(key,{"date":week,"targets":{"water":50,"plant":20,"harvest":10},"progress":{"water":0,"plant":0,"harvest":0},"claimed":False})
        if q["claimed"]: return {"ok":False,"error":"This week's reward has already been claimed."}
        if any(q["progress"].get(k,0)<v for k,v in q["targets"].items()): return {"ok":False,"error":"The weekly objectives are not complete yet."}
        q["claimed"]=True; levels=_award(g,m,petals=120,xp=180,contribution=25); _write(d)
        return {"ok":True,"levels":levels,"petals":g["petals"]}

def claim_quest(chat_id,user_id,name,title="Your Group"):
    with _LOCK:
        d=_read(); g=_group(d,chat_id,title); m=_member(g,user_id,name)
        day=_now().date().isoformat()
        q=g["quests"].setdefault(day,{"date":day,"targets":{"water":10,"plant":5,"harvest":3},"progress":{"water":0,"plant":0,"harvest":0},"claimed":False})
        if q["claimed"]: return {"ok":False,"error":"Today's group quest reward has already been claimed."}
        if any(q["progress"].get(k,0)<v for k,v in q["targets"].items()): return {"ok":False,"error":"The group has not completed all three objectives yet."}
        q["claimed"]=True; levels=_award(g,m,petals=40,xp=60,contribution=10); _write(d)
        return {"ok":True,"levels":levels,"petals":g["petals"]}

def toggle(chat_id,enabled,title="Your Group"):
    with _LOCK:
        d=_read(); g=_group(d,chat_id,title); g["enabled"]=bool(enabled); _write(d)
        return g["enabled"]
