from typing import Dict, Any, List, Optional
from core.base import MarketplacePlugin, Product, Order, ListingResult
import requests
from urllib.parse import urlencode
import os

class EtsyPlugin(MarketplacePlugin):
    def __init__(self):
        self.client_id = os.getenv('ETSY_CLIENT_ID')
        self.client_secret = os.getenv('ETSY_CLIENT_SECRET')
        self.redirect_uri = os.getenv('ETSY_REDIRECT_URI', 'http://localhost:8000/auth/etsy/callback')
        self.base_url = 'https://openapi.etsy.com/v3'
        self.access_token = None
    
    @property
    def name(self) -> str:
        return 'etsy'
    
    @property
    def requires_oauth(self) -> bool:
        return True
    
    def authenticate(self, credentials: Dict[str, str]) -> bool:
        if 'access_token' in credentials:
            self.access_token = credentials['access_token']
            return True
        
        if 'auth_code' in credentials:
            token_data = self._get_access_token(credentials['auth_code'])
            if token_data:
                self.access_token = token_data.get('access_token')
                return True
        
        return False
    
    def _get_access_token(self, auth_code: str) -> Optional[Dict]:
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
    
    def get_auth_url(self) -> str:
        params = {
            'response_type': 'code',
            'client_id': self.client_id,
            'redirect_uri': self.redirect_uri,
            'scope': 'listings_w shops_r transactions_r'
        }
        return f"https://www.etsy.com/oauth/connect?{urlencode(params)}"
    
    def create_listing(self, product: Product) -> ListingResult:
        if not self.access_token:
            return ListingResult(
                success=False,
                marketplace=self.name,
                product_id=None,
                listing_url=None,
                error="Not authenticated"
            )
        
        shop_id = product.metadata.get('shop_id')
        if not shop_id:
            return ListingResult(
                success=False,
                marketplace=self.name,
                product_id=None,
                listing_url=None,
                error="shop_id required in metadata"
            )
        
        url = f"{self.base_url}/application/shops/{shop_id}/listings"
        headers = {'Authorization': f'Bearer {self.access_token}'}
        
        listing_data = {
            'title': product.title,
            'description': product.description,
            'price': product.price,
            'who_made': product.metadata.get('who_made', 'i_did'),
            'when_made': product.metadata.get('when_made', '2020_2023'),
            'taxonomy_id': product.metadata.get('taxonomy_id', 1),
            'shipping_template_id': product.metadata.get('shipping_template_id'),
            'materials': product.metadata.get('materials', []),
            'tags': product.tags[:13]
        }
        
        response = requests.post(url, headers=headers, json=listing_data)
        
        if response.status_code == 201:
            result = response.json()
            return ListingResult(
                success=True,
                marketplace=self.name,
                product_id=str(result.get('listing_id')),
                listing_url=result.get('url'),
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
        if not self.access_token:
            return False
        
        url = f"{self.base_url}/application/listings/{product_id}"
        headers = {'Authorization': f'Bearer {self.access_token}'}
        
        update_data = {
            'title': product.title,
            'description': product.description,
            'price': product.price,
            'tags': product.tags[:13]
        }
        
        response = requests.put(url, headers=headers, json=update_data)
        return response.status_code == 200
    
    def delete_listing(self, product_id: str) -> bool:
        if not self.access_token:
            return False
        
        url = f"{self.base_url}/application/listings/{product_id}"
        headers = {'Authorization': f'Bearer {self.access_token}'}
        
        response = requests.delete(url, headers=headers)
        return response.status_code in [200, 204]
    
    def get_orders(self) -> List[Order]:
        if not self.access_token:
            return []
        
        shop_id = os.getenv('ETSY_SHOP_ID')
        if not shop_id:
            return []
        
        url = f"{self.base_url}/application/shops/{shop_id}/receipts"
        headers = {'Authorization': f'Bearer {self.access_token}'}
        
        response = requests.get(url, headers=headers)
        if response.status_code != 200:
            return []
        
        orders = []
        for receipt in response.json().get('results', []):
            order = Order(
                order_id=str(receipt.get('receipt_id')),
                marketplace=self.name,
                product_id=str(receipt.get('listing_id')),
                quantity=receipt.get('quantity', 1),
                customer_info={
                    'email': receipt.get('buyer_email'),
                    'name': receipt.get('name')
                },
                shipping_address={
                    'line1': receipt.get('first_line'),
                    'city': receipt.get('city'),
                    'state': receipt.get('state'),
                    'zip': receipt.get('zip'),
                    'country': receipt.get('country_iso')
                },
                total_amount=float(receipt.get('grandtotal', {}).get('amount', 0)) / 100,
                metadata=receipt
            )
            orders.append(order)
        
        return orders
    
    def handle_webhook(self, data: Dict[str, Any]) -> Optional[Order]:
        if data.get('event_type') != 'order_paid':
            return None
        
        order_data = data.get('data', {})
        
        return Order(
            order_id=str(order_data.get('receipt_id')),
            marketplace=self.name,
            product_id=str(order_data.get('listing_id')),
            quantity=order_data.get('quantity', 1),
            customer_info={
                'email': order_data.get('buyer_email'),
                'name': order_data.get('name')
            },
            shipping_address={
                'line1': order_data.get('first_line'),
                'city': order_data.get('city'),
                'state': order_data.get('state'),
                'zip': order_data.get('zip'),
                'country': order_data.get('country_iso')
            },
            total_amount=float(order_data.get('grandtotal', 0)),
            metadata=order_data
        )