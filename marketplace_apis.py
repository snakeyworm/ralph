import requests
import json
from urllib.parse import urlencode
from config import Config
import logging

logger = logging.getLogger(__name__)

class EtsyAPI:
    def __init__(self):
        self.client_id = Config.ETSY_CLIENT_ID
        self.client_secret = Config.ETSY_CLIENT_SECRET
        self.redirect_uri = Config.ETSY_REDIRECT_URI
        self.base_url = 'https://openapi.etsy.com/v3'
    
    def get_auth_url(self):
        params = {
            'response_type': 'code',
            'client_id': self.client_id,
            'redirect_uri': self.redirect_uri,
            'scope': 'listings_w shops_r'
        }
        return f"https://www.etsy.com/oauth/connect?{urlencode(params)}"
    
    def get_access_token(self, auth_code):
        url = f"{self.base_url}/public/oauth/token"
        data = {
            'grant_type': 'authorization_code',
            'client_id': self.client_id,
            'client_secret': self.client_secret,
            'code': auth_code,
            'redirect_uri': self.redirect_uri
        }
        
        response = requests.post(url, data=data)
        if response.status_code == 200:
            return response.json()
        return None
    
    def create_listing(self, access_token, shop_id, listing_data):
        url = f"{self.base_url}/application/shops/{shop_id}/listings"
        headers = {'Authorization': f'Bearer {access_token}'}
        
        response = requests.post(url, headers=headers, json=listing_data)
        if response.status_code == 201:
            return response.json()
        logger.error(f"Etsy listing failed: {response.status_code} - {response.text}")
        return None

class EbayAPI:
    def __init__(self):
        self.client_id = Config.EBAY_CLIENT_ID
        self.client_secret = Config.EBAY_CLIENT_SECRET
        self.redirect_uri = Config.EBAY_REDIRECT_URI
        self.base_url = 'https://api.ebay.com'
    
    def get_auth_url(self):
        params = {
            'client_id': self.client_id,
            'response_type': 'code',
            'redirect_uri': self.redirect_uri,
            'scope': 'https://api.ebay.com/oauth/api_scope/sell.marketing'
        }
        return f"https://auth.ebay.com/oauth2/authorize?{urlencode(params)}"
    
    def get_access_token(self, auth_code):
        url = f"{self.base_url}/identity/v1/oauth2/token"
        headers = {'Content-Type': 'application/x-www-form-urlencoded'}
        data = {
            'grant_type': 'authorization_code',
            'code': auth_code,
            'redirect_uri': self.redirect_uri
        }
        
        response = requests.post(url, headers=headers, data=data, 
                               auth=(self.client_id, self.client_secret))
        if response.status_code == 200:
            return response.json()
        return None
    
    def create_listing(self, access_token, listing_data):
        url = f"{self.base_url}/sell/inventory/v1/inventory_item"
        headers = {
            'Authorization': f'Bearer {access_token}',
            'Content-Type': 'application/json'
        }
        
        response = requests.put(url, headers=headers, json=listing_data)
        if response.status_code in [200, 201]:
            return response.json()
        logger.error(f"eBay listing failed: {response.status_code} - {response.text}")
        return None

class FacebookAPI:
    def __init__(self):
        self.app_id = Config.FACEBOOK_APP_ID
        self.app_secret = Config.FACEBOOK_APP_SECRET
        self.base_url = 'https://graph.facebook.com/v18.0'
    
    def create_product(self, access_token, catalog_id, product_data):
        url = f"{self.base_url}/{catalog_id}/products"
        headers = {'Authorization': f'Bearer {access_token}'}
        
        response = requests.post(url, headers=headers, json=product_data)
        if response.status_code == 200:
            return response.json()
        logger.error(f"Facebook product creation failed: {response.status_code} - {response.text}")
        return None

class SquareAPI:
    def __init__(self):
        self.application_id = Config.SQUARE_APPLICATION_ID
        self.access_token = Config.SQUARE_ACCESS_TOKEN
        self.base_url = 'https://connect.squareup.com/v2'
    
    def create_catalog_object(self, item_data):
        url = f"{self.base_url}/catalog/object"
        headers = {
            'Authorization': f'Bearer {self.access_token}',
            'Content-Type': 'application/json'
        }
        
        response = requests.post(url, headers=headers, json=item_data)
        if response.status_code == 200:
            return response.json()
        logger.error(f"Square catalog creation failed: {response.status_code} - {response.text}")
        return None

class WooCommerceAPI:
    def __init__(self):
        self.url = Config.WOOCOMMERCE_URL
        self.consumer_key = Config.WOOCOMMERCE_CONSUMER_KEY
        self.consumer_secret = Config.WOOCOMMERCE_CONSUMER_SECRET
    
    def create_product(self, product_data):
        url = f"{self.url}/wp-json/wc/v3/products"
        auth = (self.consumer_key, self.consumer_secret)
        
        response = requests.post(url, json=product_data, auth=auth)
        if response.status_code == 201:
            return response.json()
        logger.error(f"WooCommerce product creation failed: {response.status_code} - {response.text}")
        return None