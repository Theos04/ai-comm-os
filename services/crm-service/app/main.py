import os
import json
import uuid
import re
import pandas as pd
from datetime import datetime
from typing import List, Optional
from fastapi import FastAPI, Request, File, UploadFile, HTTPException, Query
from fastapi.responses import JSONResponse, FileResponse
from pymongo import MongoClient
from aiokafka import AIOKafkaProducer
import tempfile
from werkzeug.utils import secure_filename
import io

app = FastAPI(title="CRM Service")

# ==================== CONFIG ====================
MONGO_URI = os.getenv("MONGO_URI", "mongodb://mongodb:27017/")
MONGO_DB_NAME = os.getenv("MONGO_DB_NAME", "whatsapp_bot_db")
KAFKA_BOOTSTRAP_SERVERS = os.getenv("KAFKA_BOOTSTRAP_SERVERS", "kafka:9092")

# Kafka Topics
TOPIC_MESSAGES = 'whatsapp_messages'
TOPIC_PERSONAS = 'whatsapp_personas'
TOPIC_LEADS = 'whatsapp_leads'

# Global clients
mongo_client = None
db_connections = {}
kafka_producer = None

# ==================== MONGODB INITIALIZATION ====================
def create_collection_indexes(db_key, collection_name, collection):
    try:
        if db_key == "core" and collection_name == "customers":
            collection.create_index("customer_id", unique=True)
            collection.create_index("phone", unique=True)
            collection.create_index([("name", "text")])
            collection.create_index("category")
            collection.create_index("created_at")
    except Exception as e:
        print(f"⚠️ Index creation failed for {db_key}.{collection_name}: {e}")

import asyncio

@app.on_event("startup")
async def startup_event():
    global mongo_client, db_connections, kafka_producer
    
    # MongoDB setup with retries
    system_databases = {
        "core": {
            "name": MONGO_DB_NAME,
            "collections": ["customers", "contacts", "import_logs", "system_config"]
        },
        "whatsapp_chat": {
            "name": "whatsapp_chat_db",
            "collections": ["messages", "conversations"]
        }
    }
    
    for attempt in range(5):
        try:
            mongo_client = MongoClient(MONGO_URI, serverSelectionTimeoutMS=5000)
            mongo_client.server_info() # Test connection
            for db_key, db_config in system_databases.items():
                db_obj = mongo_client[db_config["name"]]
                db_connections[db_key] = {"db": db_obj, "collections": {}}
                for coll_name in db_config["collections"]:
                    coll_obj = db_obj[coll_name]
                    db_connections[db_key]["collections"][coll_name] = coll_obj
                    create_collection_indexes(db_key, coll_name, coll_obj)
            print("✅ MongoDB initialized")
            break
        except Exception as e:
            print(f"⚠️ MongoDB connection attempt {attempt+1} failed: {e}")
            await asyncio.sleep(5)

    # Kafka setup with retries
    for attempt in range(10):
        try:
            kafka_producer = AIOKafkaProducer(bootstrap_servers=KAFKA_BOOTSTRAP_SERVERS)
            await kafka_producer.start()
            print("✅ Kafka producer started")
            break
        except Exception as e:
            print(f"⚠️ Kafka producer search attempt {attempt+1} failed: {e}")
            await asyncio.sleep(5)

@app.on_event("shutdown")
async def shutdown_event():
    if kafka_producer:
        await kafka_producer.stop()
    if mongo_client:
        mongo_client.close()

# ==================== ROBUST EXCEL IMPORTER ====================
class RobustExcelImporter:
    @staticmethod
    def clean_phone_number(phone_raw):
        if pd.isna(phone_raw): return None
        phone_clean = re.sub(r'\D', '', str(phone_raw))
        if len(phone_clean) >= 10:
            return phone_clean[-10:]
        return phone_clean if len(phone_clean) > 0 else None

    @staticmethod
    def categorize_business(name):
        if not name: return "other"
        name_lower = str(name).lower()
        categories = {
            "medical": ["medical", "clinic", "hospital", "pharmacy", "health", "dr."],
            "store": ["store", "shop", "mart", "supermarket"],
            "restaurant": ["restaurant", "hotel", "cafe", "food"]
        }
        for cat, keywords in categories.items():
            if any(k in name_lower for k in keywords): return cat
        return "other"

# ==================== API ENDPOINTS ====================
@app.get("/health")
async def health():
    return {"status": "healthy", "service": "crm-service"}

@app.get("/api/customers")
async def get_customers(page: int = 1, limit: int = 50, search: str = "", category: str = ""):
    if "core" not in db_connections:
        raise HTTPException(status_code=500, detail="Database not ready")
    
    coll = db_connections["core"]["collections"]["customers"]
    query = {}
    if search:
        query["$or"] = [
            {"name": {"$regex": search, "$options": "i"}},
            {"phone": {"$regex": search, "$options": "i"}}
        ]
    if category:
        query["category"] = category
        
    total = coll.count_documents(query)
    customers = list(coll.find(query).sort("created_at", -1).skip((page-1)*limit).limit(limit))
    
    for c in customers:
        c["_id"] = str(c["_id"])
        
    return {
        "success": True,
        "customers": customers,
        "total": total,
        "page": page,
        "total_pages": (total + limit - 1) // limit
    }

@app.post("/api/customers/import")
async def import_customers(file: UploadFile = File(...)):
    if not file.filename.endswith(('.xlsx', '.xls')):
        raise HTTPException(status_code=400, detail="Only Excel files supported")
    
    content = await file.read()
    df = pd.read_excel(io.BytesIO(content))
    
    # Logic simplified for brevity, following app_enhanced.py pattern
    # Finding columns (assuming first for name, second for phone if not named)
    name_col = next((c for c in df.columns if 'name' in str(c).lower()), df.columns[0])
    phone_col = next((c for c in df.columns if 'phone' in str(c).lower() or 'number' in str(c).lower()), df.columns[1] if len(df.columns) > 1 else df.columns[0])
    
    coll = db_connections["core"]["collections"]["customers"]
    imported = 0
    skipped = 0
    
    for _, row in df.iterrows():
        name = str(row[name_col]).strip()
        phone = RobustExcelImporter.clean_phone_number(row[phone_col])
        
        if not name or not phone:
            skipped += 1
            continue
            
        if coll.find_one({"phone": phone}):
            skipped += 1
            continue
            
        doc = {
            "customer_id": str(uuid.uuid4()),
            "name": name,
            "phone": phone,
            "category": RobustExcelImporter.categorize_business(name),
            "created_at": datetime.now(),
            "status": "active"
        }
        coll.insert_one(doc)
        imported += 1
        
    return {"success": True, "imported": imported, "skipped": skipped}

@app.get("/api/customers/stats")
async def get_stats():
    coll = db_connections["core"]["collections"]["customers"]
    total = coll.count_documents({})
    pipeline = [{"$group": {"_id": "$category", "count": {"$sum": 1}}}]
    categories = list(coll.aggregate(pipeline))
    return {"success": True, "total": total, "categories": categories}
