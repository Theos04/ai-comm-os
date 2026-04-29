from fastapi import FastAPI, BackgroundTasks, HTTPException
import os
import redis
import json
import asyncio
from typing import Optional
from pydantic import BaseModel
from .browser_controller import BrowserController
from .bot_logic import BotLogic
from .config import Config

app = FastAPI(title="Bot Manager Service")

# Redis for state management
redis_client = redis.Redis(
    host=Config.REDIS_HOST,
    port=Config.REDIS_PORT,
    db=0,
    decode_responses=True
)

browser_controller = BrowserController()
bot_logic = BotLogic(redis_client, browser_controller)

class BotCommand(BaseModel):
    bot_type: str  # "ai" or "bulky"
    action: str    # "start", "stop", "pause", "resume"

@app.get("/status/{bot_type}")
async def get_status(bot_type: str):
    state = redis_client.hgetall(f"bot:{bot_type}:state")
    if not state:
        return {"status": "inactive", "current_index": 0, "total_sent": 0}
    return state

@app.post("/control")
async def control_bot(command: BotCommand, background_tasks: BackgroundTasks):
    if command.action == "start":
        background_tasks.add_task(bot_logic.run_bot, command.bot_type)
        return {"message": f"{command.bot_type} bot started"}
    
    elif command.action == "stop":
        background_tasks.add_task(bot_logic.stop_bot, command.bot_type)
        return {"message": f"{command.bot_type} bot stopping"}
    
    elif command.action == "pause":
        redis_client.hset(f"bot:{command.bot_type}:state", "paused", "true")
        return {"message": f"{command.bot_type} bot paused"}
    
    elif command.action == "resume":
        redis_client.hset(f"bot:{command.bot_type}:state", "paused", "false")
        return {"message": f"{command.bot_type} bot resumed"}
    
    raise HTTPException(status_code=400, detail="Invalid action")

@app.post("/extract-unreads/{bot_type}")
async def extract_unreads(bot_type: str, background_tasks: BackgroundTasks):
    background_tasks.add_task(bot_logic.extract_unread_messages, bot_type)
    return {"message": f"Unread extraction started for {bot_type}"}

@app.on_event("startup")
async def startup_event():
    pass

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)
