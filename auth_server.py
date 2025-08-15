from flask import Flask, request, redirect, jsonify
import json
import os
from marketplace_apis import EtsyAPI, EbayAPI
import logging

logger = logging.getLogger(__name__)

app = Flask(__name__)
etsy_api = EtsyAPI()
ebay_api = EbayAPI()

TOKEN_FILE = 'marketplace_tokens.json'

def load_tokens():
    if os.path.exists(TOKEN_FILE):
        with open(TOKEN_FILE, 'r') as f:
            return json.load(f)
    return {}

def save_tokens(tokens):
    with open(TOKEN_FILE, 'w') as f:
        json.dump(tokens, f, indent=2)

@app.route('/auth/etsy')
def etsy_auth():
    auth_url = etsy_api.get_auth_url()
    return redirect(auth_url)

@app.route('/auth/etsy/callback')
def etsy_callback():
    auth_code = request.args.get('code')
    if not auth_code:
        return jsonify({'error': 'No authorization code received'}), 400
    
    token_data = etsy_api.get_access_token(auth_code)
    if token_data:
        tokens = load_tokens()
        tokens['etsy'] = token_data
        save_tokens(tokens)
        return jsonify({'status': 'success', 'marketplace': 'etsy'})
    
    return jsonify({'error': 'Failed to get access token'}), 500

@app.route('/auth/ebay')
def ebay_auth():
    auth_url = ebay_api.get_auth_url()
    return redirect(auth_url)

@app.route('/auth/ebay/callback')
def ebay_callback():
    auth_code = request.args.get('code')
    if not auth_code:
        return jsonify({'error': 'No authorization code received'}), 400
    
    token_data = ebay_api.get_access_token(auth_code)
    if token_data:
        tokens = load_tokens()
        tokens['ebay'] = token_data
        save_tokens(tokens)
        return jsonify({'status': 'success', 'marketplace': 'ebay'})
    
    return jsonify({'error': 'Failed to get access token'}), 500

@app.route('/auth/status')
def auth_status():
    tokens = load_tokens()
    status = {
        'etsy': 'etsy' in tokens,
        'ebay': 'ebay' in tokens,
        'facebook': False,
        'square': False,
        'woocommerce': False
    }
    return jsonify(status)

if __name__ == '__main__':
    print("OAuth Server Running")
    print("Etsy Auth: http://localhost:8000/auth/etsy")
    print("eBay Auth: http://localhost:8000/auth/ebay")
    print("Status: http://localhost:8000/auth/status")
    app.run(port=8000, debug=True)