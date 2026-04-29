import json
from datetime import datetime, timedelta
from typing import Dict, List, Optional

class AIEventSystem:
    def __init__(self, kafka_producer=None):
        self.producer = kafka_producer
        self.triggers = self.load_triggers()
    
    def load_triggers(self):
        """Load event triggers from configuration"""
        return {
            'lead_score_threshold': 60,
            'urgent_threshold': 7,
            'negative_sentiment_threshold': 0.7,
            'purchase_intent_actions': ['send_quotation', 'send_catalog'],
            'complaint_actions': ['escalate', 'apologize', 'resolve'],
            'followup_delays': {
                'hot_lead': 24,  # hours
                'warm_lead': 48,
                'cold_lead': 168  # 1 week
            }
        }
    
    def check_triggers(self, analysis_result, customer_profile):
        """Check all triggers based on AI analysis"""
        triggers = []
        
        # Lead score trigger
        lead_score = analysis_result.get('lead_score', 0)
        if lead_score > self.triggers['lead_score_threshold']:
            triggers.append(self.create_lead_followup_trigger(analysis_result, customer_profile))
        
        # Urgency trigger
        urgency = analysis_result.get('urgency_score', 0)
        if urgency > self.triggers['urgent_threshold']:
            triggers.append(self.create_urgent_trigger(analysis_result, customer_profile))
        
        # Negative sentiment trigger
        sentiment = analysis_result.get('sentiment', {})
        if sentiment.get('label') == 'NEGATIVE' and sentiment.get('score', 0) > self.triggers['negative_sentiment_threshold']:
            triggers.append(self.create_sentiment_trigger(analysis_result, customer_profile))
        
        # Intent-based triggers
        intents = analysis_result.get('intents', [])
        for intent in intents:
            if intent == 'purchase_intent':
                triggers.append(self.create_purchase_trigger(analysis_result, customer_profile))
            elif intent == 'complaint':
                triggers.append(self.create_complaint_trigger(analysis_result, customer_profile))
            elif intent == 'contact_request':
                triggers.append(self.create_contact_trigger(analysis_result, customer_profile))
        
        return triggers
    
    def create_lead_followup_trigger(self, analysis, customer):
        """Create followup trigger for high lead score"""
        lead_score = analysis.get('lead_score', 0)
        
        if lead_score > 80:
            delay_hours = 6
            priority = 'high'
            action = 'immediate_followup'
        elif lead_score > 60:
            delay_hours = self.triggers['followup_delays']['hot_lead']
            priority = 'medium'
            action = 'hot_lead_followup'
        else:
            delay_hours = self.triggers['followup_delays']['warm_lead']
            priority = 'medium'
            action = 'warm_lead_followup'
        
        event = {
            'type': 'followup',
            'action': action,
            'contact_id': customer.get('uid'),
            'phone': customer.get('phone'),
            'name': customer.get('name'),
            'scheduled_time': (datetime.now() + timedelta(hours=delay_hours)).isoformat(),
            'priority': priority,
            'reason': f'Lead score: {lead_score}',
            'lead_score': lead_score,
            'metadata': {
                'analysis_id': analysis.get('timestamp'),
                'intents': analysis.get('intents', []),
                'customer_tags': customer.get('tags', [])
            }
        }
        
        self.publish_event(event, 'followup_schedule')
        return event
    
    def create_urgent_trigger(self, analysis, customer):
        """Create trigger for urgent messages"""
        event = {
            'type': 'urgent',
            'action': 'immediate_response',
            'contact_id': customer.get('uid'),
            'phone': customer.get('phone'),
            'priority': 'critical',
            'reason': f'Urgency score: {analysis.get("urgency_score", 0)}',
            'metadata': {
                'urgency_score': analysis.get('urgency_score', 0),
                'message_preview': analysis.get('conversation_summary', '')[:100]
            }
        }
        
        self.publish_event(event, 'action_triggers')
        return event
    
    def create_sentiment_trigger(self, analysis, customer):
        """Create trigger for negative sentiment"""
        event = {
            'type': 'sentiment',
            'action': 'escalate_to_manager',
            'contact_id': customer.get('uid'),
            'phone': customer.get('phone'),
            'priority': 'high',
            'reason': f'Negative sentiment detected: {analysis.get("sentiment", {}).get("score", 0)}',
            'metadata': {
                'sentiment_score': analysis.get('sentiment', {}).get('score', 0),
                'intents': analysis.get('intents', [])
            }
        }
        
        self.publish_event(event, 'action_triggers')
        return event
    
    def create_purchase_trigger(self, analysis, customer):
        """Create trigger for purchase intent"""
        lead_score = analysis.get('lead_score', 0)
        
        if lead_score > 70:
            action_type = 'send_quotation'
            priority = 'high'
        else:
            action_type = 'send_product_catalog'
            priority = 'medium'
        
        event = {
            'type': 'purchase_intent',
            'action': action_type,
            'contact_id': customer.get('uid'),
            'phone': customer.get('phone'),
            'name': customer.get('name'),
            'priority': priority,
            'reason': 'Purchase intent detected',
            'metadata': {
                'lead_score': lead_score,
                'key_topics': analysis.get('key_topics', [])
            }
        }
        
        self.publish_event(event, 'product_recommendations')
        return event
    
    def create_complaint_trigger(self, analysis, customer):
        """Create trigger for complaints"""
        event = {
            'type': 'complaint',
            'action': 'escalate_and_resolve',
            'contact_id': customer.get('uid'),
            'phone': customer.get('phone'),
            'priority': 'high',
            'reason': 'Complaint detected',
            'assigned_to': 'support_manager',
            'metadata': {
                'intents': analysis.get('intents', []),
                'urgency': analysis.get('urgency_score', 0)
            }
        }
        
        self.publish_event(event, 'action_triggers')
        return event
    
    def create_contact_trigger(self, analysis, customer):
        """Create trigger for contact requests"""
        event = {
            'type': 'contact_request',
            'action': 'schedule_call',
            'contact_id': customer.get('uid'),
            'phone': customer.get('phone'),
            'name': customer.get('name'),
            'priority': 'medium',
            'reason': 'Contact request received',
            'preferred_time': 'business_hours',
            'metadata': {
                'lead_score': analysis.get('lead_score', 0),
                'customer_status': customer.get('status', 'new')
            }
        }
        
        self.publish_event(event, 'action_triggers')
        return event
    
    def create_product_catalog_event(self, customer, action_details):
        """Create product catalog event"""
        event = {
            'type': 'product_catalog',
            'contact_id': customer.get('uid'),
            'phone': customer.get('phone'),
            'name': customer.get('name'),
            'action': 'send_catalog',
            'catalog_type': 'general',
            'scheduled_time': datetime.now().isoformat(),
            'priority': action_details.get('priority', 'medium'),
            'reason': action_details.get('reason', 'Product inquiry'),
            'metadata': {
                'lead_score': customer.get('lead_score', 0),
                'customer_tags': customer.get('tags', [])
            }
        }
        
        self.publish_event(event, 'product_recommendations')
        return event
    
    def create_escalation_event(self, customer, action_details):
        """Create escalation event"""
        event = {
            'type': 'escalation',
            'contact_id': customer.get('uid'),
            'phone': customer.get('phone'),
            'name': customer.get('name'),
            'action': 'escalate',
            'escalation_level': 'manager',
            'priority': 'high',
            'reason': action_details.get('reason', 'Requires escalation'),
            'assigned_to': 'team_lead',
            'metadata': {
                'customer_status': customer.get('status', 'active'),
                'previous_escalations': customer.get('escalation_count', 0)
            }
        }
        
        self.publish_event(event, 'action_triggers')
        return event
    
    def create_followup_event(self, customer, action_details):
        """Create followup event"""
        delay_hours = action_details.get('delay_hours', 24)
        
        event = {
            'type': 'followup',
            'contact_id': customer.get('uid'),
            'phone': customer.get('phone'),
            'name': customer.get('name'),
            'action': 'followup',
            'followup_type': 'standard',
            'scheduled_time': (datetime.now() + timedelta(hours=delay_hours)).isoformat(),
            'priority': action_details.get('priority', 'medium'),
            'reason': action_details.get('reason', 'Scheduled followup'),
            'metadata': {
                'lead_score': customer.get('lead_score', 0),
                'last_contact': customer.get('last_contact'),
                'followup_count': customer.get('followup_count', 0) + 1
            }
        }
        
        self.publish_event(event, 'followup_schedule')
        
        # Update customer followup count
        if 'followup_count' in customer:
            customer['followup_count'] += 1
        else:
            customer['followup_count'] = 1
        
        return event
    
    def create_product_details_event(self, customer, action_details):
        """Create product details event"""
        event = {
            'type': 'product_details',
            'contact_id': customer.get('uid'),
            'phone': customer.get('phone'),
            'name': customer.get('name'),
            'action': 'send_details',
            'product_category': 'inquired',
            'scheduled_time': datetime.now().isoformat(),
            'priority': action_details.get('priority', 'medium'),
            'reason': action_details.get('reason', 'Product details request'),
            'metadata': {
                'lead_score': customer.get('lead_score', 0),
                'key_topics': customer.get('last_analysis', {}).get('key_topics', [])
            }
        }
        
        self.publish_event(event, 'product_recommendations')
        return event
    
    def create_call_event(self, customer, action_details):
        """Create call scheduling event"""
        event = {
            'type': 'call_schedule',
            'contact_id': customer.get('uid'),
            'phone': customer.get('phone'),
            'name': customer.get('name'),
            'action': 'schedule_call',
            'call_type': 'outbound',
            'scheduled_time': (datetime.now() + timedelta(hours=2)).isoformat(),
            'priority': action_details.get('priority', 'medium'),
            'reason': action_details.get('reason', 'Call request'),
            'duration_minutes': 15,
            'metadata': {
                'lead_score': customer.get('lead_score', 0),
                'preferred_time': 'any',
                'call_purpose': 'general_inquiry'
            }
        }
        
        self.publish_event(event, 'action_triggers')
        return event
    
    def publish_event(self, event, topic):
        """Publish event to Kafka"""
        if self.producer:
            try:
                self.producer.send(topic, key=event.get('contact_id'), value=event)
                print(f"📤 Published {event['type']} to {topic}")
            except Exception as e:
                print(f"⚠️ Kafka publish failed: {e}")
    
    def execute_trigger(self, trigger):
        """Execute a trigger action"""
        trigger_type = trigger.get('type')
        
        if trigger_type == 'followup':
            return self.execute_followup(trigger)
        elif trigger_type == 'urgent':
            return self.execute_urgent(trigger)
        elif trigger_type == 'purchase_intent':
            return self.execute_purchase_intent(trigger)
        elif trigger_type == 'complaint':
            return self.execute_complaint(trigger)
        elif trigger_type == 'contact_request':
            return self.execute_contact_request(trigger)
        
        return {'success': False, 'error': f'Unknown trigger type: {trigger_type}'}
    
    def execute_followup(self, trigger):
        """Execute followup trigger"""
        print(f"📅 Scheduling followup for {trigger.get('phone')}")
        # Here you would integrate with your scheduling system
        return {'success': True, 'action': 'followup_scheduled'}
    
    def execute_urgent(self, trigger):
        """Execute urgent trigger"""
        print(f"🚨 Urgent action required for {trigger.get('phone')}")
        # Here you would send notifications/alerts
        return {'success': True, 'action': 'urgent_notification_sent'}
    
    def execute_purchase_intent(self, trigger):
        """Execute purchase intent trigger"""
        print(f"💰 Processing purchase intent for {trigger.get('phone')}")
        # Here you would send product information
        return {'success': True, 'action': 'product_info_sent'}
    
    def execute_complaint(self, trigger):
        """Execute complaint trigger"""
        print(f"⚠️ Handling complaint for {trigger.get('phone')}")
        # Here you would escalate to support team
        return {'success': True, 'action': 'complaint_escalated'}
    
    def execute_contact_request(self, trigger):
        """Execute contact request trigger"""
        print(f"📞 Processing contact request for {trigger.get('phone')}")
        # Here you would schedule a call
        return {'success': True, 'action': 'call_scheduled'}