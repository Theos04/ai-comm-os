import pymongo
from pymongo import MongoClient
from datetime import datetime
import json
from typing import Dict, List, Optional, Any

class MultiDatabaseManager:
    def __init__(self, config: Dict):
        self.config = config
        self.clients = {}
        self.databases = {}
        self.init_databases()
    
    def init_databases(self):
        """Initialize all MongoDB databases"""
        try:
            client = MongoClient(
                self.config['host'],
                self.config['port']
            )
            
            for db_name, db_alias in self.config['databases'].items():
                self.databases[db_alias] = client[db_alias]
                print(f"✅ Connected to MongoDB: {db_alias}")
            
            self.create_indexes()
            print("📊 Multi-database system initialized")
            
        except Exception as e:
            print(f"❌ MongoDB connection failed: {e}")
            self.databases = {}
    
    def create_indexes(self):
        """Create indexes for better performance"""
        # Core database indexes
        if 'whatsapp_core' in self.databases:
            core_db = self.databases['whatsapp_core']
            core_db.customers.create_index([('phone', pymongo.ASCENDING)], unique=True)
            core_db.customers.create_index([('lead_score', pymongo.DESCENDING)])
            core_db.customers.create_index([('last_contact', pymongo.DESCENDING)])
            core_db.contacts.create_index([('phone', pymongo.ASCENDING)], unique=True)
        
        # WhatsApp chats indexes
        if 'whatsapp_chats' in self.databases:
            chat_db = self.databases['whatsapp_chats']
            chat_db.conversations.create_index([('phone', pymongo.ASCENDING), ('timestamp', pymongo.DESCENDING)])
            chat_db.conversations.create_index([('uid', pymongo.ASCENDING)])
            chat_db.messages.create_index([('conversation_id', pymongo.ASCENDING), ('timestamp', pymongo.ASCENDING)])
        
        # Analytics indexes
        if 'ai_analytics' in self.databases:
            analytics_db = self.databases['ai_analytics']
            analytics_db.analyses.create_index([('phone', pymongo.ASCENDING), ('timestamp', pymongo.DESCENDING)])
            analytics_db.analyses.create_index([('lead_score', pymongo.DESCENDING)])
            analytics_db.analyses.create_index([('intents', pymongo.ASCENDING)])
    
    # ========== CORE DATABASE OPERATIONS ==========
    
    def save_customer(self, customer_data: Dict) -> bool:
        """Save customer to core database"""
        try:
            if 'whatsapp_core' not in self.databases:
                return False
            
            core_db = self.databases['whatsapp_core']
            
            # Prepare customer document
            customer_doc = {
                'uid': customer_data.get('uid'),
                'name': customer_data.get('name', ''),
                'phone': customer_data.get('phone', ''),
                'email': customer_data.get('email', ''),
                'company': customer_data.get('company', ''),
                'notes': customer_data.get('notes', ''),
                'tags': customer_data.get('tags', []),
                'lead_score': customer_data.get('lead_score', 0),
                'status': customer_data.get('status', 'active'),
                'source': customer_data.get('source', 'whatsapp'),
                'first_contact': customer_data.get('first_contact', datetime.now().isoformat()),
                'last_contact': customer_data.get('last_contact', datetime.now().isoformat()),
                'last_analysis': customer_data.get('last_analysis', {}),
                'preferences': customer_data.get('preferences', {}),
                'metadata': customer_data.get('metadata', {}),
                'created_at': datetime.now(),
                'updated_at': datetime.now()
            }
            
            # Update or insert
            result = core_db.customers.update_one(
                {'phone': customer_doc['phone']},
                {'$set': customer_doc},
                upsert=True
            )
            
            # Also save to contacts collection
            contact_doc = {
                'uid': customer_doc['uid'],
                'name': customer_doc['name'],
                'phone': customer_doc['phone'],
                'type': 'customer',
                'source': 'whatsapp',
                'created_at': datetime.now()
            }
            
            core_db.contacts.update_one(
                {'phone': contact_doc['phone']},
                {'$set': contact_doc},
                upsert=True
            )
            
            return result.acknowledged
            
        except Exception as e:
            print(f"❌ Save customer failed: {e}")
            return False
    
    def get_customer_by_phone(self, phone: str) -> Optional[Dict]:
        """Get customer by phone number"""
        try:
            if 'whatsapp_core' not in self.databases:
                return None
            
            core_db = self.databases['whatsapp_core']
            customer = core_db.customers.find_one({'phone': phone})
            
            if customer:
                # Convert ObjectId to string
                customer['_id'] = str(customer['_id'])
                return customer
            
            return None
            
        except Exception as e:
            print(f"❌ Get customer failed: {e}")
            return None
    
    def update_customer_lead_score(self, phone: str, lead_score: int) -> bool:
        """Update customer lead score"""
        try:
            if 'whatsapp_core' not in self.databases:
                return False
            
            core_db = self.databases['whatsapp_core']
            
            result = core_db.customers.update_one(
                {'phone': phone},
                {
                    '$set': {
                        'lead_score': lead_score,
                        'updated_at': datetime.now()
                    }
                }
            )
            
            return result.modified_count > 0
            
        except Exception as e:
            print(f"❌ Update lead score failed: {e}")
            return False
    
    def get_all_customers(self, filters: Dict = None) -> List[Dict]:
        """Get all customers with optional filters"""
        try:
            if 'whatsapp_core' not in self.databases:
                return []
            
            core_db = self.databases['whatsapp_core']
            query = filters or {}
            
            customers = list(core_db.customers.find(query).sort('last_contact', -1).limit(100))
            
            # Convert ObjectIds to strings
            for customer in customers:
                customer['_id'] = str(customer['_id'])
            
            return customers
            
        except Exception as e:
            print(f"❌ Get customers failed: {e}")
            return []
    
    # ========== WHATSAPP DATABASE OPERATIONS ==========
    
    def save_conversation(self, uid: str, phone: str, messages: List[Dict], analysis: Dict = None) -> str:
        """Save conversation to WhatsApp database"""
        try:
            if 'whatsapp_chats' not in self.databases:
                return ""
            
            chat_db = self.databases['whatsapp_chats']
            
            # Create conversation document
            conversation_id = f"conv_{uid}_{int(datetime.now().timestamp())}"
            
            conversation_doc = {
                'conversation_id': conversation_id,
                'uid': uid,
                'phone': phone,
                'message_count': len(messages),
                'start_time': messages[0].get('time', '') if messages else '',
                'end_time': messages[-1].get('time', '') if messages else '',
                'has_attachments': any('image' in msg.get('type', '') for msg in messages),
                'ai_analysis': analysis or {},
                'summary': analysis.get('conversation_summary', '') if analysis else '',
                'key_topics': analysis.get('key_topics', []) if analysis else [],
                'timestamp': datetime.now()
            }
            
            # Save conversation
            chat_db.conversations.insert_one(conversation_doc)
            
            # Save individual messages
            message_docs = []
            for idx, msg in enumerate(messages):
                message_doc = {
                    'conversation_id': conversation_id,
                    'message_index': idx,
                    'direction': msg.get('direction', 'unknown'),
                    'text': msg.get('text', ''),
                    'timestamp': msg.get('time', ''),
                    'has_media': 'image' in msg.get('type', ''),
                    'ai_tags': self._extract_message_tags(msg, analysis) if analysis else [],
                    'created_at': datetime.now()
                }
                message_docs.append(message_doc)
            
            if message_docs:
                chat_db.messages.insert_many(message_docs)
            
            return conversation_id
            
        except Exception as e:
            print(f"❌ Save conversation failed: {e}")
            return ""
    
    def get_conversation_history(self, phone: str, limit: int = 10) -> List[Dict]:
        """Get conversation history for a phone number"""
        try:
            if 'whatsapp_chats' not in self.databases:
                return []
            
            chat_db = self.databases['whatsapp_chats']
            
            conversations = list(chat_db.conversations.find(
                {'phone': phone}
            ).sort('timestamp', -1).limit(limit))
            
            for conv in conversations:
                conv['_id'] = str(conv['_id'])
                # Get messages for this conversation
                messages = list(chat_db.messages.find(
                    {'conversation_id': conv['conversation_id']}
                ).sort('message_index', 1))
                
                for msg in messages:
                    msg['_id'] = str(msg['_id'])
                
                conv['messages'] = messages
            
            return conversations
            
        except Exception as e:
            print(f"❌ Get conversation history failed: {e}")
            return []
    
    def _extract_message_tags(self, message: Dict, analysis: Dict) -> List[str]:
        """Extract AI tags for individual message"""
        tags = []
        text = message.get('text', '').lower()
        
        # Check for intent keywords
        intents = analysis.get('intents', [])
        if 'purchase_intent' in intents and any(word in text for word in ['buy', 'purchase', 'order']):
            tags.append('purchase_mention')
        
        if 'complaint' in intents and any(word in text for word in ['problem', 'issue', 'not working']):
            tags.append('complaint_mention')
        
        if 'price_inquiry' in intents and any(word in text for word in ['price', 'cost', 'how much']):
            tags.append('price_mention')
        
        # Sentiment tags
        sentiment = analysis.get('sentiment', {}).get('label', 'NEUTRAL')
        if sentiment == 'POSITIVE':
            tags.append('positive')
        elif sentiment == 'NEGATIVE':
            tags.append('negative')
        
        return tags
    
    # ========== ANALYTICS DATABASE OPERATIONS ==========
    
    def save_ai_analysis(self, uid: str, phone: str, analysis: Dict) -> bool:
        """Save AI analysis to analytics database"""
        try:
            if 'ai_analytics' not in self.databases:
                return False
            
            analytics_db = self.databases['ai_analytics']
            
            analysis_doc = {
                'uid': uid,
                'phone': phone,
                'timestamp': datetime.now(),
                'lead_score': analysis.get('lead_score', 0),
                'sentiment': analysis.get('sentiment', {}),
                'intents': analysis.get('intents', []),
                'urgency_score': analysis.get('urgency_score', 0),
                'recommended_actions': analysis.get('recommended_actions', []),
                'conversation_summary': analysis.get('conversation_summary', ''),
                'key_topics': analysis.get('key_topics', []),
                'next_best_action': analysis.get('next_best_action', {}),
                'analysis_type': analysis.get('analysis_type', 'unknown'),
                'engagement_ratio': analysis.get('engagement_ratio', 0),
                'metadata': analysis.get('metadata', {})
            }
            
            result = analytics_db.analyses.insert_one(analysis_doc)
            return result.acknowledged
            
        except Exception as e:
            print(f"❌ Save AI analysis failed: {e}")
            return False
    
    def get_analytics_summary(self, days: int = 7) -> Dict:
        """Get analytics summary for the last N days"""
        try:
            if 'ai_analytics' not in self.databases:
                return {}
            
            analytics_db = self.databases['ai_analytics']
            start_date = datetime.now().replace(hour=0, minute=0, second=0, microsecond=0) - timedelta(days=days)
            
            # Total analyses
            total = analytics_db.analyses.count_documents({
                'timestamp': {'$gte': start_date}
            })
            
            # Average lead score
            pipeline = [
                {'$match': {'timestamp': {'$gte': start_date}}},
                {'$group': {'_id': None, 'avg_lead_score': {'$avg': '$lead_score'}}}
            ]
            avg_score_result = list(analytics_db.analyses.aggregate(pipeline))
            avg_lead_score = avg_score_result[0]['avg_lead_score'] if avg_score_result else 0
            
            # Top intents
            pipeline = [
                {'$match': {'timestamp': {'$gte': start_date}}},
                {'$unwind': '$intents'},
                {'$group': {'_id': '$intents', 'count': {'$sum': 1}}},
                {'$sort': {'count': -1}},
                {'$limit': 5}
            ]
            top_intents = list(analytics_db.analyses.aggregate(pipeline))
            
            # Sentiment distribution
            pipeline = [
                {'$match': {'timestamp': {'$gte': start_date}}},
                {'$group': {'_id': '$sentiment.label', 'count': {'$sum': 1}}}
            ]
            sentiment_dist = list(analytics_db.analyses.aggregate(pipeline))
            
            # Urgent conversations
            urgent_count = analytics_db.analyses.count_documents({
                'timestamp': {'$gte': start_date},
                'urgency_score': {'$gte': 7}
            })
            
            return {
                'total_analyses': total,
                'avg_lead_score': round(avg_lead_score, 2),
                'top_intents': [{'intent': i['_id'], 'count': i['count']} for i in top_intents],
                'sentiment_distribution': [{'sentiment': s['_id'], 'count': s['count']} for s in sentiment_dist],
                'urgent_conversations': urgent_count,
                'time_period_days': days
            }
            
        except Exception as e:
            print(f"❌ Get analytics summary failed: {e}")
            return {}
    
    # ========== PRODUCT DATABASE OPERATIONS ==========
    
    def save_product_inquiry(self, customer_id: str, product_data: Dict) -> bool:
        """Save product inquiry to product database"""
        try:
            if 'product_catalog' not in self.databases:
                return False
            
            product_db = self.databases['product_catalog']
            
            inquiry_doc = {
                'customer_id': customer_id,
                'product_name': product_data.get('product_name', ''),
                'product_category': product_data.get('category', ''),
                'inquiry_type': product_data.get('inquiry_type', 'general'),
                'timestamp': datetime.now(),
                'status': 'new',
                'notes': product_data.get('notes', ''),
                'metadata': product_data.get('metadata', {})
            }
            
            result = product_db.inquiries.insert_one(inquiry_doc)
            return result.acknowledged
            
        except Exception as e:
            print(f"❌ Save product inquiry failed: {e}")
            return False
    
    def get_product_recommendations(self, customer_id: str, intent: str = None) -> List[Dict]:
        """Get product recommendations based on customer intent"""
        try:
            if 'product_catalog' not in self.databases:
                return []
            
            product_db = self.databases['product_catalog']
            
            # Base query
            query = {'status': 'active'}
            
            # Add intent-based filtering
            if intent == 'purchase_intent':
                query['priority'] = 'high'
            elif intent == 'price_inquiry':
                query['has_price'] = True
            
            # Get recommendations
            recommendations = list(product_db.products.find(query).limit(5))
            
            for rec in recommendations:
                rec['_id'] = str(rec['_id'])
            
            return recommendations
            
        except Exception as e:
            print(f"❌ Get product recommendations failed: {e}")
            return []
    
    # ========== FINANCIAL DATABASE OPERATIONS ==========
    
    def save_transaction(self, customer_id: str, transaction_data: Dict) -> bool:
        """Save transaction to financial database"""
        try:
            if 'financial_data' not in self.databases:
                return False
            
            financial_db = self.databases['financial_data']
            
            transaction_doc = {
                'customer_id': customer_id,
                'transaction_id': transaction_data.get('transaction_id', ''),
                'type': transaction_data.get('type', 'sale'),
                'amount': transaction_data.get('amount', 0),
                'currency': transaction_data.get('currency', 'INR'),
                'status': transaction_data.get('status', 'pending'),
                'timestamp': datetime.now(),
                'description': transaction_data.get('description', ''),
                'metadata': transaction_data.get('metadata', {})
            }
            
            result = financial_db.transactions.insert_one(transaction_doc)
            return result.acknowledged
            
        except Exception as e:
            print(f"❌ Save transaction failed: {e}")
            return False
    
    # ========== COMMUNICATION DATABASE OPERATIONS ==========
    
    def save_communication_log(self, log_data: Dict) -> bool:
        """Save communication log"""
        try:
            if 'communication_logs' not in self.databases:
                return False
            
            comm_db = self.databases['communication_logs']
            
            log_doc = {
                'customer_id': log_data.get('customer_id', ''),
                'communication_type': log_data.get('type', 'whatsapp'),
                'direction': log_data.get('direction', 'inbound'),
                'content': log_data.get('content', ''),
                'timestamp': datetime.now(),
                'status': log_data.get('status', 'sent'),
                'metadata': log_data.get('metadata', {})
            }
            
            result = comm_db.logs.insert_one(log_doc)
            return result.acknowledged
            
        except Exception as e:
            print(f"❌ Save communication log failed: {e}")
            return False
    
    # ========== UTILITY METHODS ==========
    
    def backup_database(self, db_name: str, backup_path: str) -> bool:
        """Backup database to file"""
        try:
            if db_name not in self.databases:
                return False
            
            db = self.databases[db_name]
            collections = db.list_collection_names()
            
            backup_data = {}
            for collection_name in collections:
                documents = list(db[collection_name].find())
                # Convert ObjectIds to strings
                for doc in documents:
                    doc['_id'] = str(doc['_id'])
                backup_data[collection_name] = documents
            
            # Save to file
            with open(backup_path, 'w') as f:
                json.dump(backup_data, f, indent=2, default=str)
            
            print(f"✅ Backup saved: {backup_path}")
            return True
            
        except Exception as e:
            print(f"❌ Backup failed: {e}")
            return False
    
    def restore_database(self, db_name: str, backup_path: str) -> bool:
        """Restore database from backup"""
        try:
            if db_name not in self.databases:
                return False
            
            # Read backup file
            with open(backup_path, 'r') as f:
                backup_data = json.load(f)
            
            db = self.databases[db_name]
            
            for collection_name, documents in backup_data.items():
                if documents:
                    # Clear existing data
                    db[collection_name].delete_many({})
                    # Insert backup data
                    db[collection_name].insert_many(documents)
            
            print(f"✅ Database restored: {db_name}")
            return True
            
        except Exception as e:
            print(f"❌ Restore failed: {e}")
            return False
    
    def close_connections(self):
        """Close all database connections"""
        for client in self.clients.values():
            try:
                client.close()
            except:
                pass
        print("🔒 Database connections closed")