import os
import asyncio
import aiokafka
import redis.asyncio as redis
import json
import sys
from pathlib import Path

sys.path.append(str(Path(__file__).parent))

try:
    from hipaa import HIPAAEnforcer
except ImportError:
    class HIPAAEnforcer:
        def __init__(self, encryption_key):
            self.encryption_key = encryption_key
        def audit_log(self, action, user_id, data):
            return {"timestamp": "now", "action": action}

async def main():
    print(" Compliance Audit Service Starting...")
    
    hipaa = HIPAAEnforcer(os.getenv("ENCRYPTION_KEY", "default-key-change-me"))
    
    # Wait for Kafka
    max_retries = 10
    for i in range(max_retries):
        try:
            consumer = aiokafka.AIOKafkaConsumer(
                "whatsapp.message.received",
                "refill.requested",
                bootstrap_servers=os.getenv("KAFKA_BOOTSTRAP_SERVERS", "kafka:9092"),
                group_id="compliance-audit"
            )
            await consumer.start()
            break
        except Exception as e:
            print(f"Waiting for Kafka... ({i+1}/{max_retries})")
            await asyncio.sleep(5)
    else:
        print("Failed to connect to Kafka")
        return
    
    redis_client = redis.from_url(f"redis://{os.getenv('REDIS_HOST', 'redis')}:{os.getenv('REDIS_PORT', 6379)}")
    
    print(" Compliance Audit Service Running")
    
    async for msg in consumer:
        print(f" Auditing: {msg.topic}")
        audit_entry = hipaa.audit_log(
            action=f"processed_{msg.topic}",
            user_id="system",
            data={"topic": msg.topic}
        )

if __name__ == "__main__":
    asyncio.run(main())
