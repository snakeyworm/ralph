import requests
import json
from config import Config
import logging

logger = logging.getLogger(__name__)

class GelatoAPI:
    def __init__(self):
        self.api_key = Config.GELATO_API_KEY
        self.base_url = Config.GELATO_API_URL
        self.headers = {
            'Authorization': f'Bearer {self.api_key}',
            'Content-Type': 'application/json'
        }
    
    def upload_artwork(self, image_path, title):
        url = f"{self.base_url}/files"
        
        with open(image_path, 'rb') as file:
            files = {'file': file}
            data = {'title': title}
            
            response = requests.post(
                url,
                headers={'Authorization': f'Bearer {self.api_key}'},
                files=files,
                data=data
            )
        
        if response.status_code == 201:
            return response.json()
        else:
            logger.error(f"Failed to upload artwork: {response.status_code} - {response.text}")
            return None
    
    def create_product(self, artwork_id, title, size):
        url = f"{self.base_url}/products"
        
        width, height = size
        
        product_data = {
            "title": title,
            "description": f"High-quality canvas print - {width}x{height} inches",
            "artwork_id": artwork_id,
            "product_type": "canvas",
            "variants": [
                {
                    "size": f"{width}x{height}",
                    "material": "canvas",
                    "finish": "premium"
                }
            ]
        }
        
        response = requests.post(url, headers=self.headers, json=product_data)
        
        if response.status_code == 201:
            return response.json()
        else:
            logger.error(f"Failed to create product: {response.status_code} - {response.text}")
            return None
    
    def create_order(self, product_id, quantity, shipping_address, customer_info):
        url = f"{self.base_url}/orders"
        
        order_data = {
            "products": [
                {
                    "product_id": product_id,
                    "quantity": quantity
                }
            ],
            "shipping_address": shipping_address,
            "customer": customer_info
        }
        
        response = requests.post(url, headers=self.headers, json=order_data)
        
        if response.status_code == 201:
            return response.json()
        else:
            logger.error(f"Failed to create order: {response.status_code} - {response.text}")
            return None
    
    def get_order_status(self, order_id):
        url = f"{self.base_url}/orders/{order_id}"
        
        response = requests.get(url, headers=self.headers)
        
        if response.status_code == 200:
            return response.json()
        else:
            logger.error(f"Failed to get order status: {response.status_code} - {response.text}")
            return None
    
    def get_products(self):
        url = f"{self.base_url}/products"
        
        response = requests.get(url, headers=self.headers)
        
        if response.status_code == 200:
            return response.json()
        else:
            logger.error(f"Failed to get products: {response.status_code} - {response.text}")
            return None