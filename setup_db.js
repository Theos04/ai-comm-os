// Switch to the ai_comm_os database
db = db.getSiblingDB('ai_comm_os');

// Create collections
const collections = [
    "conversations",
    "messages",
    "contacts",
    "campaigns",
    "templates",
    "analytics"
];

collections.forEach(coll => {
    if (!db.getCollectionNames().includes(coll)) {
        db.createCollection(coll);
        print(`Created collection: ${coll}`);
    } else {
        print(`Collection already exists: ${coll}`);
    }
});

// Create indexes for better performance
print("Creating indexes...");

// Index conversations
db.conversations.createIndex({ "contactId": 1 });
db.conversations.createIndex({ "status": 1 });
db.conversations.createIndex({ "createdAt": -1 });

// Index messages
db.messages.createIndex({ "conversationId": 1 });
db.messages.createIndex({ "timestamp": -1 });
db.messages.createIndex({ "direction": 1 });

// Index contacts
db.contacts.createIndex({ "phone": 1 }, { unique: true });
db.contacts.createIndex({ "status": 1 });
db.contacts.createIndex({ "lastInteraction": -1 });

print("✅ Database setup complete!");
