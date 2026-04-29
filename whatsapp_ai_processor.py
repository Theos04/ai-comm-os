import time
import json
import requests
import websocket
import argparse
import psutil
from typing import List, Set, Optional
import gspread
from google.oauth2.service_account import Credentials
import hashlib
from datetime import datetime
import re
import sqlite3
import os
from kafka import KafkaProducer
import pandas as pd
from pathlib import Path

# Import AI modules
from ai_pipeline import AIPipeline
from ai_event_system import AIEventSystem
from multi_database import MultiDatabaseManager

# Configuration
CREDENTIALS_PATH = r"E:\whatsapp-ai\credentials.json"
SHEET_ID = "1q1k4rFwcLVy7DQLeQQ8Pqt-eqRFPI6E39Jd3GrGxHo4"
SCOPES = ["https://www.googleapis.com/auth/spreadsheets"]
DATA_DIR = r"E:\whatsapp-ai\whatsapp-data"

# MongoDB configuration
MONGODB_CONFIG = {
    'host': 'localhost',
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

# Kafka configuration
KAFKA_CONFIG = {
    'bootstrap_servers': 'localhost:9092',
    'value_serializer': lambda v: json.dumps(v).encode('utf-8'),
    'key_serializer': lambda v: str(v).encode('utf-8')
}

AI_TOPICS = {
    'whatsapp_raw_messages': 'incoming_raw_messages',
    'message_analysis': 'messages_analyzed',
    'intent_detection': 'message_intents',
    'action_triggers': 'triggered_actions',
    'followup_schedule': 'scheduled_followups',
    'lead_scoring': 'lead_scores',
    'product_recommendations': 'product_recommends'
}

# Initialize global components
producer = None
ai_pipeline = None
event_system = None
db_manager = None

try:
    producer = KafkaProducer(**KAFKA_CONFIG)
    print("✅ Connected to Kafka")
except Exception as e:
    print(f"⚠️ Kafka not available: {e}")

# Google Sheets configuration
SHEET_CONFIG = {
    "Contacts": ["UID", "Name", "Number", "Notes", "Lead_Score", "Sentiment", "Intents", "Last_Contact"],
    "Leads": ["UID", "leadsID", "Source", "Status", "follow-up", "created-date", "Score", "Priority"],
    "Calls": ["UID", "CallID", "date", "caller-name", "task-name", "description", "status", "priority", "action", "tags", "follow-up", "whatsapp-message", "product-details"],
    "Whatsapp": ["UID", "messageID", "date", "time", "message from you", "message from them", "Direction", "AI_Tags"],
    "Analytics": ["Timestamp", "UID", "Phone", "Lead_Score", "Sentiment", "Intents", "Urgency", "Actions_Recommended", "Key_Topics"]
}

SQLITE_SCHEMA = {
    "contacts": """
        CREATE TABLE IF NOT EXISTS contacts (
            UID TEXT PRIMARY KEY,
            Name TEXT,
            Number TEXT,
            Notes TEXT,
            Lead_Score INTEGER DEFAULT 0,
            Sentiment TEXT,
            Last_AI_Analysis TEXT,
            Last_Updated TIMESTAMP
        )
    """,
    "whatsapp": """
        CREATE TABLE IF NOT EXISTS whatsapp (
            UID TEXT,
            messageID TEXT PRIMARY KEY,
            date TEXT,
            time TEXT,
            message_from_you TEXT,
            message_from_them TEXT,
            Direction TEXT,
            AI_Tags TEXT,
            Sentiment TEXT,
            Intent TEXT,
            FOREIGN KEY (UID) REFERENCES contacts(UID)
        )
    """,
    "ai_analytics": """
        CREATE TABLE IF NOT EXISTS ai_analytics (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            UID TEXT,
            Phone TEXT,
            Timestamp TEXT,
            Lead_Score INTEGER,
            Sentiment TEXT,
            Intents TEXT,
            Urgency_Score INTEGER,
            Actions_Recommended TEXT,
            Conversation_Summary TEXT,
            Key_Topics TEXT,
            Next_Best_Action TEXT
        )
    """
}

# Argument parser
parser = argparse.ArgumentParser(description="WhatsApp AI Chat Processor")
parser.add_argument("--port", type=int, default=9240, help="Chrome DevTools port")
parser.add_argument("--interval", type=int, default=10, help="Interval between chats in seconds")
parser.add_argument("--max-chats", type=int, default=None, help="Maximum number of chats to process")
parser.add_argument("--ai-only", action="store_true", help="Process only AI analysis without data saving")
args = parser.parse_args()
REMOTE_DEBUG_URL = f"http://127.0.0.1:{args.port}"

# ---------- JavaScript Scripts ----------
JS_RESET_ALL_CHATS = r"""
(async () => {
    console.log("🔄 Resetting filter to 'All Chats'...");
    try {
        async function waitForElement(selector, timeout = 5000) {
            const start = Date.now();
            while (Date.now() - start < timeout) {
                const el = document.querySelector(selector);
                if (el) return el;
                await new Promise(resolve => setTimeout(resolve, 100));
            }
            return null;
        }

        const allFilterBtn = await waitForElement(
            'button[aria-label*="all" i], button[title*="all" i], ' +
            'div[aria-label*="all" i], div[title*="all" i], ' +
            'button._ak0k, div._ak0k'
        );
        
        if (allFilterBtn) {
            allFilterBtn.click();
            console.log("✅ Filter reset to 'All Chats'");
            await new Promise(resolve => setTimeout(resolve, 2000));
            return { success: true };
        } else {
            console.warn("⚠️ 'All Chats' button not found!");
            return { success: false, error: "'All Chats' button not found" };
        }
    } catch (err) {
        console.error("❌ Unexpected error:", err.message);
        return { success: false, error: `JavaScript error: ${err.message}` };
    }
})();
"""

JS_UNREAD_OPENER = r"""
(async () => {
    console.log("Starting unread chat opener...");
    try {
        async function waitForElement(selector, timeout = 20000) {
            console.log(`Waiting for element: ${selector}`);
            const start = Date.now();
            while (Date.now() - start < timeout) {
                const el = document.querySelector(selector);
                if (el) return el;
                await new Promise(resolve => setTimeout(resolve, 100));
            }
            return null;
        }

        console.log("Searching for unread filter button...");
        let unreadButton = document.getElementById('unread-filter');
        if (!unreadButton) {
            unreadButton = document.querySelector('button[aria-label*="unread" i], button[title*="unread" i], button span[title*="unread" i], div[aria-label*="unread" i], div[title*="unread" i], button._ak0l, div._ak0l');
            if (!unreadButton) {
                console.error("Unread filter button not found!");
                return { success: false, error: 'Unread filter button not found' };
            }
        }

        console.log("Clicking unread filter button...");
        try {
            unreadButton.click();
            console.log("Unread filter clicked.");
        } catch (err) {
            console.error("Error clicking unread filter button:", err.message);
            return { success: false, error: `Failed to click unread filter: ${err.message}` };
        }

        await new Promise(resolve => setTimeout(resolve, 5000));

        const chatList = document.querySelector('#pane-side');
        if (!chatList || chatList.innerHTML.includes('No chats')) {
            console.warn("No chats found in the chat list.");
            return { success: false, error: 'No unread chats available' };
        }

        console.log("Searching for search input box...");
        const inputBox = await waitForElement('div[role="textbox"][contenteditable="true"], div[aria-label*="search" i][contenteditable="true"], div[contenteditable="true"]');
        if (!inputBox) {
            console.error("Search input box not found!");
            return { success: false, error: 'Search input box not found' };
        }

        console.log("Focusing search input...");
        try {
            inputBox.focus();
            const range = document.createRange();
            range.selectNodeContents(inputBox);
            range.deleteContents();
        } catch (err) {
            console.error("Error focusing/clearing search input:", err.message);
            return { success: false, error: `Failed to focus search input: ${err.message}` };
        }

        console.log("Simulating Enter keypress...");
        try {
            inputBox.dispatchEvent(new KeyboardEvent("keydown", {
                bubbles: true,
                cancelable: true,
                key: "Enter",
                code: "Enter",
                keyCode: 13,
                which: 13
            }));
            console.log("Enter keypress simulated to select first unread chat.");
        } catch (err) {
            console.error("Error simulating Enter keypress:", err.message);
            return { success: false, error: `Failed to simulate Enter keypress: ${err.message}` };
        }

        await new Promise(resolve => setTimeout(resolve, 2000));
        const activeChat = await waitForElement('div[aria-selected="true"], div[aria-current="true"]');
        if (activeChat) {
            console.log("First unread chat successfully selected");
            return { success: true, selectedChat: true };
        } else {
            console.error("No chat selected!");
            return { success: false, error: 'No chat selected' };
        }
    } catch (err) {
        console.error("Unexpected error in unread chat opener:", err.message);
        return { success: false, error: `JavaScript error: ${err.message}` };
    }
})();
"""

JS_EXTRACTOR = r"""
(async () => {
  console.log("Starting WhatsApp message extractor...");
  try {
    async function waitForElement(selector, timeout = 20000) {
      console.log(`⏳ Waiting for element: ${selector}`);
      const start = Date.now();
      while (Date.now() - start < timeout) {
        const el = document.querySelector(selector);
        if (el) return el;
        await new Promise(resolve => setTimeout(resolve, 100));
      }
      return null;
    }

    const chat = await waitForElement("#main");
    if (!chat) {
      console.error("❌ Chat window not found.");
      return { success: false, error: "Chat window not found", messages: [] };
    }

    const selector = "#main div.copyable-text";
    const divs = chat.querySelectorAll(selector);

    if (divs.length === 0) {
      console.warn("⚠️ No messages with 'copyable-text' found.");
      return { success: false, error: "No messages found", messages: [] };
    }

    console.log(`✅ Found ${divs.length} message elements`);
    const messages = [];

    divs.forEach((div, index) => {
      const msgObj = {};

      const timeAttr = div.getAttribute("data-pre-plain-text");
      if (timeAttr) {
        const match = timeAttr.match(/\[(.*?)\]/);
        msgObj.time = match ? match[1] : "N/A";
      }

      msgObj.text = div.innerText.trim();

      const parent = div.closest("div.message-in, div.message-out");
      msgObj.direction = parent
        ? parent.classList.contains("message-in")
          ? "in"
          : "out"
        : "unknown";

      messages.push(msgObj);
    });

    return { success: true, messages };
  } catch (err) {
    console.error("❌ Unexpected error in message extractor:", err.message);
    return { success: false, error: err.message, messages: [] };
  }
})();
"""

JS_CLICK_HEADER = r"""
(() => {
  const el = document.querySelector('#main > header > div.x78zum5.xdt5ytf.x1iyjqo2.xl56j7k.xeuugli.xtnn1bt.x9v5kkp.xmw7ebm.xrdum7p > div > div');
  if (el) {
    el.dispatchEvent(new MouseEvent('mouseover', { bubbles: true }));
    el.dispatchEvent(new MouseEvent('mousedown', { bubbles: true }));
    el.dispatchEvent(new MouseEvent('mouseup', { bubbles: true }));
    el.dispatchEvent(new MouseEvent('click', { bubbles: true }));
    console.log('✅ Clicked header element successfully');
    return { success: true };
  } else {
    console.error('❌ Element not found for selector');
    return { success: false, error: 'Header element not found' };
  }
})();
"""

JS_EXTRACT_CONTACT_INFO = r"""
(() => {
  console.log("Extracting current chat messages...");
  let section = document.querySelector('section');
  
  if (!section) {
    const main = document.querySelector('#main');
    if (main) {
      section = main.querySelector('section');
    }
  }

  if (!section) {
    section = document.querySelector('div[role="region"]') ||
              document.querySelector('div.copyable-area');
  }

  if (!section) {
    const candidates = Array.from(document.querySelectorAll('div'))
      .filter(div => {
        const text = div.innerText || "";
        return text.length > 100 && 
               div.querySelector('[data-pre-plain-text]') || 
               div.querySelector('.copyable-text');
      })
      .sort((a, b) => b.innerText.length - a.innerText.length);
    
    section = candidates[0];
  }

  if (!section) {
    console.error("Section NOT found");
    return { success: false, error: "Section not found" };
  }

  const rawText = section.innerText || "";
  const cleanText = rawText
    .split('\n')
    .map(line => line.trim())
    .filter(line => line && !line.includes('Messages and calls are end-to-end encrypted'))
    .join('\n');

  console.log(`SUCCESS: Extracted ${cleanText.length} characters from chat`);

  return {
    success: true,
    textLength: cleanText.length,
    text: cleanText,
    preview: cleanText.substring(0, 1000)
  };
})();
"""

# ========== Helper Classes ==========
class ChromeTab:
    def __init__(self, ws_url: str, tab_id: str = None):
        self.ws_url = ws_url
        self.tab_id = tab_id
        self.ws = None
        self.msg_id = 0

    def connect(self) -> bool:
        for attempt in range(5):
            try:
                self.ws = websocket.create_connection(self.ws_url, timeout=60)
                self.send_command("Page.enable")
                self.send_command("Runtime.enable")
                self.send_command("Log.enable")
                print(f"✅ Connected to WebSocket: {self.ws_url}")
                return True
            except Exception as e:
                print(f"⚠️ WebSocket connection attempt {attempt + 1} failed: {e}")
                time.sleep(5)
        return False

    def send_command(self, method: str, params: Optional[dict] = None) -> dict:
        self.msg_id += 1
        message = {"id": self.msg_id, "method": method, "params": params or {}}
        try:
            self.ws.send(json.dumps(message))
            start_time = time.time()
            while (time.time() - start_time) < 120:
                response_str = self.ws.recv()
                response = json.loads(response_str)
                if "id" in response and response["id"] == self.msg_id:
                    return response
            return {"error": "Timeout waiting for response"}
        except Exception as e:
            return {"error": f"Command failed: {str(e)}"}

    def evaluate_js(self, script: str) -> dict:
        for attempt in range(5):
            try:
                response = self.send_command("Runtime.evaluate", {
                    "expression": script,
                    "returnByValue": True,
                    "awaitPromise": True,
                    "userGesture": True
                })
                if "result" in response and "result" in response["result"]:
                    return response["result"]["result"].get("value", {})
                elif "error" in response:
                    return {"success": False, "error": response["error"]}
                time.sleep(5)
            except Exception as e:
                time.sleep(5)
        return {"success": False, "error": "JS evaluation failed after retries"}

    def close(self):
        if self.ws:
            try:
                self.ws.close()
            except Exception as e:
                print(f"⚠️ Error closing WebSocket: {e}")

# ========== Main Functions ==========
def check_chrome_running(port: int) -> bool:
    try:
        for proc in psutil.process_iter(['name', 'cmdline']):
            if proc.info['name'].lower() in ['chrome.exe', 'google chrome'] and proc.info['cmdline']:
                if any(f'--remote-debugging-port={port}' in arg for arg in proc.info['cmdline']):
                    return True
        return False
    except Exception as e:
        print(f"⚠️ Error checking Chrome processes: {e}")
        return False

def find_tab_by_url_or_title(keyword: str, max_retries: int = 10) -> Optional[ChromeTab]:
    for attempt in range(max_retries):
        try:
            response = requests.get(f"{REMOTE_DEBUG_URL}/json", timeout=10)
            tabs = response.json()
            matching_tabs = [
                tab for tab in tabs
                if tab.get('type') == 'page' and
                (keyword.lower() in (tab.get('url') or "").lower() or
                 keyword.lower() in (tab.get('title') or "").lower()) and
                not tab.get('url', '').startswith('https://accounts.google.com')
            ]
            if not matching_tabs:
                time.sleep(5)
                continue
            for tab in sorted(matching_tabs, key=lambda x: x.get('id', '')):
                ws_url = tab.get('webSocketDebuggerUrl')
                tab_id = tab.get('id')
                if ws_url:
                    tab_conn = ChromeTab(ws_url, tab_id)
                    if tab_conn.connect():
                        return tab_conn
            time.sleep(5)
        except Exception as e:
            time.sleep(5)
    return None

def execute_js_on_tab(tab_connection: ChromeTab, js_scripts: List[str], tab_name: str = "Unknown") -> List[dict]:
    results = []
    for idx, js_code in enumerate(js_scripts):
        print(f"⚙️ Executing script {idx+1}/{len(js_scripts)} on {tab_name}...")
        res = tab_connection.evaluate_js(js_code)
        results.append(res)
    return results

def extract_name_and_phone(contact_text: str) -> tuple:
    if not contact_text:
        return "", "", ""
    
    phone_pattern = r'\+91[\s\-]?\d{5}[\s\-]?\d{5}|\+91[\s\-]?\d{3,5}[\s\-]?\d{3,5}[\s\-]?\d{3,5}'
    ignore_phrases = [
        'Share', 'Add notes about your customer', 'This is a business account',
        'Media, links and docs', 'Starred messages', 'Mute notifications',
        'Disappearing messages', 'Advanced chat privacy', 'Encryption',
        'Messages are end-to-end encrypted', 'Click to verify',
        'About and phone number', 'Hey there! I am using WhatsApp',
        'Add to favourites', 'Block', 'Report business', 'Delete chat'
    ]
    
    phone_match = re.search(phone_pattern, contact_text)
    phone_number = phone_match.group(0).strip() if phone_match else ""
    
    lines = [line.strip() for line in contact_text.split("\n") if line.strip()]
    name_parts = []
    notes_parts = []
    found_name = False
    
    for line in lines:
        if len(line) < 2 or any(ignore in line for ignore in ignore_phrases):
            continue
        if re.search(phone_pattern, line) or line.replace('\t', '').strip() == '':
            continue
        if line.startswith('http') or '@' in line or '.com' in line or '.in' in line:
            notes_parts.append(line)
            continue
        
        if not found_name and len(name_parts) < 2 and len(line) < 50 and not line.isupper():
            name_parts.append(line)
            if len(name_parts) >= 2:
                found_name = True
            continue
        
        if found_name or len(name_parts) >= 2:
            notes_parts.append(line)
    
    name = " ".join(name_parts).strip()
    notes = " | ".join(notes_parts).strip()
    
    if not name and lines:
        name = lines[0]
    
    return name, phone_number, notes

def generate_ai_insights(analysis, message_count):
    """Generate human-readable AI insights"""
    insights = []
    
    sentiment = analysis.get('sentiment', {}).get('label', 'NEUTRAL')
    lead_score = analysis.get('lead_score', 0)
    intents = analysis.get('intents', [])
    
    if sentiment == 'POSITIVE':
        insights.append("😊 Positive sentiment")
    elif sentiment == 'NEGATIVE':
        insights.append("😟 Negative sentiment")
    
    if lead_score > 70:
        insights.append(f"🔥 Hot lead ({lead_score})")
    elif lead_score > 40:
        insights.append(f"👍 Warm lead ({lead_score})")
    
    if 'purchase_intent' in intents:
        insights.append("💰 Purchase intent")
    
    if analysis.get('urgency_score', 0) > 7:
        insights.append("⏰ High urgency")
    
    if message_count > 10:
        insights.append(f"💬 {message_count} messages")
    
    return " | ".join(insights) if insights else "📝 Standard"

def get_customer_profile(uid, name, phone, messages_result, db_manager):
    """Get or create customer profile"""
    try:
        # Try to get from database
        customer = db_manager.get_customer_by_phone(phone)
        if customer:
            return customer
        
        # Create new profile
        customer = {
            'uid': uid,
            'name': name,
            'phone': phone,
            'first_contact': datetime.now().isoformat(),
            'message_count': len(messages_result.get('messages', [])),
            'lead_score': 0,
            'tags': ['new_contact'],
            'preferences': {},
            'ai_insights': [],
            'status': 'active',
            'source': 'whatsapp'
        }
        
        # Save to database
        db_manager.save_customer(customer)
        return customer
        
    except Exception as e:
        print(f"⚠️ Error getting customer profile: {e}")
        # Return basic profile
        return {
            'uid': uid,
            'name': name,
            'phone': phone,
            'first_contact': datetime.now().isoformat(),
            'message_count': len(messages_result.get('messages', [])),
            'lead_score': 0
        }

def process_ai_actions(recommended_actions, phone_number, customer_profile, event_system):
    """Process recommended AI actions"""
    for action in recommended_actions:
        print(f"⚡ AI Action: {action.get('action')} - {action.get('reason')}")
        
        if action.get('action') == 'send_product_catalog':
            event_system.create_product_catalog_event(customer_profile, action)
            print(f"   📦 Scheduled catalog for {phone_number}")
        
        elif action.get('action') == 'escalate_to_manager':
            event_system.create_escalation_event(customer_profile, action)
            print(f"   ⚠️ Escalated {phone_number}")
        
        elif action.get('action') == 'schedule_followup':
            event_system.create_followup_event(customer_profile, action)
            delay = action.get('delay_hours', 24)
            print(f"   📅 Followup in {delay}h for {phone_number}")
        
        elif action.get('action') == 'send_product_details':
            event_system.create_product_details_event(customer_profile, action)
            print(f"   📋 Product details for {phone_number}")
        
        elif action.get('action') == 'schedule_call':
            event_system.create_call_event(customer_profile, action)
            print(f"   📞 Call scheduled for {phone_number}")

def enhanced_automated_chat_processor():
    """Main function with AI integration"""
    print("=" * 60)
    print("🤖 WhatsApp AI Chat Processor")
    print("=" * 60)
    print(f"⏱️  Interval: {args.interval} seconds")
    print(f"📊 AI Mode: {'Analysis only' if args.ai_only else 'Full processing'}")
    print("=" * 60)

    if not check_chrome_running(args.port):
        print(f"❌ Chrome not running with port {args.port}")
        return

    # Initialize components
    global ai_pipeline, event_system, db_manager
    
    try:
        print("🔄 Initializing AI components...")
        ai_pipeline = AIPipeline()
        event_system = AIEventSystem(producer)
        db_manager = MultiDatabaseManager(MONGODB_CONFIG)
        print("✅ AI components initialized")
    except Exception as e:
        print(f"⚠️ AI initialization failed: {e}")
        return

    # Setup Google Sheets
    try:
        sheet = setup_google_sheets()
        ensure_sheets_exist(sheet, SHEET_CONFIG.keys())
    except Exception as e:
        print(f"⚠️ Google Sheets setup failed: {e}")
        if not args.ai_only:
            return

    # Connect to WhatsApp
    whatsapp_tab = find_tab_by_url_or_title("web.whatsapp.com")
    if not whatsapp_tab:
        print("❌ WhatsApp tab not found.")
        return

    processed_count = 0
    
    try:
        while True:
            if args.max_chats and processed_count >= args.max_chats:
                print(f"\n✅ Reached limit ({args.max_chats}).")
                break

            print(f"\n{'=' * 60}")
            print(f"🔄 Processing chat #{processed_count + 1}")
            print(f"{'=' * 60}")

            # Open unread chat
            print("📬 Opening unread chat...")
            unread_result = execute_js_on_tab(whatsapp_tab, [JS_UNREAD_OPENER], tab_name="WhatsApp")[0]
            
            if not unread_result.get("success", False):
                print(f"⚠️ No more unread chats")
                break

            time.sleep(3)

            # Extract messages
            print("📝 Extracting messages...")
            messages_result = execute_js_on_tab(whatsapp_tab, [JS_EXTRACTOR], tab_name="WhatsApp")[0]
            message_count = len(messages_result.get('messages', []))
            print(f"✅ {message_count} messages")

            if message_count == 0:
                print("⚠️ No messages, skipping...")
                execute_js_on_tab(whatsapp_tab, [JS_RESET_ALL_CHATS], tab_name="WhatsApp")
                continue

            # Extract contact info
            print("👤 Getting contact info...")
            header_result = execute_js_on_tab(whatsapp_tab, [JS_CLICK_HEADER], tab_name="WhatsApp")[0]
            
            contact_result = {}
            if header_result.get("success", False):
                time.sleep(3)
                contact_result = execute_js_on_tab(whatsapp_tab, [JS_EXTRACT_CONTACT_INFO], tab_name="WhatsApp")[0]
            
            contact_text = contact_result.get("text", "")
            name, phone_number, notes = extract_name_and_phone(contact_text)
            uid = hashlib.md5((phone_number or str(datetime.now())).encode()).hexdigest()[:8]
            
            print(f"📊 Contact: {name} | {phone_number}")

            # ============ AI PROCESSING ============
            print("🧠 Running AI analysis...")
            
            # Get/create customer profile
            customer_profile = get_customer_profile(uid, name, phone_number, messages_result, db_manager)
            
            # Run AI analysis
            ai_analysis = ai_pipeline.analyze_conversation_thread(
                messages_result.get('messages', [])
            )
            
            # Update profile with AI insights
            lead_score = ai_analysis.get('lead_score', 0)
            customer_profile['lead_score'] = lead_score
            customer_profile['last_analysis'] = ai_analysis
            customer_profile['last_contact'] = datetime.now().isoformat()
            customer_profile['message_count'] += message_count
            
            # Generate insights
            ai_insights = generate_ai_insights(ai_analysis, message_count)
            print(f"🤖 Insights: {ai_insights}")
            
            # Publish to Kafka
            if producer:
                try:
                    producer.send(
                        AI_TOPICS['whatsapp_raw_messages'],
                        key=phone_number,
                        value={
                            'uid': uid,
                            'phone': phone_number,
                            'messages': messages_result.get('messages', []),
                            'timestamp': datetime.now().isoformat()
                        }
                    )
                    
                    producer.send(
                        AI_TOPICS['message_analysis'],
                        key=phone_number,
                        value=ai_analysis
                    )
                    
                    producer.send(
                        AI_TOPICS['lead_scoring'],
                        key=phone_number,
                        value={'uid': uid, 'lead_score': lead_score}
                    )
                    
                    print("📤 Published to Kafka")
                except Exception as e:
                    print(f"⚠️ Kafka error: {e}")
            
            # Process AI actions
            if ai_analysis.get('recommended_actions'):
                process_ai_actions(ai_analysis['recommended_actions'], phone_number, customer_profile, event_system)
            
            # Save to databases
            if not args.ai_only:
                print("💾 Saving data...")
                try:
                    # Save to MongoDB
                    db_manager.save_conversation(uid, phone_number, messages_result.get('messages', []), ai_analysis)
                    db_manager.save_customer(customer_profile)
                    db_manager.save_ai_analysis(uid, phone_number, ai_analysis)
                    
                    # Save to Google Sheets
                    push_to_google_sheets_with_ai(
                        sheet, uid, name, phone_number, notes,
                        messages_result, ai_analysis, customer_profile
                    )
                    
                    # Save to SQLite
                    db_path = os.path.join(DATA_DIR, f"{uid}.db")
                    save_to_sqlite_with_ai(db_path, uid, name, phone_number, notes, messages_result, ai_analysis)
                    
                    print("✅ Data saved")
                except Exception as e:
                    print(f"❌ Save error: {e}")
            
            processed_count += 1
            
            # Reset and wait
            print("🔄 Resetting...")
            execute_js_on_tab(whatsapp_tab, [JS_RESET_ALL_CHATS], tab_name="WhatsApp")
            
            if args.max_chats is None or processed_count < args.max_chats:
                print(f"⏳ Waiting {args.interval}s...")
                time.sleep(args.interval)

    except KeyboardInterrupt:
        print("\n\n⚠️ Interrupted by user")
    except Exception as e:
        print(f"\n❌ Error: {e}")
        import traceback
        traceback.print_exc()
    finally:
        print("\n🔒 Cleaning up...")
        whatsapp_tab.close()
        print(f"\n📊 Processed {processed_count} chats")
        print("=" * 60)

# ========== Database Functions ==========
def setup_google_sheets():
    try:
        creds = Credentials.from_service_account_file(CREDENTIALS_PATH, scopes=SCOPES)
        client = gspread.authorize(creds)
        sheet = client.open_by_key(SHEET_ID)
        print(f"✅ Google Sheets: {SHEET_ID}")
        return sheet
    except Exception as e:
        print(f"❌ Google Sheets: {e}")
        raise

def ensure_sheets_exist(sheet, sheet_names):
    existing_sheets = [ws.title for ws in sheet.worksheets()]
    for name in sheet_names:
        if name not in existing_sheets:
            sheet.add_worksheet(title=name, rows=1000, cols=len(SHEET_CONFIG[name]))
            worksheet = sheet.worksheet(name)
            worksheet.append_row(SHEET_CONFIG[name])

def push_to_google_sheets_with_ai(sheet, uid, name, phone, notes, messages_result, ai_analysis, customer_profile):
    try:
        # Contacts
        contacts_sheet = sheet.worksheet("Contacts")
        contacts_row = [
            uid, name, phone, notes,
            customer_profile.get('lead_score', 0),
            ai_analysis.get('sentiment', {}).get('label', 'NEUTRAL'),
            ','.join(ai_analysis.get('intents', [])),
            datetime.now().strftime('%Y-%m-%d %H:%M:%S')
        ]
        contacts_sheet.append_row(contacts_row)
        
        # WhatsApp messages with AI tags
        whatsapp_sheet = sheet.worksheet("Whatsapp")
        messages = messages_result.get("messages", [])
        
        for idx, msg in enumerate(messages):
            message_id = hashlib.md5(f"{uid}_{idx}".encode()).hexdigest()[:8]
            direction = msg.get("direction", "").lower().strip() or "in"
            raw_time = msg.get("time") or ""
            date, time_str = parse_time(raw_time)
            
            text = msg.get("text", "").strip()
            ai_tag = get_ai_tag_for_message(msg, ai_analysis)
            
            message_from_you = text if direction == "out" else ""
            message_from_them = text if direction == "in" else ""
            
            if ai_tag and direction == "in":
                message_from_them += f"\n\n[AI: {ai_tag}]"
            elif ai_tag and direction == "out":
                message_from_you += f"\n\n[AI: {ai_tag}]"
            
            whatsapp_row = [
                uid, message_id, date, time_str, 
                message_from_you, message_from_them, 
                direction, ai_tag or ""
            ]
            whatsapp_sheet.append_row(whatsapp_row)
        
        # Analytics
        try:
            analytics_sheet = sheet.worksheet("Analytics")
        except:
            analytics_sheet = sheet.add_worksheet(title="Analytics", rows=1000, cols=len(SHEET_CONFIG["Analytics"]))
            analytics_sheet.append_row(SHEET_CONFIG["Analytics"])
        
        analytics_row = [
            datetime.now().isoformat(),
            uid,
            phone,
            customer_profile.get('lead_score', 0),
            ai_analysis.get('sentiment', {}).get('label', 'NEUTRAL'),
            ','.join(ai_analysis.get('intents', [])),
            ai_analysis.get('urgency_score', 0),
            ','.join([a.get('action', '') for a in ai_analysis.get('recommended_actions', [])]),
            ','.join(ai_analysis.get('key_topics', []))
        ]
        analytics_sheet.append_row(analytics_row)
        
    except Exception as e:
        print(f"⚠️ Google Sheets error: {e}")

def save_to_sqlite_with_ai(db_path, uid, name, phone, notes, messages_result, ai_analysis):
    try:
        os.makedirs(os.path.dirname(db_path), exist_ok=True)
        conn = sqlite3.connect(db_path)
        cursor = conn.cursor()
        
        # Create tables
        for table, schema in SQLITE_SCHEMA.items():
            cursor.execute(schema)
        
        # Save contact
        cursor.execute("""
            INSERT OR REPLACE INTO contacts 
            (UID, Name, Number, Notes, Lead_Score, Sentiment, Last_AI_Analysis, Last_Updated)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
        """, (
            uid, name, phone, notes,
            ai_analysis.get('lead_score', 0),
            ai_analysis.get('sentiment', {}).get('label', 'NEUTRAL'),
            json.dumps(ai_analysis),
            datetime.now().isoformat()
        ))
        
        # Save messages
        messages = messages_result.get("messages", [])
        for idx, msg in enumerate(messages):
            message_id = hashlib.md5(f"{uid}_{idx}".encode()).hexdigest()[:8]
            direction = msg.get("direction", "").lower().strip() or "in"
            raw_time = msg.get("time") or ""
            date, time_str = parse_time(raw_time)
            
            text = msg.get("text", "").strip()
            ai_tag = get_ai_tag_for_message(msg, ai_analysis)
            
            message_from_you = text if direction == "out" else ""
            message_from_them = text if direction == "in" else ""
            
            cursor.execute("""
                INSERT OR REPLACE INTO whatsapp 
                (UID, messageID, date, time, message_from_you, message_from_them, Direction, AI_Tags, Sentiment, Intent)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """, (
                uid, message_id, date, time_str,
                message_from_you, message_from_them,
                direction, ai_tag or "",
                ai_analysis.get('sentiment', {}).get('label', 'NEUTRAL'),
                ','.join(ai_analysis.get('intents', []))
            ))
        
        # Save AI analytics
        cursor.execute("""
            INSERT INTO ai_analytics 
            (UID, Phone, Timestamp, Lead_Score, Sentiment, Intents, Urgency_Score, Actions_Recommended, Conversation_Summary, Key_Topics, Next_Best_Action)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, (
            uid, phone, datetime.now().isoformat(),
            ai_analysis.get('lead_score', 0),
            ai_analysis.get('sentiment', {}).get('label', 'NEUTRAL'),
            ','.join(ai_analysis.get('intents', [])),
            ai_analysis.get('urgency_score', 0),
            ','.join([a.get('action', '') for a in ai_analysis.get('recommended_actions', [])]),
            ai_analysis.get('conversation_summary', ''),
            ','.join(ai_analysis.get('key_topics', [])),
            json.dumps(ai_analysis.get('next_best_action', {}))
        ))
        
        conn.commit()
        conn.close()
        
    except Exception as e:
        print(f"⚠️ SQLite error: {e}")

def get_ai_tag_for_message(message, ai_analysis):
    text = message.get('text', '').lower()
    
    if any(word in text for word in ['price', 'cost', 'rate']):
        return "💰 Price Inquiry"
    if any(word in text for word in ['buy', 'purchase', 'order']):
        return "🛒 Purchase Intent"
    if any(word in text for word in ['thank', 'thanks']):
        return "🙏 Gratitude"
    if any(word in text for word in ['problem', 'issue', 'not working']):
        return "⚠️ Complaint"
    if any(word in text for word in ['call', 'contact', 'speak']):
        return "📞 Contact Request"
    
    return "📝 General"

def parse_time(raw_time):
    date, time_str = "", ""
    if raw_time:
        try:
            if "," in raw_time:
                parts = [p.strip() for p in raw_time.split(",")]
                if len(parts) == 2:
                    time_str, date = parts
            else:
                time_str = raw_time
        except:
            pass
    return date, time_str

if __name__ == "__main__":
    enhanced_automated_chat_processor()