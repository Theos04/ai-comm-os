# models.py
from datetime import datetime

class ContactModel:
    @staticmethod
    def create_contact(data):
        """Create a new contact document"""
        return {
            "name": data.get("name", "Unknown"),
            "phone": data.get("phone", ""),
            "email": data.get("email", ""),
            "location": data.get("location", ""),
            "birthday": data.get("birthday", ""),
            "role": data.get("role", ""),
            "gender": data.get("gender", "male"),
            "avatar": data.get("avatar", "/static/images/male.jpg"),
            "social_media": {
                "facebook": data.get("facebook", ""),
                "twitter": data.get("twitter", ""),
                "instagram": data.get("instagram", "")
            },
            "whatsapp_data": {
                "unread_count": data.get("unread_count", 0),
                "last_message": data.get("last_message", ""),
                "last_message_time": data.get("last_message_time", datetime.now()),
                "is_group": data.get("is_group", False),
                "contact_id": data.get("contact_id", "")
            },
            "metadata": {
                "created_at": datetime.now(),
                "updated_at": datetime.now(),
                "source": data.get("source", "manual"),
                "status": "active"  # active, archived, blocked
            },
            "tags": data.get("tags", []),
            "notes": data.get("notes", "")
        }
    
    @staticmethod
    def update_timestamp(contact_data):
        """Update timestamp when modifying contact"""
        if "metadata" in contact_data:
            contact_data["metadata"]["updated_at"] = datetime.now()
        return contact_data