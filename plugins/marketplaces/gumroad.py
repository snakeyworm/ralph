from typing import Dict, Any, List, Optional
from core.base import MarketplacePlugin, Product, Order, ListingResult
import requests
import os
import logging

logger = logging.getLogger(__name__)

class GumroadPlugin(MarketplacePlugin):
    """
    Gumroad - Perfect for digital products, ebooks, courses
    Handles payment processing and digital delivery natively
    """
    
    def __init__(self):
        self.access_token = os.getenv('GUMROAD_ACCESS_TOKEN')
        self.base_url = 'https://api.gumroad.com/v2'
        self.headers = {'Authorization': f'Bearer {self.access_token}'}
    
    @property
    def name(self) -> str:
        return 'gumroad'
    
    @property
    def requires_oauth(self) -> bool:
        return False
    
    def authenticate(self, credentials: Dict[str, str]) -> bool:
        if 'access_token' in credentials:
            self.access_token = credentials['access_token']
            self.headers = {'Authorization': f'Bearer {self.access_token}'}
            return True
        return False
    
    def create_listing(self, product: Product) -> ListingResult:
        url = f"{self.base_url}/products"
        
        product_data = {
            'name': product.title,
            'description': product.description,
            'price': int(product.price * 100),  # Price in cents
            'currency': 'USD',
            'tags': ','.join(product.tags),
            'published': True
        }
        
        if product.product_type == 'digital':
            product_data['type'] = 'digital'
            if product.digital_file_path:
                product_data['file_url'] = product.digital_file_path
        elif product.product_type == 'book':
            product_data['type'] = 'digital'
            product_data['tags'] += ',ebook'
        
        # Add variants as tiers
        if product.variants:
            tiers = []
            for variant in product.variants:
                tiers.append({
                    'name': variant.get('name'),
                    'price_difference': int((variant.get('price', product.price) - product.price) * 100)
                })
            if tiers:
                product_data['tiers'] = json.dumps(tiers)
        
        # License settings for digital products
        if product.product_type in ['digital', 'book']:
            product_data['license_type'] = product.metadata.get('license', 'personal')
            product_data['enable_license_key'] = product.metadata.get('generate_license', False)
        
        response = requests.post(url, data=product_data, headers=self.headers)
        
        if response.status_code == 200:
            result = response.json()
            if result.get('success'):
                product_info = result.get('product', {})
                return ListingResult(
                    success=True,
                    marketplace=self.name,
                    product_id=product_info.get('id'),
                    listing_url=product_info.get('short_url'),
                    error=None
                )
        
        return ListingResult(
            success=False,
            marketplace=self.name,
            product_id=None,
            listing_url=None,
            error=f"API error: {response.status_code} - {response.text}"
        )
    
    def update_listing(self, product_id: str, product: Product) -> bool:
        url = f"{self.base_url}/products/{product_id}"
        
        update_data = {
            'name': product.title,
            'description': product.description,
            'price': int(product.price * 100),
            'tags': ','.join(product.tags)
        }
        
        response = requests.put(url, data=update_data, headers=self.headers)
        return response.status_code == 200 and response.json().get('success', False)
    
    def delete_listing(self, product_id: str) -> bool:
        url = f"{self.base_url}/products/{product_id}"
        
        delete_data = {'deleted': True}
        response = requests.put(url, data=delete_data, headers=self.headers)
        
        return response.status_code == 200 and response.json().get('success', False)
    
    def get_orders(self) -> List[Order]:
        url = f"{self.base_url}/sales"
        response = requests.get(url, headers=self.headers)
        
        if response.status_code != 200:
            return []
        
        orders = []
        result = response.json()
        
        if result.get('success'):
            for sale in result.get('sales', []):
                order = Order(
                    order_id=sale.get('id'),
                    marketplace=self.name,
                    product_id=sale.get('product_id'),
                    quantity=sale.get('quantity', 1),
                    customer_info={
                        'email': sale.get('email'),
                        'name': sale.get('full_name', '')
                    },
                    shipping_address={},  # Digital products - no shipping
                    total_amount=float(sale.get('price', 0)) / 100,
                    metadata=sale
                )
                orders.append(order)
        
        return orders
    
    def handle_webhook(self, data: Dict[str, Any]) -> Optional[Order]:
        # Gumroad webhook for sale notification
        if data.get('seller_id') and data.get('product_id'):
            return Order(
                order_id=data.get('sale_id'),
                marketplace=self.name,
                product_id=data.get('product_id'),
                quantity=data.get('quantity', 1),
                customer_info={
                    'email': data.get('email'),
                    'name': data.get('full_name', '')
                },
                shipping_address={},
                total_amount=float(data.get('price', 0)) / 100,
                metadata=data
            )
        
        return None
    
    def enable_affiliate_program(self, product_id: str, commission_percent: int = 30) -> bool:
        """Enable Gumroad's affiliate program for a product"""
        url = f"{self.base_url}/products/{product_id}"
        
        affiliate_data = {
            'affiliate_enabled': True,
            'affiliate_commission': commission_percent
        }
        
        response = requests.put(url, data=affiliate_data, headers=self.headers)
        return response.status_code == 200 and response.json().get('success', False)