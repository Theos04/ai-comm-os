from typing import Dict, List, Optional
import json
from datetime import datetime
from .intent_detector import IntentDetector
from .mongo_vector_store import VectorMemory

class ResponseGenerator:
    def __init__(self, db, vector_memory: VectorMemory):
        self.db = db
        self.vector_memory = vector_memory
        self.intent_detector = IntentDetector()
        
        # Load response templates
        self.templates = self.load_templates()
    
    def load_templates(self) -> Dict:
        """Load response templates from file"""
        try:
            with open("response_templates.json", "r") as f:
                return json.load(f)
        except:
            return {
                "greeting": {
                    "hi": ["नमस्ते! मैं कैसे मदद कर सकता हूं?", "Hello! How can I help you today?"],
                    "en": ["Hello! How can I help you today?"]
                },
                "pricing": {
                    "hi": ["कृपया मुझे बताएं कि आप किस उत्पाद की कीमत जानना चाहते हैं?"],
                    "en": ["Please let me know which product price you're interested in?"]
                },
                "product_info": {
                    "hi": ["मैं आपको उत्पाद विवरण भेज सकता हूं। कृपया उत्पाद का नाम बताएं।"],
                    "en": ["I can send you product details. Please specify the product name."]
                },
                "human_help": {
                    "hi": ["मैं एक मानव प्रतिनिधि को कॉल करवाता हूं। कृपया 2 मिनट प्रतीक्षा करें।"],
                    "en": ["I'll connect you with a human representative. Please wait 2 minutes."]
                }
            }
    
    def generate_response(self, customer_id: str, message: str, 
                         context: Dict = None) -> Dict:
        """Generate personalized response"""
        
        # 1. Detect intent
        intent_result = self.intent_detector.detect_intent(message)
        
        # 2. Extract entities
        entities = self.intent_detector.extract_entities(message)
        
        # 3. Analyze sentiment
        sentiment = self.intent_detector.analyze_sentiment(message)
        
        # 4. Get customer context
        customer = self.db.get_customer(customer_id)
        language = customer.get('primary_language', 'hi')
        
        # 5. Retrieve relevant memories
        memories = self.vector_memory.search_similar(
            customer_id, 
            self.get_text_embedding(message)
        )
        
        # 6. Determine if human escalation needed
        needs_human = self.should_escalate_to_human(
            intent_result, sentiment, context
        )
        
        if needs_human:
            return self.handle_human_escalation(customer_id, message, intent_result)
        
        # 7. Generate response based on intent and personalization
        response_text = self.formulate_response(
            intent_result['intent'], 
            language, 
            customer,
            memories,
            entities
        )
        
        # 8. Log everything
        self.log_interaction(customer_id, message, intent_result, 
                           response_text, entities, sentiment)
        
        return {
            "response": response_text,
            "intent": intent_result['intent'],
            "confidence": intent_result['confidence'],
            "needs_human": False,
            "entities": entities,
            "personalized": True
        }
    
    def get_text_embedding(self, text: str) -> List[float]:
        """Get text embedding for similarity search"""
        # Simple placeholder - use SentenceTransformer in production
        import hashlib
        hash_obj = hashlib.md5(text.encode())
        return [float(byte) / 255.0 for byte in hash_obj.digest()][:128]
    
    def should_escalate_to_human(self, intent_result: Dict, 
                                sentiment: float, context: Dict) -> bool:
        """Determine if human escalation is needed"""
        
        # Escalate based on intent
        if intent_result['intent'] in ['human_help', 'complaint', 'technical_support']:
            return True
        
        # Escalate based on sentiment
        if sentiment < -0.5:  # Very negative
            return True
        
        # Escalate based on confidence
        if intent_result['confidence'] < 0.3:
            return True
        
        # Check context for previous escalation requests
        if context and context.get('escalation_attempts', 0) >= 2:
            return True
        
        return False
    
    def handle_human_escalation(self, customer_id: str, message: str, 
                               intent_result: Dict) -> Dict:
        """Handle human escalation with notifications"""
        
        # 1. Log escalation request
        self.db.log_action(customer_id, {
            "action_type": "human_escalation",
            "input_context": {
                "message": message,
                "intent": intent_result
            },
            "output": "escalation_initiated",
            "outcome": "pending"
        })
        
        # 2. Send notifications
        self.send_escalation_notifications(customer_id, message)
        
        # 3. Return holding message
        return {
            "response": "I'm connecting you with a human representative. Please wait a moment...",
            "intent": "human_help",
            "needs_human": True,
            "escalation_id": f"esc_{datetime.now().timestamp()}"
        }
    
    def send_escalation_notifications(self, customer_id: str, message: str):
        """Send notifications for human escalation"""
        
        # 1. Send to mobile app (via Firebase/OneSignal)
        # 2. Send to Google Sheets
        # 3. Send to WhatsApp (admin group)
        # 4. Send to watch
        # 5. Trigger vibration on Termux
        
        print(f"🚨 ESCALATION NEEDED for customer {customer_id}")
        print(f"Message: {message}")
        
        # Google Sheets integration
        try:
            import gspread
            from oauth2client.service_account import ServiceAccountCredentials
            
            scope = ['https://spreadsheets.google.com/feeds',
                    'https://www.googleapis.com/auth/drive']
            creds = ServiceAccountCredentials.from_json_keyfile_name(
                'credentials.json', scope)
            client = gspread.authorize(creds)
            
            sheet = client.open("WhatsApp Escalations").sheet1
            sheet.append_row([
                datetime.now().isoformat(),
                customer_id,
                message,
                "PENDING"
            ])
        except Exception as e:
            print(f"Google Sheets error: {e}")
    
    def formulate_response(self, intent: str, language: str, 
                          customer: Dict, memories: List, 
                          entities: List) -> str:
        """Formulate personalized response"""
        
        # Get base template
        templates = self.templates.get(intent, {})
        base_responses = templates.get(language, templates.get('en', [""]))
        
        if not base_responses:
            base_responses = ["I understand. How can I assist you further?"]
        
        # Personalize based on memories
        personalized_response = self.personalize_response(
            base_responses[0], customer, memories, entities
        )
        
        return personalized_response
    
    def personalize_response(self, base_response: str, customer: Dict, 
                           memories: List, entities: List) -> str:
        """Personalize response based on customer memory"""
        
        response = base_response
        
        # Add personalization if we have customer name
        if customer.get('display_name'):
            name = customer['display_name'].split()[0]
            response = f"{name}, {response}"
        
        # Reference previous interactions from memories
        if memories:
            last_memory = memories[0]
            if last_memory['source'] == 'preference':
                # Add preference acknowledgment
                if "prefers call" in last_memory['content'].lower():
                    response += " Would you prefer a call instead?"
        
        return response
    
    def log_interaction(self, customer_id: str, message: str, 
                       intent_result: Dict, response: str, 
                       entities: List, sentiment: float):
        """Log the complete interaction"""
        
        # Log intent snapshot
        self.db.log_intent(customer_id, {
            "intent": intent_result['intent'],
            "entities": entities,
            "sentiment": sentiment,
            "confidence": intent_result['confidence']
        })
        
        # Log action
        self.db.log_action(customer_id, {
            "action_type": "auto_reply",
            "input_context": {
                "message": message,
                "intent": intent_result
            },
            "output": response,
            "outcome": "sent"
        })
        
        # Update conversation
        self.db.update_conversation(customer_id, {
            "role": "assistant",
            "text": response,
            "timestamp": datetime.now().isoformat()
        }, intent_result['intent'])