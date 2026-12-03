import os
import json

DATA_FILE = "data.json"


def load_data():
    if not os.path.exists(DATA_FILE):
        return {"users": {}, "guilds": {}}
    try:
        with open(DATA_FILE, "r", encoding="utf-8") as f:
            return json.load(f)
    except (json.JSONDecodeError, IOError):
        return {"users": {}, "guilds": {}}


def save_data(data):
    with open(DATA_FILE, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=4, ensure_ascii=False)


def get_user_data(data, user_id):
    uid = str(user_id)
    if "users" not in data:
        data["users"] = {}
    if uid not in data["users"]:
        data["users"][uid] = {
            "coins": 0,
            "last_daily": 0,
            "xp": 0,
            "level": 1
        }
    else:
        data["users"][uid].setdefault("coins", 0)
        data["users"][uid].setdefault("last_daily", 0)
        data["users"][uid].setdefault("xp", 0)
        data["users"][uid].setdefault("level", 1)
    return data["users"][uid]


def get_guild_data(data, guild_id):
    gid = str(guild_id)
    if "guilds" not in data:
        data["guilds"] = {}
    if gid not in data["guilds"]:
        data["guilds"][gid] = {
            "level_channel": None,
            "welcome_channel": None,
            "goodbye_channel": None
        }
    else:
        data["guilds"][gid].setdefault("level_channel", None)
        data["guilds"][gid].setdefault("welcome_channel", None)
        data["guilds"][gid].setdefault("goodbye_channel", None)
    return data["guilds"][gid]