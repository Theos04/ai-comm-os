import os
import asyncio
import aiokafka
import socket
import time

async def test_kafka_connection():
    print("🔍 Testing Kafka connection...")
    
    # First test DNS resolution
    try:
        ip = socket.gethostbyname("kafka")
        print(f"✅ DNS resolved: kafka -> {ip}")
    except Exception as e:
        print(f"❌ DNS resolution failed: {e}")
        return False
    
    # Try to connect
    bootstrap = os.getenv("KAFKA_BOOTSTRAP_SERVERS", "kafka:9092")
    print(f"📡 Connecting to {bootstrap}")
    
    for i in range(10):
        try:
            producer = aiokafka.AIOKafkaProducer(
                bootstrap_servers=bootstrap,
                request_timeout_ms=5000
            )
            await producer.start()
            await producer.stop()
            print("✅ Successfully connected to Kafka!")
            
            # List topics
            consumer = aiokafka.AIOKafkaConsumer(
                bootstrap_servers=bootstrap
            )
            await consumer.start()
            topics = await consumer.topics()
            await consumer.stop()
            print(f"📋 Available topics: {topics}")
            return True
        except Exception as e:
            print(f"⏳ Attempt {i+1}/10 failed: {type(e).__name__}")
            await asyncio.sleep(3)
    
    print("❌ Failed to connect to Kafka after 10 attempts")
    return False

async def main():
    print("🚀 Kafka Test Service Starting")
    result = await test_kafka_connection()
    if result:
        print("✅ TEST PASSED - Kafka is accessible!")
    else:
        print("❌ TEST FAILED - Cannot connect to Kafka")

if __name__ == "__main__":
    asyncio.run(main())
