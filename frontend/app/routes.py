import os
import requests
from flask import Blueprint, render_template, request, jsonify, current_app

bp = Blueprint('main', __name__)

@bp.route('/')
def index():
    return render_template('index.html', title='Home')

@bp.route('/dashboard')
def dashboard():
    return render_template('dashboard.html', title='Dashboard')

@bp.route('/chat')
def chat():
    return render_template('chat.html', title='Chat')

@bp.route('/customer-manager')
def customer_manager():
    return render_template('customer-manager.html', title='Customer Manager')

@bp.route('/import-customers')
def import_customers():
    return render_template('import-customers.html', title='Import Customers')

@bp.route('/choose')
def choose():
    return render_template('choose.html', title='Choose Mode')

@bp.route('/interactions')
def interactions():
    # In a real app, you'd pass funnel_data and activities here
    return render_template('interactions.html', title='Sales Funnel', funnel_data={}, activities=[])

@bp.route('/aibot-dashboard')
def aibot_dashboard():
    return render_template('aibot-dashboard.html', title='AI Bot Dashboard')

@bp.route('/bulky-dashboard')
def bulky_dashboard():
    return render_template('bulky-dashboard.html', title='Bulky Bot Dashboard')

@bp.route('/persona')
def persona():
    return render_template('persona.html', title='My Personas')

@bp.route('/persona-directory')
def persona_directory():
    return render_template('persona-directory.html', title='Persona Directory')

@bp.route('/contacts')
def contacts():
    return render_template('contacts.html', title='Contacts Manager')

# Bot Manager API Proxy
@bp.route('/api/bot/status/<bot_type>')
def bot_status_proxy(bot_type):
    bot_manager_url = current_app.config['BOT_MANAGER_URL']
    try:
        resp = requests.get(f"{bot_manager_url}/status/{bot_type}")
        return jsonify(resp.json()), resp.status_code
    except Exception as e:
        return jsonify({"error": str(e)}), 500

@bp.route('/api/bot/control', methods=['POST'])
def bot_control_proxy():
    bot_manager_url = current_app.config['BOT_MANAGER_URL']
    try:
        resp = requests.post(f"{bot_manager_url}/control", json=request.json)
        return jsonify(resp.json()), resp.status_code
    except Exception as e:
        return jsonify({"error": str(e)}), 500

# CRM API Proxy
@bp.route('/api/customers', methods=['GET'])
@bp.route('/api/customers/<path:path>', methods=['GET', 'POST', 'DELETE'])
def crm_proxy(path=""):
    crm_url = current_app.config['CRM_SERVICE_URL']
    url = f"{crm_url}/api/customers"
    if path:
        url += f"/{path}"
        
    method = request.method
    params = request.args
    
    try:
        if method == 'GET':
            resp = requests.get(url, params=params)
        elif method == 'POST':
            if 'file' in request.files:
                files = {'file': (request.files['file'].filename, request.files['file'].stream, request.files['file'].content_type)}
                resp = requests.post(url, files=files)
            else:
                resp = requests.post(url, json=request.get_json(), params=params)
        elif method == 'DELETE':
            resp = requests.delete(url, params=params)
        
        return (resp.content, resp.status_code, resp.headers.items())
    except Exception as e:
        return jsonify({"success": False, "error": str(e)}), 500
