"""
Enhanced bulky-selenium.py with Google Sheets integration
"""

import os
import sys
import time
import traceback
import subprocess
import json
import socket
from selenium import webdriver
from selenium.webdriver.common.by import By
from selenium.webdriver.common.keys import Keys
from selenium.webdriver.chrome.service import Service
from selenium.webdriver.chrome.options import Options
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from selenium.common.exceptions import (
    TimeoutException,
    NoSuchElementException,
    ElementClickInterceptedException,
    WebDriverException
)

# Add Google Sheets API dependencies
import gspread
from oauth2client.service_account import ServiceAccountCredentials
from google.oauth2.service_account import Credentials
import pandas as pd


# Configuration
class Config:
    CHROME_BINARY_PATH = r"D:\Win_1130649_chrome-win\chrome-win\chrome.exe"
    CHROME_DRIVER_PATH = r"D:\Win_1130649_chromedriver_win32\chromedriver_win32\chromedriver.exe"
    # Removed TXT_PATH since we're using Google Sheets now
    STATUS_PATH = r"C:\Users\mailt\Downloads\pcmc-status.txt"
    CONTROL_PATH = r"C:\Users\mailt\Downloads\bot_control.json"
    USER_DATA_DIR = r"C:\Users\mailt\AppData\Local\Chromium\User Data\Default"
    REMOTE_DEBUGGING_PORT = 9240
    
    # Google Sheets Configuration
    GOOGLE_SHEETS_URL = "https://docs.google.com/spreadsheets/d/1Itov6RmBS0OBkACY8MMOOkUZlpjhgrUkMuApXKZHll8/edit"
    SHEET_GID = "1304118692"  # The GID from your URL
    # Path to your Google Service Account JSON key file
    SERVICE_ACCOUNT_FILE = r"C:\Users\mailt\Downloads\inductive-seer-441423-p6-7181a9e897ef.json"  # Update this path
    # Column names in your Google Sheet
    PHONE_COLUMN = "Phone"
    INTRODUCTION_STATUS_COLUMN = "introduction status"
    UUID_COLUMN = "UUID"


class NumberStatus:
    SENT = "sent"
    FAILED = "failed"
    NO_CONTACT = "NO_CONTACT"
    NOT_ON_WHATSAPP = "NOT_ON_WHATSAPP"
    ERROR = "ERROR"


