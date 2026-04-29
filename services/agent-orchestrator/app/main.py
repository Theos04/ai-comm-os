import os
import asyncio
import aiokafka
import json
from datetime import datetime
from .ai_pipeline import AIPipeline
from .ai_event_system import AIEventSystem
from .multi_database import MultiDatabaseManager

# Configuration
MONGO_URI = os.getenv("MONGO_URI", "mongodb://mongodb:27017/")
KAFKA_BOOTSTRAP_SERVERS = os.getenv("KAFKA_BOOTSTRAP_SERVERS", "kafka:9092")

MONGODB_CONFIG = {
    'host': 'mongodb',
    'port': 27017,
    'databases': {
        'core': 'whatsapp_core',
        'whatsapp': 'whatsapp_chats',
        'products': 'product_catalog',
        'financial': 'financial_data',
        'communication': 'communication_logs',
        'analytics': 'ai_analytics'
    }
}

async def main():
    print("🤖 Agent Orchestrator Starting...")
    
    # Initialize AI components
    ai_pipeline = AIPipeline()
    db_manager = MultiDatabaseManager(MONGODB_CONFIG)
    
    max_retries = 10
    producer = None
    consumer = None
    
    for i in range(max_retries):
        try:
            producer = aiokafka.AIOKafkaProducer(bootstrap_servers=KAFKA_BOOTSTRAP_SERVERS)
            await producer.start()
            
            consumer = aiokafka.AIOKafkaConsumer(
                "whatsapp_raw_messages",
                bootstrap_servers=KAFKA_BOOTSTRAP_SERVERS,
                group_id="agent-orchestrator"
            )
            await consumer.start()
            
            print("✅ Connected to Kafka")
            break
        except Exception as e:
            print(f"Waiting for Kafka... ({i+1}/{max_retries}): {e}")
            await asyncio.sleep(5)
    else:
        print("Failed to connect to Kafka")
        return

    event_system = AIEventSystem(producer)
    print("✅ Agent Orchestrator Running")
    
    try:
        async for msg in consumer:
            try:
                data = json.loads(msg.value.decode('utf-8'))
                phone_number = msg.key.decode('utf-8') if msg.key else "unknown"
                messages = data.get('messages', [])
                uid = data.get('uid', 'unknown')
                
                print(f"🧠 Analyzing messages from {phone_number}...")
                
                # Run AI analysis
                ai_analysis = ai_pipeline.analyze_conversation_thread(messages)
                
                # Save to databases
                db_manager.save_conversation(uid, phone_number, messages, ai_analysis)
                
                # Trigger actions based on analysis
                if ai_analysis.get('recommended_actions'):
                    for action in ai_analysis['recommended_actions']:
                        print(f"⚡ AI Recommended Action: {action.get('action')}")
                        # In a real app, you'd route this to the appropriate handler
                        await producer.send("whatsapp_analyzed_messages", json.dumps({
                            "uid": uid,
                            "phone": phone_number,
                            "analysis": ai_analysis,
                            "action": action
                        }).encode())
                
            except Exception as e:
                print(f"❌ Error processing message: {e}")
                
    finally:
        await consumer.stop()
        await producer.stop()

if __name__ == "__main__":
    asyncio.run(main())

