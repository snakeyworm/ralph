from typing import Dict, Any, List, Optional
from core.base import MarketplacePlugin, Product, Order, ListingResult
import requests
import os
import json
import logging

logger = logging.getLogger(__name__)

class ShopifyPlugin(MarketplacePlugin):
    def __init__(self):
        self.shop_url = os.getenv('SHOPIFY_SHOP_URL')
        self.api_key = os.getenv('SHOPIFY_API_KEY')
        self.api_password = os.getenv('SHOPIFY_API_PASSWORD')
        self.api_version = '2023-10'
        self.base_url = f"https://{self.api_key}:{self.api_password}@{self.shop_url}/admin/api/{self.api_version}"
        self.headers = {'Content-Type': 'application/json'}
    
    @property
    def name(self) -> str:
        return 'shopify'
    
    @property
    def requires_oauth(self) -> bool:
        return False
    
    def authenticate(self, credentials: Dict[str, str]) -> bool:
        if all(k in credentials for k in ['shop_url', 'api_key', 'api_password']):
            self.shop_url = credentials['shop_url']
            self.api_key = credentials['api_key']
            self.api_password = credentials['api_password']
            self.base_url = f"https://{self.api_key}:{self.api_password}@{self.shop_url}/admin/api/{self.api_version}"
            return True
        return False
    
    def create_listing(self, product: Product) -> ListingResult:
        url = f"{self.base_url}/products.json"
        
        product_data = {
            "product": {
                "title": product.title,
                "body_html": f"<p>{product.description}</p>",
                "vendor": product.metadata.get('vendor', 'Custom'),
                "product_type": self._map_product_type(product),
                "tags": ', '.join(product.tags),
                "status": "active",
                "variants": self._create_variants(product),
                "images": self._prepare_images(product)
            }
        }
        
        if product.product_type == 'digital':
            product_data['product']['requires_shipping'] = False
        
        response = requests.post(url, headers=self.headers, json=product_data)
        
        if response.status_code == 201:
            result = response.json()
            product_id = result['product']['id']
            handle = result['product']['handle']
            
            return ListingResult(
                success=True,
                marketplace=self.name,
                product_id=str(product_id),
                listing_url=f"https://{self.shop_url}/products/{handle}",
                error=None
            )
        
        return ListingResult(
            success=False,
            marketplace=self.name,
            product_id=None,
            listing_url=None,
            error=f"API error: {response.status_code} - {response.text}"
        )
    
    def _create_variants(self, product: Product) -> List[Dict]:
        variants = []
        
        if product.variants:
            for variant in product.variants:
                variants.append({
                    "option1": variant.get('name', 'Standard'),
                    "price": str(variant.get('price', product.price)),
                    "sku": variant.get('sku', ''),
                    "inventory_quantity": 100,
                    "requires_shipping": product.product_type != 'digital'
                })
        else:
            variants.append({
                "option1": "Default",
                "price": str(product.price),
                "inventory_quantity": 100,
                "requires_shipping": product.product_type != 'digital'
            })
        
        return variants
    
    def _prepare_images(self, product: Product) -> List[Dict]:
        images = []
        
        if product.metadata.get('image_url'):
            images.append({"src": product.metadata['image_url']})
        
        for url in product.metadata.get('additional_images', [])[:5]:
            images.append({"src": url})
        
        return images
    
    def _map_product_type(self, product: Product) -> str:
        if product.product_type == 'book':
            return 'Books'
        elif product.product_type == 'digital':
            return 'Digital Products'
        elif 'canvas' in product.title.lower():
            return 'Wall Art'
        elif 'poster' in product.title.lower():
            return 'Posters'
        return 'Artwork'
    
    def update_listing(self, product_id: str, product: Product) -> bool:
        url = f"{self.base_url}/products/{product_id}.json"
        
        update_data = {
            "product": {
                "id": int(product_id),
                "title": product.title,
                "body_html": f"<p>{product.description}</p>",
                "tags": ', '.join(product.tags)
            }
        }
        
        response = requests.put(url, headers=self.headers, json=update_data)
        return response.status_code == 200
    
    def delete_listing(self, product_id: str) -> bool:
        url = f"{self.base_url}/products/{product_id}.json"
        response = requests.delete(url, headers=self.headers)
        return response.status_code == 200
    
    def get_orders(self) -> List[Order]:
        url = f"{self.base_url}/orders.json?status=any&limit=50"
        response = requests.get(url, headers=self.headers)
        
        if response.status_code != 200:
            return []
        
        orders = []
        for shopify_order in response.json().get('orders', []):
            for line_item in shopify_order.get('line_items', []):
                order = Order(
                    order_id=str(shopify_order['id']),
                    marketplace=self.name,
                    product_id=str(line_item['product_id']),
                    quantity=line_item['quantity'],
                    customer_info={
                        'email': shopify_order.get('email'),
                        'name': shopify_order.get('customer', {}).get('first_name', '') + ' ' + 
                               shopify_order.get('customer', {}).get('last_name', '')
                    },
                    shipping_address=self._extract_shipping(shopify_order),
                    total_amount=float(line_item['price']),
                    metadata=shopify_order
                )
                orders.append(order)
        
        return orders
    
    def _extract_shipping(self, shopify_order: Dict) -> Dict:
        shipping = shopify_order.get('shipping_address', {})
        return {
            'line1': shipping.get('address1', ''),
            'line2': shipping.get('address2', ''),
            'city': shipping.get('city', ''),
            'state': shipping.get('province', ''),
            'zip': shipping.get('zip', ''),
            'country': shipping.get('country_code', '')
        }
    
    def handle_webhook(self, data: Dict[str, Any]) -> Optional[Order]:
        if data.get('topic') == 'orders/create':
            order_data = data.get('order', {})
            
            for line_item in order_data.get('line_items', []):
                return Order(
                    order_id=str(order_data['id']),
                    marketplace=self.name,
                    product_id=str(line_item['product_id']),
                    quantity=line_item['quantity'],
                    customer_info={
                        'email': order_data.get('email'),
                        'name': f"{order_data.get('customer', {}).get('first_name', '')} {order_data.get('customer', {}).get('last_name', '')}"
                    },
                    shipping_address=self._extract_shipping(order_data),
                    total_amount=float(line_item['price']),
                    metadata=order_data
                )
        
        return None