class GoogleSheetsHandler:
    """Handles Google Sheets operations"""
    
    @staticmethod
    def connect_to_google_sheets():
        """Connect to Google Sheets API"""
        try:
            scope = [
                'https://spreadsheets.google.com/feeds',
                'https://www.googleapis.com/auth/drive'
            ]
            
            creds = Credentials.from_service_account_file(
                Config.SERVICE_ACCOUNT_FILE, 
                scopes=['https://www.googleapis.com/auth/spreadsheets']
            )
            
            client = gspread.authorize(creds)
            print("✅ Connected to Google Sheets API")
            return client
        except Exception as e:
            print(f"❌ Error connecting to Google Sheets: {e}")
            print("Please ensure:")
            print(f"1. Service account file exists at: {Config.SERVICE_ACCOUNT_FILE}")
            print("2. You've shared the Google Sheet with the service account email")
            print("3. The service account has edit permissions")
            return None
    
    @staticmethod
    def get_sheet_data(client):
        """Fetch data from Google Sheet"""
        try:
            # Open the spreadsheet
            spreadsheet = client.open_by_url(Config.GOOGLE_SHEETS_URL)
            
            # Get all sheets and find the one with matching GID
            sheets = spreadsheet.worksheets()
            target_sheet = None
            
            for sheet in sheets:
                if str(sheet.id) == Config.SHEET_GID:
                    target_sheet = sheet
                    break
            
            if not target_sheet:
                # If GID doesn't match, try to get sheet by index or title
                print(f"⚠️ Sheet with GID {Config.SHEET_GID} not found")
                print("Available sheets:")
                for i, sheet in enumerate(sheets):
                    print(f"{i+1}. {sheet.title} (id: {sheet.id})")
                
                # Try to get the first sheet as fallback
                target_sheet = sheets[0]
                print(f"Using sheet: {target_sheet.title}")
            
            # Get all data
            data = target_sheet.get_all_records()
            print(f"✅ Successfully loaded {len(data)} records from Google Sheet")
            
            # Create a DataFrame for easier manipulation
            df = pd.DataFrame(data)
            
            # Ensure required columns exist
            if Config.PHONE_COLUMN not in df.columns:
                print(f"❌ Column '{Config.PHONE_COLUMN}' not found in sheet")
                print(f"Available columns: {list(df.columns)}")
                return None
            
            return target_sheet, df
        except Exception as e:
            print(f"❌ Error fetching data from Google Sheet: {e}")
            traceback.print_exc()
            return None, None
    
    @staticmethod
    def find_row_index_by_phone(sheet, phone_number, df):
        """Find the row index for a given phone number"""
        try:
            # Find the row in DataFrame
            mask = df[Config.PHONE_COLUMN].astype(str) == str(phone_number)
            matching_rows = df[mask]
            
            if len(matching_rows) > 0:
                # Add 2 because: +1 for header row, +1 for 0-based to 1-based index
                row_index = matching_rows.index[0] + 2
                return row_index
            else:
                print(f"⚠️ Phone number {phone_number} not found in sheet")
                return None
        except Exception as e:
            print(f"❌ Error finding row index: {e}")
            return None
    
    @staticmethod
    def update_status(sheet, row_index, status, phone_number):
        """Update the introduction status for a specific row"""
        try:
            # Find the introduction status column
            header_row = sheet.row_values(1)
            if Config.INTRODUCTION_STATUS_COLUMN not in header_row:
                print(f"❌ Column '{Config.INTRODUCTION_STATUS_COLUMN}' not found in sheet")
                print(f"Available columns: {header_row}")
                return False
            
            col_index = header_row.index(Config.INTRODUCTION_STATUS_COLUMN) + 1
            
            # Update the cell
            sheet.update_cell(row_index, col_index, status)
            print(f"✅ Updated Google Sheet: {phone_number} -> {status}")
            return True
        except Exception as e:
            print(f"❌ Error updating Google Sheet: {e}")
            return False
    
    @staticmethod
    def get_phone_numbers():
        """Main function to get phone numbers from Google Sheet"""
        client = GoogleSheetsHandler.connect_to_google_sheets()
        if not client:
            return None, None, None
        
        sheet, df = GoogleSheetsHandler.get_sheet_data(client)
        if df is None:
            return None, None, None
        
        # Extract phone numbers
        phone_numbers = []
        
        for idx, row in df.iterrows():
            phone = row.get(Config.PHONE_COLUMN)
            if pd.notna(phone) and str(phone).strip():
                # Clean and format phone number
                clean_phone = str(phone).strip()
                # Remove any non-digit characters
                clean_phone = ''.join(filter(str.isdigit, clean_phone))
                if clean_phone:
                    # Store the original phone for reference
                    phone_numbers.append({
                        'original': row.get(Config.PHONE_COLUMN, ''),
                        'cleaned': clean_phone,
                        'uuid': row.get(Config.UUID_COLUMN, ''),
                        'name': row.get('Name', ''),
                        'row_index': idx + 2  # Excel row number (1-based + header)
                    })
        
        print(f"📱 Found {len(phone_numbers)} valid phone numbers")
        
        # Show sample of numbers
        if phone_numbers:
            print("Sample numbers:")
            for i, item in enumerate(phone_numbers[:5]):
                print(f"  {i+1}. {item['cleaned']} ({item.get('name', 'N/A')})")
            if len(phone_numbers) > 5:
                print(f"  ... and {len(phone_numbers) - 5} more")
        
        return client, sheet, phone_numbers


