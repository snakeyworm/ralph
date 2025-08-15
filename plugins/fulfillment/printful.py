from typing import Dict, Any, Optional
from core.base import FulfillmentPlugin, Product, Order
import requests
import os
import base64

class PrintfulPlugin(FulfillmentPlugin):
    def __init__(self):
        self.api_key = os.getenv('PRINTFUL_API_KEY')
        self.base_url = 'https://api.printful.com'
        self.headers = {
            'Authorization': f'Bearer {self.api_key}',
            'Content-Type': 'application/json'
        }
    
    @property
    def name(self) -> str:
        return 'printful'
    
    def upload_asset(self, file_path: str, metadata: Dict[str, Any]) -> str:
        url = f"{self.base_url}/files"
        
        with open(file_path, 'rb') as file:
            file_content = base64.b64encode(file.read()).decode('utf-8')
        
        data = {
            'type': 'default',
            'url': None,
            'file': f"data:image/png;base64,{file_content}",
            'filename': os.path.basename(file_path)
        }
        
        response = requests.post(url, headers=self.headers, json=data)
        
        if response.status_code == 200:
            return str(response.json().get('result', {}).get('id'))
        
        raise Exception(f"Failed to upload asset: {response.status_code} - {response.text}")
    
    def create_product(self, asset_id: str, product: Product) -> str:
        url = f"{self.base_url}/store/products"
        
        variant_id = self._get_variant_id(product.metadata.get('product_type', 'canvas'))
        
        product_data = {
            "sync_product": {
                "name": product.title,
                "thumbnail": asset_id
            },
            "sync_variants": [
                {
                    "variant_id": variant_id,
                    "retail_price": product.price,
                    "files": [
                        {
                            "id": asset_id
                        }
                    ]
                }
            ]
        }
        
        response = requests.post(url, headers=self.headers, json=product_data)
        
        if response.status_code == 200:
            return str(response.json().get('result', {}).get('id'))
        
        raise Exception(f"Failed to create product: {response.status_code} - {response.text}")
    
    def place_order(self, order: Order) -> Dict[str, Any]:
        url = f"{self.base_url}/orders"
        
        order_data = {
            "recipient": {
                "name": order.customer_info.get('name'),
                "email": order.customer_info.get('email'),
                "address1": order.shipping_address.get('line1'),
                "city": order.shipping_address.get('city'),
                "state_code": order.shipping_address.get('state'),
                "country_code": order.shipping_address.get('country', 'US'),
                "zip": order.shipping_address.get('zip')
            },
            "items": [
                {
                    "sync_variant_id": order.product_id,
                    "quantity": order.quantity
                }
            ]
        }
        
        response = requests.post(url, headers=self.headers, json=order_data)
        
        if response.status_code == 200:
            return response.json().get('result', {})
        
        raise Exception(f"Failed to place order: {response.status_code} - {response.text}")
    
    def get_order_status(self, order_id: str) -> str:
        url = f"{self.base_url}/orders/{order_id}"
        
        response = requests.get(url, headers=self.headers)
        
        if response.status_code == 200:
            return response.json().get('result', {}).get('status', 'unknown')
        
        return 'error'
    
    def get_shipping_info(self, order_id: str) -> Dict[str, Any]:
        url = f"{self.base_url}/orders/{order_id}"
        
        response = requests.get(url, headers=self.headers)
        
        if response.status_code == 200:
            result = response.json().get('result', {})
            shipments = result.get('shipments', [])
            if shipments:
                return shipments[0]
        
        return {}
    
    def get_production_cost(self, product: Product) -> float:
        product_type = product.metadata.get('product_type', 'canvas')
        size = product.metadata.get('size', 'medium')
        
        cost_matrix = {
            'canvas': 35.0,
            'poster': 10.0,
            'mug': 13.0,
            'tshirt': 14.0,
            'hoodie': 28.0,
            'phone_case': 15.0
        }
        
        return cost_matrix.get(product_type, 25.0)
    
    def _get_variant_id(self, product_type: str) -> int:
        variant_map = {
            'canvas': 5847,
            'poster': 1349,
            'mug': 1320,
            'tshirt': 4012,
            'hoodie': 5410
        }
        return variant_map.get(product_type, 5847)