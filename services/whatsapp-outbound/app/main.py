import os
import asyncio
import aiokafka

async def main():
    print("📤 WhatsApp Outbound Service Starting...")
    
    max_retries = 10
    for i in range(max_retries):
        try:
            consumer = aiokafka.AIOKafkaConsumer(
                "whatsapp.message.send",
                bootstrap_servers=os.getenv("KAFKA_BOOTSTRAP_SERVERS", "kafka:9092"),
                group_id="whatsapp-outbound"
            )
            await consumer.start()
            break
        except Exception as e:
            print(f"Waiting for Kafka... ({i+1}/{max_retries})")
            await asyncio.sleep(5)
    else:
        print("Failed to connect to Kafka")
        return
    
    print("✅ WhatsApp Outbound Service Running")
    async for msg in consumer:
        print(f"📨 Would send: {msg.value}")

if __name__ == "__main__":
    asyncio.run(main())
