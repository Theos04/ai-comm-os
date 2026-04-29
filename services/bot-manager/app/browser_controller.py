import os
import time
from selenium import webdriver
from selenium.webdriver.chrome.options import Options
from selenium.webdriver.chrome.service import Service
from webdriver_manager.chrome import ChromeDriverManager
from .config import Config

class BrowserController:
    def __init__(self):
        self.drivers = {}

    def get_driver(self, bot_type: str):
        if bot_type in self.drivers:
            try:
                # Check if driver is still alive
                self.drivers[bot_type].current_url
                return self.drivers[bot_type]
            except:
                print(f"Driver for {bot_type} is dead, reconnecting...")
                del self.drivers[bot_type]

        # Connect to remote Chrome instance
        if Config.USE_EXTERNAL_BROWSER:
            host = "host.docker.internal"
        else:
            host = f"chrome-{bot_type}"
            
        port = Config.REMOTE_DEBUGGING_PORT_AIBOT if bot_type == "ai" else Config.REMOTE_DEBUGGING_PORT_BULKY
        
        chrome_options = Options()
        chrome_options.add_experimental_option("debuggerAddress", f"{host}:{port}")
        
        # Use ChromeDriverManager to handle binary
        try:
            service = Service(ChromeDriverManager().install())
            driver = webdriver.Chrome(service=service, options=chrome_options)
            self.drivers[bot_type] = driver
            return driver
        except Exception as e:
            print(f"Error connecting to Chrome debugger for {bot_type}: {e}")
            return None

    def close_all(self):
        for bot_type, driver in self.drivers.items():
            try:
                driver.quit()
            except:
                pass
        self.drivers = {}
