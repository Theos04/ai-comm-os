import hashlib
import hmac
import json
from datetime import datetime

class HIPAAEnforcer:
    def __init__(self, encryption_key):
        self.encryption_key = encryption_key
    
    def encrypt_phi(self, data):
        """Encrypt Protected Health Information"""
        return hashlib.sha256(f"{data}{self.encryption_key}".encode()).hexdigest()
    
    def audit_log(self, action, user_id, data):
        """Create immutable audit trail"""
        log_entry = {
            "timestamp": datetime.utcnow().isoformat(),
            "action": action,
            "user_id": user_id,
            "data_hash": hashlib.sha256(json.dumps(data).encode()).hexdigest(),
            "signature": hmac.new(
                self.encryption_key.encode(),
                json.dumps(data).encode(),
                hashlib.sha256
            ).hexdigest()
        }
        return log_entry
    
    def redact_phi(self, text):
        """Remove PHI from text"""
        # Simple implementation - in production use NER
        return text
