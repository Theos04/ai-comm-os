import os
from flask import Flask

def create_app():
    # Inside the container, we mount the root templates folder to /app/templates
    template_dir = '/app/templates'
    app = Flask(__name__, template_folder=template_dir)
    
    # Load configuration
    app.config.from_mapping(
        SECRET_KEY='dev-key-change-in-production',
        API_GATEWAY_URL=os.getenv('API_GATEWAY_URL', 'http://localhost:8000'),
        WHATSAPP_INBOUND_URL=os.getenv('WHATSAPP_INBOUND_URL', 'http://localhost:8001'),
        CRM_SERVICE_URL=os.getenv('CRM_SERVICE_URL', 'http://localhost:8002'),
        BOT_MANAGER_URL=os.getenv('BOT_MANAGER_URL', 'http://localhost:8003'),
    )
    
    # Register routes
    from . import routes
    app.register_blueprint(routes.bp)
    
    return app
