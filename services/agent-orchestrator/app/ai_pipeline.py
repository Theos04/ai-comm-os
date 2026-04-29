import joblib
import numpy as np
from datetime import datetime
from transformers import pipeline
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.ensemble import RandomForestClassifier
import pickle
import os

class AIPipeline:
    def __init__(self, model_dir="models"):
        self.model_dir = model_dir
        self.models_loaded = False
        self.vectorizer = None
        
        try:
            os.makedirs(model_dir, exist_ok=True)
            self.load_models()
            print("🤖 AI Pipeline initialized")
        except Exception as e:
            print(f"⚠️ AI Pipeline init failed: {e}")
            self.initialize_fallback_models()
    
    def load_models(self):
        """Load trained models"""
        try:
            # Load sentiment analyzer
            self.sentiment_analyzer = pipeline("sentiment-analysis")
            
            # Try to load custom models
            model_path = os.path.join(self.model_dir, "intent_classifier.pkl")
            if os.path.exists(model_path):
                with open(model_path, 'rb') as f:
                    self.intent_classifier = pickle.load(f)
            else:
                self.intent_classifier = None
            
            vectorizer_path = os.path.join(self.model_dir, "vectorizer.pkl")
            if os.path.exists(vectorizer_path):
                with open(vectorizer_path, 'rb') as f:
                    self.vectorizer = pickle.load(f)
            
            self.models_loaded = True
        except Exception as e:
            print(f"⚠️ Model loading failed: {e}")
            self.initialize_fallback_models()
    
    def initialize_fallback_models(self):
        """Initialize rule-based fallback models"""
        print("📝 Initializing rule-based models")
        self.sentiment_analyzer = None
        self.intent_classifier = None
        self.vectorizer = None
        self.models_loaded = True
    
    def analyze_message(self, message, context=None):
        """Analyze single message"""
        if not self.models_loaded:
            return self.rule_based_analysis(message, context)
        
        try:
            # Sentiment analysis
            if self.sentiment_analyzer:
                sentiment_result = self.sentiment_analyzer(message[:512])[0]
                sentiment = {
                    'label': sentiment_result['label'],
                    'score': float(sentiment_result['score'])
                }
            else:
                sentiment = self.rule_based_sentiment(message)
            
            # Intent detection
            intents = self.detect_intents_ml(message) if self.intent_classifier else self.detect_intents_rule(message)
            
            # Urgency scoring
            urgency = self.calculate_urgency(message, context)
            
            # Lead scoring
            lead_score = self.calculate_lead_score(context) if context else 0
            
            return {
                'sentiment': sentiment,
                'intents': intents,
                'urgency_score': urgency,
                'lead_score': lead_score,
                'recommended_actions': self.suggest_actions(intents, sentiment, lead_score),
                'timestamp': datetime.now().isoformat(),
                'analysis_type': 'ml' if self.intent_classifier else 'rule_based'
            }
        except Exception as e:
            print(f"⚠️ AI analysis failed: {e}")
            return self.rule_based_analysis(message, context)
    
    def rule_based_sentiment(self, message):
        """Rule-based sentiment analysis"""
        positive_words = ['good', 'great', 'excellent', 'thanks', 'thank', 'happy', 'pleased']
        negative_words = ['bad', 'poor', 'terrible', 'angry', 'unhappy', 'disappointed', 'problem']
        
        message_lower = message.lower()
        positive_count = sum(1 for word in positive_words if word in message_lower)
        negative_count = sum(1 for word in negative_words if word in message_lower)
        
        if positive_count > negative_count:
            return {'label': 'POSITIVE', 'score': 0.7}
        elif negative_count > positive_count:
            return {'label': 'NEGATIVE', 'score': 0.7}
        else:
            return {'label': 'NEUTRAL', 'score': 0.5}
    
    def detect_intents_ml(self, message):
        """ML-based intent detection"""
        try:
            if not self.vectorizer or not self.intent_classifier:
                return self.detect_intents_rule(message)
            
            # Transform and predict
            features = self.vectorizer.transform([message])
            prediction = self.intent_classifier.predict(features)[0]
            probability = self.intent_classifier.predict_proba(features).max()
            
            if probability > 0.6:
                return [prediction]
            else:
                return self.detect_intents_rule(message)
        except:
            return self.detect_intents_rule(message)
    
    def detect_intents_rule(self, message):
        """Rule-based intent detection"""
        intents = []
        message_lower = message.lower()
        
        intent_patterns = {
            'price_inquiry': ['price', 'cost', 'how much', 'rate', '₹', '$'],
            'product_inquiry': ['product', 'item', 'stock', 'available', 'do you have', 'sell'],
            'purchase_intent': ['buy', 'purchase', 'order', 'want to buy', 'interested in', 'take'],
            'complaint': ['complaint', 'issue', 'problem', 'not working', 'broken', 'wrong'],
            'gratitude': ['thank', 'thanks', 'appreciate', 'grateful'],
            'contact_request': ['call', 'contact', 'speak', 'talk', 'meet'],
            'delivery_inquiry': ['delivery', 'shipping', 'dispatch', 'when will', 'arrive'],
            'discount_request': ['discount', 'offer', 'deal', 'cheaper', 'reduce']
        }
        
        for intent, patterns in intent_patterns.items():
            if any(pattern in message_lower for pattern in patterns):
                intents.append(intent)
        
        return intents if intents else ['general_inquiry']
    
    def calculate_urgency(self, message, context):
        """Calculate urgency score (0-10)"""
        urgency_keywords = ['urgent', 'asap', 'immediately', 'emergency', 'now', 'quick', 'fast']
        message_lower = message.lower()
        
        score = 1  # Base score
        
        # Keyword urgency
        for keyword in urgency_keywords:
            if keyword in message_lower:
                score += 3
        
        # Punctuation urgency
        score += message.count('?') * 0.5
        score += message.count('!') * 0.3
        
        # Caps lock urgency
        caps_words = [word for word in message.split() if word.isupper() and len(word) > 2]
        score += len(caps_words) * 0.5
        
        # Time-sensitive words
        time_words = ['today', 'now', 'immediate', 'quick', 'right now']
        for word in time_words:
            if word in message_lower:
                score += 1
        
        # Context-based urgency
        if context:
            if context.get('previous_urgent', False):
                score += 2
            if context.get('response_time', 0) > 3600:  # > 1 hour
                score += 1
        
        return min(max(score, 1), 10)
    
    def calculate_lead_score(self, context):
        """Calculate lead score (0-100)"""
        if not context:
            return 0
        
        score = 0
        
        # Engagement factors
        if context.get('message_count', 0) > 10:
            score += 25
        elif context.get('message_count', 0) > 5:
            score += 15
        elif context.get('message_count', 0) > 2:
            score += 10
        
        # Recency factor
        if context.get('last_contact_days', 365) < 7:
            score += 20
        elif context.get('last_contact_days', 365) < 30:
            score += 10
        
        # Intent factor
        if context.get('last_intent') == 'purchase_intent':
            score += 30
        elif context.get('last_intent') == 'product_inquiry':
            score += 20
        elif context.get('last_intent') == 'price_inquiry':
            score += 15
        
        # Response time factor
        avg_response = context.get('avg_response_time', 3600)
        if avg_response < 300:  # < 5 minutes
            score += 20
        elif avg_response < 1800:  # < 30 minutes
            score += 10
        
        # History factor
        if context.get('has_purchased', False):
            score += 25
        if context.get('is_repeat_customer', False):
            score += 20
        
        return min(score, 100)
    
    def suggest_actions(self, intents, sentiment, lead_score):
        """Suggest actions based on analysis"""
        actions = []
        
        # Purchase intent actions
        if 'purchase_intent' in intents:
            if lead_score > 60:
                actions.append({
                    'action': 'send_quotation',
                    'priority': 'high',
                    'reason': 'High intent hot lead'
                })
            else:
                actions.append({
                    'action': 'send_product_catalog',
                    'priority': 'medium',
                    'reason': 'Purchase intent detected'
                })
        
        # Complaint handling
        if 'complaint' in intents or sentiment.get('label') == 'NEGATIVE':
            actions.append({
                'action': 'escalate_to_manager',
                'priority': 'high',
                'reason': 'Complaint/negative sentiment'
            })
        
        # Product inquiries
        if 'product_inquiry' in intents and 'purchase_intent' not in intents:
            actions.append({
                'action': 'send_product_details',
                'priority': 'medium',
                'reason': 'Product inquiry'
            })
        
        # Contact requests
        if 'contact_request' in intents:
            if lead_score > 40:
                actions.append({
                    'action': 'schedule_call',
                    'priority': 'medium',
                    'reason': 'Contact request from warm lead'
                })
            else:
                actions.append({
                    'action': 'provide_contact_info',
                    'priority': 'low',
                    'reason': 'Contact request'
                })
        
        # Followup for high scores
        if lead_score > 50 and not actions:
            actions.append({
                'action': 'schedule_followup',
                'priority': 'medium',
                'delay_hours': 24,
                'reason': 'High lead score'
            })
        
        # Always acknowledge
        if not any(a['action'] in ['send_quotation', 'escalate_to_manager'] for a in actions):
            actions.append({
                'action': 'acknowledge_message',
                'priority': 'low',
                'reason': 'Standard response'
            })
        
        return actions
    
    def analyze_conversation_thread(self, messages):
        """Analyze entire conversation thread"""
        if not messages:
            return {}
        
        # Combine all messages
        full_conversation = " ".join([msg.get('text', '') for msg in messages if msg.get('text')])
        
        # Calculate conversation metrics
        inbound_count = sum(1 for msg in messages if msg.get('direction') == 'in')
        outbound_count = sum(1 for msg in messages if msg.get('direction') == 'out')
        
        # Get context
        context = {
            'message_count': len(messages),
            'inbound_count': inbound_count,
            'outbound_count': outbound_count,
            'customer_initiated': messages[0].get('direction') == 'in' if messages else False,
            'last_intent': self.detect_intents_rule(messages[-1].get('text', ''))[0] if messages else 'general_inquiry'
        }
        
        # Analyze last message
        last_msg = messages[-1] if messages else {}
        analysis = self.analyze_message(last_msg.get('text', ''), context)
        
        # Add conversation-level insights
        analysis['conversation_summary'] = self.summarize_conversation(full_conversation)
        analysis['key_topics'] = self.extract_key_topics(full_conversation)
        analysis['next_best_action'] = self.determine_next_best_action(messages, analysis)
        analysis['engagement_ratio'] = inbound_count / max(outbound_count, 1)
        
        return analysis
    
    def summarize_conversation(self, conversation, max_length=200):
        """Generate conversation summary"""
        if len(conversation) <= max_length:
            return conversation
        
        # Simple truncation with context preservation
        sentences = conversation.split('.')
        if len(sentences) > 2:
            summary = '. '.join(sentences[:2]) + '.'
            if len(summary) < max_length:
                return summary
        
        return conversation[:max_length] + "..."
    
    def extract_key_topics(self, conversation):
        """Extract key topics from conversation"""
        topics = []
        conversation_lower = conversation.lower()
        
        topic_keywords = {
            'price': ['price', 'cost', 'rate', 'how much', '₹', '$', 'expensive', 'cheap'],
            'delivery': ['delivery', 'shipping', 'dispatch', 'arrive', 'when', 'time', 'days'],
            'quality': ['quality', 'good', 'bad', 'excellent', 'poor', 'better', 'best', 'worst'],
            'support': ['help', 'support', 'assistance', 'issue', 'problem', 'fix', 'resolve'],
            'payment': ['payment', 'pay', 'cash', 'online', 'upi', 'card', 'bank', 'transfer'],
            'discount': ['discount', 'offer', 'deal', 'cheaper', 'reduce', 'less', 'bargain'],
            'specifications': ['size', 'color', 'model', 'spec', 'feature', 'capacity', 'weight'],
            'warranty': ['warranty', 'guarantee', 'return', 'exchange', 'refund']
        }
        
        for topic, keywords in topic_keywords.items():
            if any(keyword in conversation_lower for keyword in keywords):
                topics.append(topic)
        
        return list(set(topics)) if topics else ['general_discussion']
    
    def determine_next_best_action(self, messages, analysis):
        """Determine next best action"""
        intents = analysis.get('intents', [])
        lead_score = analysis.get('lead_score', 0)
        urgency = analysis.get('urgency_score', 0)
        
        if urgency > 8:
            return {
                'action': 'immediate_response',
                'priority': 'critical',
                'timeframe': '15 minutes'
            }
        
        if 'complaint' in intents:
            return {
                'action': 'escalate_and_apologize',
                'priority': 'high',
                'timeframe': '1 hour'
            }
        
        if 'purchase_intent' in intents and lead_score > 70:
            return {
                'action': 'send_quotation_and_contact',
                'priority': 'high',
                'timeframe': '2 hours'
            }
        
        if lead_score > 60:
            return {
                'action': 'personalized_followup',
                'priority': 'medium',
                'timeframe': '24 hours'
            }
        
        if analysis.get('engagement_ratio', 0) > 1.5:
            return {
                'action': 'engagement_followup',
                'priority': 'medium',
                'timeframe': '48 hours'
            }
        
        return {
            'action': 'standard_acknowledgement',
            'priority': 'low',
            'timeframe': 'when available'
        }
    
    def rule_based_analysis(self, message, context):
        """Fallback rule-based analysis"""
        intents = self.detect_intents_rule(message)
        sentiment = self.rule_based_sentiment(message)
        urgency = self.calculate_urgency(message, context)
        
        return {
            'sentiment': sentiment,
            'intents': intents,
            'urgency_score': urgency,
            'lead_score': context.get('lead_score', 0) if context else 0,
            'recommended_actions': self.suggest_actions(intents, sentiment, 0),
            'timestamp': datetime.now().isoformat(),
            'analysis_type': 'rule_based'
        }
    
    def train_intent_model(self, training_data):
        """Train intent classification model"""
        try:
            # Prepare data
            texts = [item['text'] for item in training_data]
            labels = [item['intent'] for item in training_data]
            
            # Create vectorizer
            self.vectorizer = TfidfVectorizer(max_features=1000, stop_words='english')
            X = self.vectorizer.fit_transform(texts)
            
            # Train classifier
            self.intent_classifier = RandomForestClassifier(n_estimators=100, random_state=42)
            self.intent_classifier.fit(X, labels)
            
            # Save models
            with open(os.path.join(self.model_dir, "intent_classifier.pkl"), 'wb') as f:
                pickle.dump(self.intent_classifier, f)
            
            with open(os.path.join(self.model_dir, "vectorizer.pkl"), 'wb') as f:
                pickle.dump(self.vectorizer, f)
            
            print("✅ Intent model trained and saved")
            return True
        except Exception as e:
            print(f"❌ Training failed: {e}")
            return False