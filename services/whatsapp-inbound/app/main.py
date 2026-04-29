import os
from fastapi import FastAPI, Request
import logging
import uvicorn

# Setup logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

app = FastAPI(title="WhatsApp Inbound Service")

@app.post("/webhook/whatsapp")
async def whatsapp_webhook(request: Request):
    try:
        payload = await request.json()
        logger.info(f"✅ Received webhook")
        return {"status": "ok", "message": "received"}
    except Exception as e:
        logger.error(f"❌ Error: {e}")
        return {"status": "error", "message": str(e)}

@app.get("/health")
async def health():
    return {"status": "healthy", "service": "whatsapp-inbound"}

@app.get("/")
async def root():
    return {"service": "WhatsApp Inbound", "status": "running"}

# This allows running directly with python
if __name__ == "__main__":
    uvicorn.run(app, host="0.0.0.0", port=8000)
