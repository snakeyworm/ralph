from typing import Dict, Any, Optional
from core.base import FulfillmentPlugin, Product, Order
import requests
import os
import json
import logging

logger = logging.getLogger(__name__)

class LuluPlugin(FulfillmentPlugin):
    def __init__(self):
        self.api_key = os.getenv('LULU_API_KEY')
        self.api_secret = os.getenv('LULU_API_SECRET')
        self.base_url = 'https://api.lulu.com'
        self.sandbox = os.getenv('LULU_SANDBOX', 'true').lower() == 'true'
        
        if self.sandbox:
            self.base_url = 'https://api.sandbox.lulu.com'
        
        self.access_token = None
        self._authenticate()
    
    @property
    def name(self) -> str:
        return 'lulu'
    
    def _authenticate(self):
        auth_url = f"{self.base_url}/auth/realms/glasstree/protocol/openid-connect/token"
        
        data = {
            'grant_type': 'client_credentials',
            'client_id': self.api_key,
            'client_secret': self.api_secret
        }
        
        response = requests.post(auth_url, data=data)
        
        if response.status_code == 200:
            self.access_token = response.json().get('access_token')
            logger.info("Successfully authenticated with Lulu API")
        else:
            logger.error(f"Lulu authentication failed: {response.status_code}")
    
    def upload_asset(self, file_path: str, metadata: Dict[str, Any]) -> str:
        if not self.access_token:
            self._authenticate()
        
        url = f"{self.base_url}/print-jobs/"
        headers = {
            'Authorization': f'Bearer {self.access_token}',
            'Content-Type': 'application/json'
        }
        
        title = metadata.get('title', 'Untitled')
        
        with open(file_path, 'rb') as file:
            import base64
            file_content = base64.b64encode(file.read()).decode('utf-8')
        
        interior_file = {
            'title': f"{title}_interior",
            'file': file_content,
            'file_type': 'PDF'
        }
        
        response = requests.post(
            f"{self.base_url}/print-job-files/",
            headers=headers,
            json=interior_file
        )
        
        if response.status_code == 201:
            file_id = response.json().get('id')
            logger.info(f"Uploaded book interior to Lulu: {file_id}")
            return file_id
        else:
            logger.error(f"Failed to upload to Lulu: {response.status_code} - {response.text}")
            raise Exception(f"Lulu upload failed: {response.status_code}")
    
    def create_product(self, asset_id: str, product: Product) -> str:
        if not self.access_token:
            self._authenticate()
        
        url = f"{self.base_url}/print-jobs/"
        headers = {
            'Authorization': f'Bearer {self.access_token}',
            'Content-Type': 'application/json'
        }
        
        book_type = product.metadata.get('book_type', 'PERFECT_BOUND')
        page_count = product.metadata.get('page_count', 100)
        
        trim_sizes = {
            '6x9': 'US_TRADE',
            '5.5x8.5': 'US_DIGEST',
            '8.5x11': 'US_LETTER',
            '5x8': 'POCKET_BOOK',
            '7x10': 'EXECUTIVE'
        }
        
        size = product.metadata.get('trim_size', '6x9')
        trim_size = trim_sizes.get(size, 'US_TRADE')
        
        print_job_data = {
            'line_items': [
                {
                    'title': product.title,
                    'quantity': 1,
                    'product_id': self._get_product_id(book_type, trim_size, page_count),
                    'interior_file_id': asset_id,
                    'cover_file_id': product.metadata.get('cover_file_id'),
                    'pod_package_id': self._get_pod_package_id(trim_size)
                }
            ],
            'contact_email': 'orders@example.com',
            'production_delay': 120,
            'shipping_level': 'STANDARD'
        }
        
        response = requests.post(url, headers=headers, json=print_job_data)
        
        if response.status_code == 201:
            job_id = response.json().get('id')
            logger.info(f"Created Lulu print job: {job_id}")
            return job_id
        else:
            logger.error(f"Failed to create Lulu product: {response.status_code} - {response.text}")
            raise Exception(f"Lulu product creation failed: {response.status_code}")
    
    def place_order(self, order: Order) -> Dict[str, Any]:
        if not self.access_token:
            self._authenticate()
        
        url = f"{self.base_url}/print-job-orders/"
        headers = {
            'Authorization': f'Bearer {self.access_token}',
            'Content-Type': 'application/json'
        }
        
        order_data = {
            'print_job_id': order.product_id,
            'shipping_address': {
                'name': order.customer_info.get('name'),
                'street1': order.shipping_address.get('line1'),
                'street2': order.shipping_address.get('line2', ''),
                'city': order.shipping_address.get('city'),
                'state_code': order.shipping_address.get('state'),
                'postcode': order.shipping_address.get('zip'),
                'country_code': order.shipping_address.get('country', 'US'),
                'email': order.customer_info.get('email'),
                'phone_number': order.customer_info.get('phone', '')
            },
            'contact_email': order.customer_info.get('email'),
            'external_id': order.order_id
        }
        
        response = requests.post(url, headers=headers, json=order_data)
        
        if response.status_code == 201:
            result = response.json()
            logger.info(f"Placed Lulu order: {result.get('id')}")
            return result
        else:
            logger.error(f"Failed to place Lulu order: {response.status_code} - {response.text}")
            raise Exception(f"Lulu order placement failed: {response.status_code}")
    
    def get_order_status(self, order_id: str) -> str:
        if not self.access_token:
            self._authenticate()
        
        url = f"{self.base_url}/print-job-orders/{order_id}/"
        headers = {'Authorization': f'Bearer {self.access_token}'}
        
        response = requests.get(url, headers=headers)
        
        if response.status_code == 200:
            status = response.json().get('status', 'unknown')
            return self._map_status(status)
        
        return 'error'
    
    def _map_status(self, lulu_status: str) -> str:
        status_map = {
            'CREATED': 'processing',
            'UNPAID': 'awaiting_payment',
            'PAYMENT_IN_PROGRESS': 'processing',
            'PRODUCTION_READY': 'in_production',
            'IN_PRODUCTION': 'in_production',
            'SHIPPED': 'shipped',
            'CANCELED': 'canceled',
            'ERROR': 'error'
        }
        return status_map.get(lulu_status, 'unknown')
    
    def get_shipping_info(self, order_id: str) -> Dict[str, Any]:
        if not self.access_token:
            self._authenticate()
        
        url = f"{self.base_url}/print-job-orders/{order_id}/shipments/"
        headers = {'Authorization': f'Bearer {self.access_token}'}
        
        response = requests.get(url, headers=headers)
        
        if response.status_code == 200:
            shipments = response.json().get('results', [])
            if shipments:
                return shipments[0]
        
        return {}
    
    def get_production_cost(self, product: Product) -> float:
        page_count = product.metadata.get('page_count', 100)
        book_type = product.metadata.get('book_type', 'paperback')
        color = product.metadata.get('color_interior', False)
        
        base_costs = {
            'paperback': {
                'base': 2.00,
                'per_page_bw': 0.012,
                'per_page_color': 0.065
            },
            'hardcover': {
                'base': 6.00,
                'per_page_bw': 0.012,
                'per_page_color': 0.065
            },
            'coil': {
                'base': 3.50,
                'per_page_bw': 0.015,
                'per_page_color': 0.075
            }
        }
        
        costs = base_costs.get(book_type, base_costs['paperback'])
        base = costs['base']
        per_page = costs['per_page_color'] if color else costs['per_page_bw']
        
        total_cost = base + (page_count * per_page)
        
        if product.metadata.get('premium_color'):
            total_cost *= 1.2
        
        if product.metadata.get('rush_production'):
            total_cost *= 1.5
        
        return round(total_cost, 2)
    
    def _get_product_id(self, book_type: str, trim_size: str, page_count: int) -> str:
        product_map = {
            ('PERFECT_BOUND', 'US_TRADE'): '0425X_BWSTD060UW444MT',
            ('PERFECT_BOUND', 'US_DIGEST'): '0550X_BWSTD060UW444MT',
            ('CASE_WRAP', 'US_TRADE'): '0625X_BWSTD060CW444MT',
            ('COIL_BOUND', 'US_LETTER'): '0850X_BWSTD080CW444MT'
        }
        
        return product_map.get((book_type, trim_size), '0425X_BWSTD060UW444MT')
    
    def _get_pod_package_id(self, trim_size: str) -> str:
        package_map = {
            'US_TRADE': '0600X',
            'US_DIGEST': '0550X',
            'US_LETTER': '0850X',
            'POCKET_BOOK': '0500X',
            'EXECUTIVE': '0700X'
        }
        
        return package_map.get(trim_size, '0600X')
    
    def request_isbn(self, product: Product) -> Optional[str]:
        if not self.access_token:
            self._authenticate()
        
        url = f"{self.base_url}/isbn-assignments/"
        headers = {
            'Authorization': f'Bearer {self.access_token}',
            'Content-Type': 'application/json'
        }
        
        isbn_data = {
            'title': product.title,
            'authors': [product.metadata.get('author', 'Unknown')],
            'publisher': product.metadata.get('publisher', 'Self-published'),
            'publication_date': product.metadata.get('publication_date', '2024-01-01')
        }
        
        response = requests.post(url, headers=headers, json=isbn_data)
        
        if response.status_code == 201:
            isbn = response.json().get('isbn')
            logger.info(f"Obtained ISBN from Lulu: {isbn}")
            return isbn
        else:
            logger.error(f"Failed to get ISBN: {response.status_code}")
            return None