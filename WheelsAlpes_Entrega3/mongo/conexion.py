import os, pathlib
from pymongo import MongoClient

def get_db():
    env = pathlib.Path(__file__).resolve().parent.parent / ".env"
    for line in env.read_text().splitlines():
        if "=" in line:
            k, v = line.split("=", 1); os.environ.setdefault(k.strip(), v.strip())
    client = MongoClient(os.environ["MONGO_URI"], serverSelectionTimeoutMS=15000)
    return client[os.environ.get("MONGO_DB", "proyecto")]
