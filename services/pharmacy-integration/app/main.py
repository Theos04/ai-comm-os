import os
import asyncio
import aiokafka
import redis.asyncio as redis
import json
import sys
from pathlib import Path

# Add the app directory to path so connectors can be found
sys.path.append(str(Path(__file__).parent))

try:
    from connectors.pioneerrx import PioneerRxConnector
except ImportError:
    # Fallback if connectors module not found
    class PioneerRxConnector:
        def __init__(self, api_key, endpoint):
            self.api_key = api_key
            self.endpoint = endpoint
        
        async def check_refill_eligibility(self, prescription_id):
            return {"eligible": True, "refills_remaining": 3}
        
        async def submit_refill_request(self, prescription_id, patient_id):
            return {"status": "submitted", "request_id": "REQ123"}

async def main():
    print(" Pharmacy Integration Service Starting...")
    
    # Initialize PioneerRx connector
    pioneerrx = PioneerRxConnector(
        api_key=os.getenv("PIONEERRX_API_KEY", "test-key"),
        endpoint=os.getenv("PIONEERRX_ENDPOINT", "https://api.pioneerrx.com")
    )
    
    # Wait for Kafka to be ready
    max_retries = 10
    for i in range(max_retries):
        try:
            consumer = aiokafka.AIOKafkaConsumer(
                "refill.requested",
                bootstrap_servers=os.getenv("KAFKA_BOOTSTRAP_SERVERS", "kafka:9092"),
                group_id="pharmacy-integration"
            )
            await consumer.start()
            
            producer = aiokafka.AIOKafkaProducer(
                bootstrap_servers=os.getenv("KAFKA_BOOTSTRAP_SERVERS", "kafka:9092")
            )
            await producer.start()
            break
        except Exception as e:
            print(f"Waiting for Kafka... ({i+1}/{max_retries})")
            await asyncio.sleep(5)
    else:
        print("Failed to connect to Kafka after retries")
        return
    
    print(" Pharmacy Integration Service Running")
    
    async for msg in consumer:
        print(f" Processing refill request")
        response = {
            "status": "received",
            "pharmacy": "PioneerRx",
            "timestamp": asyncio.get_event_loop().time()
        }
        await producer.send("refill.processed", json.dumps(response).encode())

if __name__ == "__main__":
    asyncio.run(main())
