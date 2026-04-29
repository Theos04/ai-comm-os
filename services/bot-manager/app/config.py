import os
from dotenv import load_dotenv

load_dotenv()

class Config:
    # Chrome Config
    CHROME_DRIVER_PATH = os.getenv("CHROME_DRIVER_PATH", "/usr/bin/chromedriver")
    USE_EXTERNAL_BROWSER = os.getenv("USE_EXTERNAL_BROWSER", "true").lower() == "true"
    
    # WhatsApp Config
    REMOTE_DEBUGGING_PORT_AIBOT = int(os.getenv("REMOTE_DEBUGGING_PORT_AIBOT", "9222"))
    REMOTE_DEBUGGING_PORT_BULKY = int(os.getenv("REMOTE_DEBUGGING_PORT_BULKY", "9240"))
    
    # Local File Paths (Mapped via Docker volumes)
    STATUS_PATH = os.getenv("STATUS_PATH", "/app/data/pcmc-status.txt")
    CONTROL_PATH = os.getenv("CONTROL_PATH", "/app/data/bot_control.json")
    
    # Google Sheets Config
    GOOGLE_SHEETS_URL = os.getenv("GOOGLE_SHEETS_URL", "https://docs.google.com/spreadsheets/d/1Itov6RmBS0OBkACY8MMOOkUZlpjhgrUkMuApXKZHll8/edit")
    SHEET_GID = os.getenv("SHEET_GID", "1304118692")
    SERVICE_ACCOUNT_FILE = os.getenv("SERVICE_ACCOUNT_FILE", "/app/credentials/google_creds.json")
    
    # Kafka Config
    KAFKA_BOOTSTRAP_SERVERS = os.getenv("KAFKA_BOOTSTRAP_SERVERS", "kafka:9092")
    TOPIC_RAW_MESSAGES = "whatsapp_raw_messages"
    TOPIC_ANALYZED_MESSAGES = "whatsapp_analyzed_messages"
    
    # Redis Config
    REDIS_HOST = os.getenv("REDIS_HOST", "redis")
    REDIS_PORT = int(os.getenv("REDIS_PORT", "6379"))

    # Column names in your Google Sheet
    PHONE_COLUMN = "Phone"
    INTRODUCTION_STATUS_COLUMN = "introduction status"
    UUID_COLUMN = "UUID"
