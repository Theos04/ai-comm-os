import torch
from transformers import AutoTokenizer, AutoModelForSequenceClassification
from typing import Dict, List, Tuple
import numpy as np
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
import joblib
import os

class IntentDetector:
    def __init__(self, model_type: str = "distilbert"):
        self.model_type = model_type
        self.intents = [
            "greeting", "pricing", "product_info", "order_status",
            "complaint", "technical_support", "billing", "human_help",
            "catalog_request", "appointment", "feedback", "spam"
        ]
        
        # Load appropriate model
        if model_type == "distilbert":
            self.load_transformer_model()
        else:
            self.load_classical_model()
    
    def load_transformer_model(self):
        """Load transformer-based model"""
        model_name = "distilbert-base-uncased"
        self.tokenizer = AutoTokenizer.from_pretrained(model_name)
        
        # In production, load fine-tuned model
        # For now, use base model with custom classifier
        self.model = AutoModelForSequenceClassification.from_pretrained(
            model_name, num_labels=len(self.intents)
        )
        
        # Load fine-tuned weights if available
        if os.path.exists("models/intent_model.pth"):
            self.model.load_state_dict(torch.load("models/intent_model.pth"))
        
        self.model.eval()
    
    def load_classical_model(self):
        """Load classical ML model"""
        if os.path.exists("models/tfidf_vectorizer.pkl"):
            self.vectorizer = joblib.load("models/tfidf_vectorizer.pkl")
            self.classifier = joblib.load("models/intent_classifier.pkl")
        else:
            self.vectorizer = TfidfVectorizer(max_features=1000)
            self.classifier = LogisticRegression(max_iter=1000)
            # Need training data to fit
    
    def detect_intent(self, text: str) -> Dict:
        """Detect intent from text"""
        if self.model_type == "distilbert":
            return self.detect_with_transformer(text)
        else:
            return self.detect_with_classical(text)
    
    def detect_with_transformer(self, text: str) -> Dict:
        """Use transformer model for intent detection"""
        inputs = self.tokenizer(text, return_tensors="pt", 
                              truncation=True, max_length=128)
        
        with torch.no_grad():
            outputs = self.model(**inputs)
            probabilities = torch.nn.functional.softmax(outputs.logits, dim=-1)
            predicted_idx = torch.argmax(probabilities).item()
            confidence = probabilities[0][predicted_idx].item()
        
        return {
            "intent": self.intents[predicted_idx],
            "confidence": confidence,
            "probabilities": probabilities.tolist()[0]
        }
    
    def detect_with_classical(self, text: str) -> Dict:
        """Use classical ML for intent detection"""
        if not hasattr(self, 'classifier'):
            return {"intent": "unknown", "confidence": 0.0}
        
        features = self.vectorizer.transform([text])
        probabilities = self.classifier.predict_proba(features)[0]
        predicted_idx = np.argmax(probabilities)
        
        return {
            "intent": self.intents[predicted_idx],
            "confidence": float(probabilities[predicted_idx]),
            "probabilities": probabilities.tolist()
        }
    
    def extract_entities(self, text: str) -> List[Dict]:
        """Extract named entities using rule-based and ML approaches"""
        entities = []
        
        # Simple rule-based extraction
        import re
        
        # Extract prices
        price_pattern = r'₹\s*(\d+(?:,\d+)*(?:\.\d+)?)|\b(\d+(?:,\d+)*(?:\.\d+)?)\s*(rs|rupees)'
        prices = re.findall(price_pattern, text.lower())
        if prices:
            for price in prices:
                entities.append({
                    "type": "price",
                    "value": price[0] or price[1],
                    "text": price[0] or price[1]
                })
        
        # Extract product names (simplified)
        product_keywords = ['tablet', 'medicine', 'device', 'machine', 'product', 'kit']
        words = text.lower().split()
        for word in words:
            if word in product_keywords:
                entities.append({
                    "type": "product",
                    "value": word,
                    "text": word
                })
        
        return entities
    
    def analyze_sentiment(self, text: str) -> float:
        """Analyze sentiment score (-1 to 1)"""
        from textblob import TextBlob
        
        analysis = TextBlob(text)
        return analysis.sentiment.polarity

# MiniLM variant for faster inference
class MiniLMIntentDetector(IntentDetector):
    def __init__(self):
        self.model_name = "sentence-transformers/all-MiniLM-L6-v2"
        super().__init__("minilm")
    
    def load_transformer_model(self):
        from sentence_transformers import SentenceTransformer, util
        
        self.model = SentenceTransformer(self.model_name)
        # Load intent classification head
        if os.path.exists("models/minilm_intent_classifier.pkl"):
            self.classifier = joblib.load("models/minilm_intent_classifier.pkl")