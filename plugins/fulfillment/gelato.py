from typing import Dict, Any, Optional
from core.base import FulfillmentPlugin, Product, Order
import requests
import os

class GelatoPlugin(FulfillmentPlugin):
    def __init__(self):
        self.api_key = os.getenv('GELATO_API_KEY')
        self.base_url = os.getenv('GELATO_API_URL', 'https://api.gelato.com/v1')
        self.headers = {
            'Authorization': f'Bearer {self.api_key}',
            'Content-Type': 'application/json'
        }
    
    @property
    def name(self) -> str:
        return 'gelato'
    
    def upload_asset(self, file_path: str, metadata: Dict[str, Any]) -> str:
        url = f"{self.base_url}/files"
        
        with open(file_path, 'rb') as file:
            files = {'file': file}
            data = {'title': metadata.get('title', 'Untitled')}
            
            response = requests.post(
                url,
                headers={'Authorization': f'Bearer {self.api_key}'},
                files=files,
                data=data
            )
        
        if response.status_code == 201:
            return response.json().get('id')
        
        raise Exception(f"Failed to upload asset: {response.status_code} - {response.text}")
    
    def create_product(self, asset_id: str, product: Product) -> str:
        url = f"{self.base_url}/products"
        
        product_data = {
            "title": product.title,
            "description": product.description,
            "artwork_id": asset_id,
            "product_type": product.metadata.get('product_type', 'canvas'),
            "variants": product.variants
        }
        
        response = requests.post(url, headers=self.headers, json=product_data)
        
        if response.status_code == 201:
            return response.json().get('id')
        
        raise Exception(f"Failed to create product: {response.status_code} - {response.text}")
    
    def place_order(self, order: Order) -> Dict[str, Any]:
        url = f"{self.base_url}/orders"
        
        order_data = {
            "products": [
                {
                    "product_id": order.product_id,
                    "quantity": order.quantity
                }
            ],
            "shipping_address": order.shipping_address,
            "customer": order.customer_info
        }
        
        response = requests.post(url, headers=self.headers, json=order_data)
        
        if response.status_code == 201:
            return response.json()
        
        raise Exception(f"Failed to place order: {response.status_code} - {response.text}")
    
    def get_order_status(self, order_id: str) -> str:
        url = f"{self.base_url}/orders/{order_id}"
        
        response = requests.get(url, headers=self.headers)
        
        if response.status_code == 200:
            return response.json().get('status', 'unknown')
        
        return 'error'
    
    def get_shipping_info(self, order_id: str) -> Dict[str, Any]:
        url = f"{self.base_url}/orders/{order_id}/shipping"
        
        response = requests.get(url, headers=self.headers)
        
        if response.status_code == 200:
            return response.json()
        
        return {}
    
    def get_production_cost(self, product: Product) -> float:
        product_type = product.metadata.get('product_type', 'canvas')
        size = product.metadata.get('size', '16x20')
        
        cost_matrix = {
            'canvas': {
                '16x20': 25.0,
                '24x36': 45.0,
                '30x40': 65.0
            },
            'poster': {
                '11x14': 8.0,
                '16x20': 12.0,
                '24x36': 18.0
            },
            'mug': {
                'standard': 12.0,
                'large': 15.0
            },
            'tshirt': {
                'S': 15.0,
                'M': 15.0,
                'L': 15.0,
                'XL': 16.0,
                'XXL': 17.0
            }
        }
        
        return cost_matrix.get(product_type, {}).get(size, 30.0)