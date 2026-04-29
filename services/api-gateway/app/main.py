import os
from fastapi import FastAPI
import aiokafka
import redis.asyncio as redis

app = FastAPI(title="API Gateway")

kafka_producer = None
redis_client = None

@app.on_event("startup")
async def startup():
    global kafka_producer, redis_client
    kafka_producer = aiokafka.AIOKafkaProducer(
        bootstrap_servers=os.getenv("KAFKA_BOOTSTRAP_SERVERS", "localhost:9092")
    )
    await kafka_producer.start()
    
    redis_client = redis.from_url(f"redis://{os.getenv('REDIS_HOST', 'localhost')}:{os.getenv('REDIS_PORT', 6379)}")

@app.get("/health")
async def health():
    return {"status": "healthy", "service": "api-gateway"}

@app.get("/")
async def root():
    return {"message": "AI Comm OS API Gateway", "version": "1.0.0"}