class BotControl:
    """Manages bot control state through a JSON file"""
    
    @staticmethod
    def init_control_file():
        """Initialize control file with default state"""
        default_state = {
            "paused": False,
            "stop": False,
            "current_index": 0,
            "total_sent": 0,
            "last_updated": time.time()
        }
        try:
            with open(Config.CONTROL_PATH, 'w') as f:
                json.dump(default_state, f, indent=2)
            print(f"✓ Control file initialized at {Config.CONTROL_PATH}")
        except Exception as e:
            print(f"Error initializing control file: {e}")
    
    @staticmethod
    def get_state():
        """Get current control state"""
        try:
            if not os.path.exists(Config.CONTROL_PATH):
                BotControl.init_control_file()
            
            with open(Config.CONTROL_PATH, 'r') as f:
                return json.load(f)
        except Exception as e:
            print(f"Error reading control file: {e}")
            return {"paused": False, "stop": False, "current_index": 0, "total_sent": 0}
    
    @staticmethod
    def update_state(updates):
        """Update control state with new values"""
        try:
            state = BotControl.get_state()
            state.update(updates)
            state["last_updated"] = time.time()
            
            with open(Config.CONTROL_PATH, 'w') as f:
                json.dump(state, f, indent=2)
            return True
        except Exception as e:
            print(f"Error updating control file: {e}")
            return False
    
    @staticmethod
    def is_paused():
        """Check if bot is paused"""
        return BotControl.get_state().get("paused", False)
    
    @staticmethod
    def should_stop():
        """Check if bot should stop"""
        return BotControl.get_state().get("stop", False)


def is_port_in_use(port):
    """Check if a port is already in use"""
    try:
        sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        sock.settimeout(2)
        result = sock.connect_ex(('127.0.0.1', port))
        sock.close()
        return result == 0
    except:
        return False


def is_chrome_ready(port):
    """Check if Chrome is ready and responsive on the debug port"""
    try:
        chrome_options = Options()
        chrome_options.add_experimental_option("debuggerAddress", f"localhost:{port}")
        service = Service(Config.CHROME_DRIVER_PATH)
        
        # Try to connect quickly
        driver = webdriver.Chrome(service=service, options=chrome_options)
        driver.quit()
        return True
    except Exception as e:
        return False


def check_pause_state():
    """Check if bot is paused and wait until resumed"""
    while BotControl.is_paused():
        print("⏸️  Bot is PAUSED. Waiting for resume...")
        time.sleep(2)
        
        if BotControl.should_stop():
            print("🛑 Stop command received while paused")
            return False
    
    return True


