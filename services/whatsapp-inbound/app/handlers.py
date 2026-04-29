import json
import hashlib
from datetime import datetime

async def process_whatsapp_message(payload, kafka_producer, redis_client):
    # Extract message data
    message = {
        "message_id": payload.get("entry")[0]["changes"][0]["value"]["messages"][0]["id"],
        "sender_id": payload.get("entry")[0]["changes"][0]["value"]["contacts"][0]["wa_id"],
        "content": payload.get("entry")[0]["changes"][0]["value"]["messages"][0]["text"]["body"],
        "timestamp": datetime.utcnow().isoformat()
    }
    
    # Check for duplicates (idempotency)
    message_hash = hashlib.sha256(json.dumps(message).encode()).hexdigest()
    if await redis_client.get(f"processed:{message_hash}"):
        return  # Already processed
    
    # Publish to Kafka
    await kafka_producer.send(
        "whatsapp.message.received",
        json.dumps(message).encode()
    )
    
    # Store in redis to prevent duplicates
    await redis_client.setex(f"processed:{message_hash}", 3600, "1")