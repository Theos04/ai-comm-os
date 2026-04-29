import time
import asyncio
import os
import json
import re
import gspread
import pandas as pd
from datetime import datetime
from google.oauth2.service_account import Credentials
from selenium.webdriver.common.by import By
from selenium.webdriver.common.keys import Keys
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from selenium.common.exceptions import TimeoutException, NoSuchElementException
from .config import Config

class BotLogic:
    def __init__(self, redis_client, browser_controller):
        self.redis = redis_client
        self.browser = browser_controller
        self.running_tasks = {}

    def _get_google_sheets_client(self):
        try:
            creds = Credentials.from_service_account_file(
                Config.SERVICE_ACCOUNT_FILE, 
                scopes=['https://www.googleapis.com/auth/spreadsheets', 'https://www.googleapis.com/auth/drive']
            )
            return gspread.authorize(creds)
        except Exception as e:
            print(f"Error connecting to Google Sheets: {e}")
            return None

    async def run_bot(self, bot_type: str):
        if bot_type in self.running_tasks:
            return
        
        self.running_tasks[bot_type] = True
        self.redis.hset(f"bot:{bot_type}:state", mapping={
            "status": "running",
            "paused": "false",
            "current_index": 0,
            "total_sent": 0
        })

        try:
            if bot_type == "bulky":
                await self._run_bulky_logic()
            elif bot_type == "ai":
                await self._run_ai_logic()
        finally:
            self.redis.hset(f"bot:{bot_type}:state", "status", "inactive")
            if bot_type in self.running_tasks:
                del self.running_tasks[bot_type]

    async def _run_bulky_logic(self):
        driver = self.browser.get_driver("bulky")
        if not driver:
            return

        client = self._get_google_sheets_client()
        if not client:
            print("Google Sheets client unavailable")
            return

        try:
            spreadsheet = client.open_by_url(Config.GOOGLE_SHEETS_URL)
            sheets = spreadsheet.worksheets()
            sheet = next((s for s in sheets if str(s.id) == Config.SHEET_GID), sheets[0])
            data = sheet.get_all_records()
            df = pd.DataFrame(data)
            
            phone_numbers = []
            for idx, row in df.iterrows():
                phone = row.get(Config.PHONE_COLUMN)
                if pd.notna(phone) and str(phone).strip():
                    clean_phone = ''.join(filter(str.isdigit, str(phone).strip()))
                    if clean_phone:
                        phone_numbers.append({
                            'cleaned': clean_phone,
                            'row_index': idx + 2
                        })

            wait = WebDriverWait(driver, 20)
            
            for i, phone_data in enumerate(phone_numbers):
                state = self.redis.hgetall("bot:bulky:state")
                if state.get("status") == "stopping": break
                while state.get("paused") == "true":
                    await asyncio.sleep(2)
                    state = self.redis.hgetall("bot:bulky:state")

                # Check Local Control File (status/control.json)
                try:
                    if os.path.exists(Config.CONTROL_PATH):
                        with open(Config.CONTROL_PATH, 'r') as f:
                            control = json.load(f)
                            if control.get("action") == "stop": break
                            while control.get("action") == "pause":
                                await asyncio.sleep(5)
                                with open(Config.CONTROL_PATH, 'r') as f:
                                    control = json.load(f)
                except Exception as e:
                    print(f"Error reading control file: {e}")

                phone_number = phone_data['cleaned']
                formatted_number = f"+91{phone_number[-10:]}" if len(phone_number) >= 10 else None
                if not formatted_number: continue

                status_to_write = "ERROR"
                try:
                    # WhatsApp Selenium Logic
                    driver.find_element(By.TAG_NAME, "body").send_keys(Keys.ESCAPE)
                    await asyncio.sleep(1)
                    
                    # Click New Chat
                    btn = wait.until(EC.element_to_be_clickable((By.XPATH, '//button[@aria-label="New chat"]')))
                    driver.execute_script("arguments[0].click();", btn)
                    await asyncio.sleep(2)

                    # Search number
                    search_box = wait.until(EC.presence_of_element_located((By.XPATH, '//div[@aria-label="Search name or number"][@contenteditable="true"]')))
                    search_box.send_keys(Keys.CONTROL + "a" + Keys.DELETE)
                    for digit in formatted_number:
                        search_box.send_keys(digit)
                    
                    await asyncio.sleep(10)
                    
                    # Select chat
                    search_box.send_keys(Keys.ENTER)
                    await asyncio.sleep(3)

                    # Send Message (Simplified)
                    msg_box = driver.find_element(By.XPATH, '//div[@aria-label="Type a message"][@contenteditable="true"]')
                    msg_box.send_keys("Hello from Chaitanya Healthcare!" + Keys.ENTER)
                    
                    # Update status in Sheet
                    header_row = sheet.row_values(1)
                    col_index = header_row.index(Config.INTRODUCTION_STATUS_COLUMN) + 1
                    sheet.update_cell(phone_data['row_index'], col_index, "sent")
                    
                    status_to_write = "sent"
                    self.redis.hset("bot:bulky:state", mapping={"current_index": i, "total_sent": i + 1})
                    await asyncio.sleep(5)
                except Exception as e:
                    print(f"Error sending to {phone_number}: {e}")
                finally:
                    # Log to Local Status File (pcmc-status.txt)
                    try:
                        with open(Config.STATUS_PATH, 'a') as f:
                            f.write(f"{phone_number}|{status_to_write}\n")
                    except Exception as e:
                        print(f"Error writing to status file: {e}")

        except Exception as e:
            print(f"Main loop error: {e}")

    async def _run_ai_logic(self):
        # AI Logic will follow whatsapp_ai_processor logic
        # For now, it periodically checks for unread messages and analyzes them
        while True:
            state = self.redis.hgetall("bot:ai:state")
            if state.get("status") == "stopping": break
            
            await self.extract_unread_messages("ai")
            await asyncio.sleep(10)

    async def extract_unread_messages(self, bot_type: str):
        driver = self.browser.get_driver(bot_type)
        if not driver: return
        
        try:
            # Logic from unread-message.py and whatsapp_ai_processor.py
            # Click unread filter
            try:
                unread_btn = driver.find_element(By.ID, "unread-filter")
            except:
                unread_btn = driver.find_element(By.XPATH, '//button[@aria-label="Unread chats filter"]')
            
            unread_btn.click()
            await asyncio.sleep(3)
            
            # Select first unread chat if exists
            chat_list = driver.find_element(By.ID, "pane-side")
            if "No chats" not in chat_list.text:
                search_input = driver.find_element(By.XPATH, '//div[@role="textbox"][@contenteditable="true"]')
                search_input.send_keys(Keys.ENTER)
                await asyncio.sleep(2)
                
                # Extract messages
                messages = []
                divs = driver.find_elements(By.CSS_SELECTOR, "#main div.copyable-text")
                for div in divs:
                    messages.append({
                        "time": div.getAttribute("data-pre-plain-text"),
                        "text": div.text.strip(),
                        "direction": "in" if "message-in" in div.find_element(By.XPATH, "..").get_attribute("class") else "out"
                    })
                
                print(f"Extracted {len(messages)} messages")
                # Here we would send to Kafka for AI analysis
                # producer.send(Config.TOPIC_RAW_MESSAGES, value={"messages": messages})
                
            # Reset filter
            unread_btn.click()
        except Exception as e:
            print(f"Error extracting unreads: {e}")

    async def stop_bot(self, bot_type: str):
        self.redis.hset(f"bot:{bot_type}:state", "status", "stopping")
        count = 0
        while bot_type in self.running_tasks and count < 10:
            await asyncio.sleep(1)
            count += 1