def launch_chrome_with_debugging():
    """Launch Chrome with remote debugging enabled ONLY if not already running"""
    
    # Check if port is in use and Chrome is responsive
    if is_port_in_use(Config.REMOTE_DEBUGGING_PORT):
        print(f"🔍 Checking if Chrome is ready on port {Config.REMOTE_DEBUGGING_PORT}...")
        
        if is_chrome_ready(Config.REMOTE_DEBUGGING_PORT):
            print(f"✅ Chrome is already running and responsive on port {Config.REMOTE_DEBUGGING_PORT}")
            print("🚫 NOT terminating existing Chrome instance - preserving your session")
            return True
        else:
            print(f"⚠️  Port {Config.REMOTE_DEBUGGING_PORT} is in use but Chrome is not responsive")
            print("💡 This might be a different application using the port")
    
    # If we get here, we need to launch Chrome
    print("🚫 No active Chrome instance found on port 9222")
    print("\n" + "="*60)
    print("🔧 SETUP REQUIRED - Please follow these steps:")
    print("="*60)
    print("1. Open Chrome manually with this command:")
    print(f'   "{Config.CHROME_BINARY_PATH}" --remote-debugging-port=9222 --user-data-dir="{Config.USER_DATA_DIR}"')
    print("\n2. Navigate to: https://web.whatsapp.com")
    print("\n3. Ensure WhatsApp Web is fully loaded and ready")
    print("\n4. Then restart this script")
    print("="*60)
    
    # Offer to launch Chrome automatically
    response = input("\n🤖 Would you like me to launch Chrome automatically? (y/n): ").lower().strip()
    
    if response in ['y', 'yes']:
        print("\n🔄 Launching Chrome...")
        
        # Close only Chrome instances (not the whole browser if user has other windows)
        print("Closing existing Chrome instances...")
        os.system("taskkill /im chrome.exe /f 2>nul")
        time.sleep(3)
        
        try:
            chrome_cmd = [
                Config.CHROME_BINARY_PATH,
                f'--user-data-dir={Config.USER_DATA_DIR}',
                f'--remote-debugging-port={Config.REMOTE_DEBUGGING_PORT}',
                '--start-maximized',
                'https://web.whatsapp.com'
            ]
            
            print(f"🚀 Launching Chrome on port {Config.REMOTE_DEBUGGING_PORT}...")
            subprocess.Popen(chrome_cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            
            # Wait for Chrome to start
            print("⏳ Waiting for Chrome to start...")
            time.sleep(8)
            
            # Check if Chrome is now ready
            max_attempts = 10
            for attempt in range(max_attempts):
                if is_chrome_ready(Config.REMOTE_DEBUGGING_PORT):
                    print("✅ Chrome launched successfully and is ready!")
                    return True
                print(f"⏳ Waiting for Chrome to be ready... ({attempt + 1}/{max_attempts})")
                time.sleep(3)
            
            print("❌ Chrome launched but not responding. Please check manually.")
            return False
            
        except Exception as e:
            print(f"❌ Error launching Chrome: {e}")
            return False
    else:
        print("\n👋 Please launch Chrome manually as shown above and restart this script.")
        return False


def setup_chrome_options():
    """Configure Chrome options for connecting to existing Chrome instance"""
    chrome_options = Options()
    
    if not os.path.exists(Config.CHROME_BINARY_PATH):
        print(f"❌ Error: Chrome binary not found at {Config.CHROME_BINARY_PATH}")
        sys.exit(1)
    
    if not os.path.exists(Config.CHROME_DRIVER_PATH):
        print(f"❌ Error: ChromeDriver not found at {Config.CHROME_DRIVER_PATH}")
        sys.exit(1)
    
    chrome_options.add_experimental_option("debuggerAddress", f"localhost:{Config.REMOTE_DEBUGGING_PORT}")
    return chrome_options


def load_status_dict():
    """Load existing status from status file"""
    status_dict = {}
    if os.path.exists(Config.STATUS_PATH):
        try:
            with open(Config.STATUS_PATH, 'r', encoding='utf-8') as f:
                for line in f:
                    if '|' in line:
                        parts = line.strip().split('|')
                        if len(parts) == 2:
                            status_dict[parts[0]] = parts[1]
            print(f"✅ Loaded {len(status_dict)} existing status records")
        except Exception as e:
            print(f"⚠️ Error loading status file: {e}")
    else:
        print("📝 No existing status file found - starting fresh")
    return status_dict


def save_status(number, status, status_dict):
    """Save status for a number to the status file"""
    status_dict[number] = status
    try:
        with open(Config.STATUS_PATH, 'w', encoding='utf-8') as f:
            for num, stat in status_dict.items():
                f.write(f"{num}|{stat}\n")
    except Exception as e:
        print(f"❌ Error saving status: {e}")


def format_indian_number(phone_data):
    """Format phone number to Indian standard format"""
    clean_number = phone_data['cleaned']
    if len(clean_number) > 10:
        clean_number = clean_number[-10:]
    if len(clean_number) == 10:
        return f"+91{clean_number}"
    else:
        print(f"⚠️ Invalid number format: {clean_number} (expected 10 digits)")
        return None


def clear_search_box(driver, search_box):
    """Robustly clear the search box"""
    driver.execute_script("arguments[0].scrollIntoView(true);", search_box)
    time.sleep(0.5)
    driver.execute_script("arguments[0].click();", search_box)
    driver.execute_script("arguments[0].innerText = '';", search_box)
    search_box.send_keys(Keys.CONTROL + "a")
    search_box.send_keys(Keys.DELETE)
    time.sleep(1)


def click_new_chat_button(driver, wait):
    try:
        selector = '//button[@aria-label="New chat"]'
        print(f"🔍 Looking for New Chat button with selector:\n{selector}")

        btn = wait.until(EC.element_to_be_clickable((By.XPATH, selector)))

        driver.execute_script("arguments[0].scrollIntoView({block:'center'});", btn)
        time.sleep(1)
        driver.execute_script("arguments[0].click();", btn)

        print("✅ New Chat button clicked (aria-label based).")
        time.sleep(5)

    except Exception as e:
        print(f"❌ New Chat button click failed: {e}")
        raise


def send_bulk_messages(message1, message2):
    """Main function to send bulk WhatsApp messages with pause/resume support"""
    driver = None
    status_dict = load_status_dict()
    
    # Initialize control file
    BotControl.init_control_file()
    
    try:
        # Get data from Google Sheets
        print("📊 Connecting to Google Sheets...")
        client, sheet, phone_numbers = GoogleSheetsHandler.get_phone_numbers()
        if not phone_numbers:
            print("❌ Failed to load phone numbers from Google Sheet")
            return
        
        print(f"✅ Loaded {len(phone_numbers)} contacts from Google Sheet")
        
        # Launch Chrome (only if not running) - PRESERVE EXISTING INSTANCE
        if not launch_chrome_with_debugging():
            print("❌ Chrome setup failed. Exiting.")
            return
        
        # Setup and connect to EXISTING Chrome instance
        chrome_options = setup_chrome_options()
        service = Service(Config.CHROME_DRIVER_PATH)
        
        print(f"🔗 Connecting to Chrome at port {Config.REMOTE_DEBUGGING_PORT}...")
        driver = webdriver.Chrome(service=service, options=chrome_options)
        print("✅ Successfully connected to Chrome!")
        
        wait = WebDriverWait(driver, 20)
        
        # Check if we're on WhatsApp Web
        current_url = driver.current_url
        if "web.whatsapp.com" not in current_url:
            print("🌐 Not on WhatsApp Web, navigating...")
            driver.get("https://web.whatsapp.com/")
        
        # Wait for WhatsApp to load
        try:
            wait.until(EC.presence_of_element_located((By.ID, "side")))
            print("✅ WhatsApp Web loaded successfully.")
        except TimeoutException:
            print("❌ Timeout waiting for WhatsApp. Please ensure you're logged in.")
            print("💡 Check if WhatsApp Web is fully loaded in the browser")
            return

        print(f"\n{'='*60}")
        print(f"🚀 Starting bulk message sending to {len(phone_numbers)} contacts")
        print(f"💬 Messages will be sent in this format:")
        print(f"   Line 1: {message1[:50]}...")
        print(f"   Line 2: {message2[:50]}...")
        print(f"{'='*60}\n")

        # Get starting point from control file
        state = BotControl.get_state()
        start_index = state.get("current_index", 0)
        
        if start_index > 0:
            print(f"🔄 Resuming from position {start_index + 1}/{len(phone_numbers)}")
        
        # Process each number
        for i in range(start_index, len(phone_numbers)):
            phone_data = phone_numbers[i]
            phone_number = phone_data['cleaned']
            
            # Check for stop command
            if BotControl.should_stop():
                print("\n🛑 STOP command received. Exiting gracefully...")
                break
            
            # Check for pause command
            if not check_pause_state():
                break
            
            # Update current index
            BotControl.update_state({"current_index": i})
            
            start_time = time.time()
            try:
                formatted_number = format_indian_number(phone_data)
                if not formatted_number:
                    save_status(phone_number, NumberStatus.ERROR, status_dict)
                    continue

                # Skip if already sent
                if phone_number in status_dict and status_dict[phone_number] == NumberStatus.SENT:
                    print(f"[{i+1}/{len(phone_numbers)}] ⏭️  Skipping {formatted_number} - already sent")
                    continue

                print(f"\n[{i+1}/{len(phone_numbers)}] 🔄 Processing: {formatted_number}")
                if phone_data.get('name'):
                    print(f"   👤 Contact: {phone_data['name']}")

                # Reset to main view
                driver.find_element(By.TAG_NAME, "body").send_keys(Keys.ESCAPE)
                time.sleep(1)
                
                # Check pause/stop again
                if BotControl.should_stop():
                    break
                if not check_pause_state():
                    break
                
                # Click New Chat
                click_new_chat_button(driver, wait)
                
                # Find and clear search box
                search_box = wait.until(EC.presence_of_element_located(
                    (By.XPATH, '//div[@aria-label="Search name or number"][@contenteditable="true"]')
                ))
                clear_search_box(driver, search_box)
                
                # Type number
                print(f"⌨️  Typing number: {formatted_number}")
                for digit in formatted_number:
                    search_box.send_keys(digit)
                    time.sleep(0.15)
                
                time.sleep(10)
                
                # Check if contact found
                try:
                    no_results = driver.find_element(By.XPATH, 
                        '//span[contains(text(), "No chats, contacts or messages found")]')
                    print(f"❌ {formatted_number} not found in WhatsApp")
                    save_status(phone_number, NumberStatus.NOT_ON_WHATSAPP, status_dict)
                    # Update Google Sheet
                    GoogleSheetsHandler.update_status(sheet, phone_data['row_index'], 
                                                     NumberStatus.FAILED, phone_number)
                    continue
                except NoSuchElementException:
                    pass
                
                # Click first result
                try:
                    search_result = WebDriverWait(driver, 8).until(EC.element_to_be_clickable(
                        (By.XPATH, '//div[contains(@class, "_ak8l")][1]')
                    ))
                    driver.execute_script("arguments[0].click();", search_result)
                    print(f"💬 Opened chat for {formatted_number}")
                except TimeoutException:
                    search_box.send_keys(Keys.ENTER)
                    print(f"↵ Pressed Enter to open chat")
                
                # Wait for message box
                time.sleep(3)
                
                # Find message box with multiple selectors
                message_box = None
                selectors = [
                    '//div[@aria-label="Type a message"][@contenteditable="true"]',
                    '//div[@contenteditable="true"][@data-tab="10"]',
                    '//div[contains(@class, "lexical-rich-text-input")]//p',
                    '//div[@role="textbox"][@contenteditable="true"]'
                ]
                
                for selector in selectors:
                    try:
                        message_box = driver.find_element(By.XPATH, selector)
                        break
                    except NoSuchElementException:
                        continue
                
                if not message_box:
                    raise Exception("❌ Message box not found")
                
                # Check pause/stop before sending
                if BotControl.should_stop():
                    break
                if not check_pause_state():
                    break
                
                # Send message
                full_message = f"{message1}\n{message2}"
                message_box.click()
                time.sleep(0.5)
                
                lines = full_message.split('\n')
                for idx, line in enumerate(lines):
                    message_box.send_keys(line)
                    if idx < len(lines) - 1:
                        message_box.send_keys(Keys.SHIFT + Keys.ENTER)
                
                time.sleep(1)
                message_box.send_keys(Keys.ENTER)
                
                print(f"✅ Message sent to {formatted_number}")
                save_status(phone_number, NumberStatus.SENT, status_dict)
                
                # Update Google Sheet with "sent"
                GoogleSheetsHandler.update_status(sheet, phone_data['row_index'], 
                                                 NumberStatus.SENT, phone_number)
                
                # Update total sent
                state = BotControl.get_state()
                BotControl.update_state({"total_sent": state.get("total_sent", 0) + 1})
                
                time.sleep(3)
                
                elapsed = time.time() - start_time
                print(f"⏱️  Completed in {elapsed:.1f}s")
                
            except TimeoutException:
                print(f"⏰ Timeout for {formatted_number}")
                save_status(phone_number, NumberStatus.NO_CONTACT, status_dict)
                GoogleSheetsHandler.update_status(sheet, phone_data['row_index'], 
                                                 NumberStatus.FAILED, phone_number)
            except Exception as e:
                print(f"❌ Error processing {phone_number}: {e}")
                save_status(phone_number, NumberStatus.ERROR, status_dict)
                GoogleSheetsHandler.update_status(sheet, phone_data['row_index'], 
                                                 NumberStatus.FAILED, phone_number)
            
            # Progress update
            if (i + 1) % 5 == 0 or i == len(phone_numbers) - 1:
                state = BotControl.get_state()
                sent_count = state.get('total_sent', 0)
                progress = f"{i+1}/{len(phone_numbers)}"
                print(f"\n{'='*60}")
                print(f"📊 Progress: {progress} | ✅ Sent: {sent_count}")
                print(f"🔄 Status: {'⏸️ PAUSED' if state.get('paused') else '▶️ RUNNING'}")
                print(f"💾 Next restart will resume from position {i+1}")
                print(f"📈 Google Sheet is being updated in real-time")
                print(f"{'='*60}\n")

    except Exception as e:
        print(f"❌ Main script error: {e}")
        traceback.print_exc()
    
    finally:
        # DON'T quit driver - preserve Chrome session
        if driver:
            print("🔌 Disconnecting from Chrome (browser stays open)...")
            try:
                driver.close()  # Just close the WebDriver connection, not Chrome
            except:
                pass
        
        state = BotControl.get_state()
        print("\n" + "="*60)
        print("🎯 FINAL SUMMARY:")
        print(f"📋 Total processed: {len(status_dict)}")
        print(f"✅ Total sent: {state.get('total_sent', 0)}")
        print(f"💾 Status saved to: {Config.STATUS_PATH}")
        print(f"📊 Google Sheet updated with 'sent'/'failed' status")
        print(f"🔧 Control file: {Config.CONTROL_PATH}")
        print("💡 Chrome browser remains open for next session")
        print("="*60)


# Messages
MESSAGE1 = """Hello Sir, I am reaching out to you on behalf of *Chaitanya Healthcare*, we deal in life-saving and critical care medicines."""

MESSAGE2 = """We are a trusted wholesale supplier and trader of all types of medicines including:

• Critical Care
• Oncology  
• HIV & Anti-Virals
• Life-Saving Drugs
• Standard & Specialized Formulations

*Visit us on Google Maps:*
https://maps.app.goo.gl/EM32Jqif1eLZWkXVA

*Product Portfolio (PDF):*
https://drive.google.com/file/d/1r0kmjCXTmZ7_ulkAYXp5jAAPHPAYFxqW/view?usp=sharing

_If the link doesn't open properly, please save our number and try again via WhatsApp._

Looking forward to doing business with you!

*Warm regards,*
*Team Chaitanya Healthcare*"""


def main():
    print("\n" + "="*60)
    print("🤖 WhatsApp Bulk Messenger with Google Sheets Integration")
    print("="*60)
    print("🆕 ENHANCED FEATURES:")
    print("✅ Google Sheets integration (no more text files!)")
    print("✅ Real-time status updates in Google Sheet")
    print("✅ Pause/Resume without restarting Chrome")
    print("✅ Progress tracking with resume capability")
    print("✅ Chrome session preservation")
    print("✅ User-friendly setup guidance")
    print(f"\n📊 Google Sheet: {Config.GOOGLE_SHEETS_URL}")
    print(f"   Sheet GID: {Config.SHEET_GID}")
    print(f"📊 Status file: {Config.STATUS_PATH}")
    print(f"🎛️  Control file: {Config.CONTROL_PATH}")
    print(f"🔌 Chrome port: {Config.REMOTE_DEBUGGING_PORT}")
    print("="*60 + "\n")
    
    # Check if service account file exists
    if not os.path.exists(Config.SERVICE_ACCOUNT_FILE):
        print(f"❌ Google Service Account file not found: {Config.SERVICE_ACCOUNT_FILE}")
        print("\nTo set up Google Sheets integration:")
        print("1. Go to: https://console.cloud.google.com/")
        print("2. Create a new project or select existing one")
        print("3. Enable Google Sheets API")
        print("4. Create a Service Account and download JSON key")
        print("5. Share your Google Sheet with the service account email")
        print(f"6. Save the JSON file as: {Config.SERVICE_ACCOUNT_FILE}")
        return
    
    print("🚀 Starting message sending...")
    send_bulk_messages(MESSAGE1, MESSAGE2)


if __name__ == "__main__":
    main()