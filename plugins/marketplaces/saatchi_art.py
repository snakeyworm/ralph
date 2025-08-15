from typing import Dict, Any, List, Optional
from core.base import MarketplacePlugin, Product, Order, ListingResult
import requests
import os
import logging

logger = logging.getLogger(__name__)

class SaatchiArtPlugin(MarketplacePlugin):
    """
    Saatchi Art - Premium online art gallery for original art and limited editions
    High-end marketplace with curator review process
    """
    
    def __init__(self):
        self.artist_id = os.getenv('SAATCHI_ARTIST_ID')
        self.api_key = os.getenv('SAATCHI_API_KEY')
        self.base_url = 'https://api.saatchiart.com/v1'
        self.headers = {
            'Authorization': f'Bearer {self.api_key}',
            'Content-Type': 'application/json'
        }
    
    @property
    def name(self) -> str:
        return 'saatchi_art'
    
    @property
    def requires_oauth(self) -> bool:
        return True
    
    def authenticate(self, credentials: Dict[str, str]) -> bool:
        if 'api_key' in credentials:
            self.api_key = credentials['api_key']
            self.headers['Authorization'] = f'Bearer {self.api_key}'
            return True
        return False
    
    def create_listing(self, product: Product) -> ListingResult:
        if product.product_type == 'digital':
            return ListingResult(
                success=False,
                marketplace=self.name,
                product_id=None,
                listing_url=None,
                error="Saatchi Art only accepts physical original art and limited editions"
            )
        
        url = f"{self.base_url}/artworks"
        
        artwork_data = {
            "artwork": {
                "title": product.title,
                "description": product.description,
                "category": self._determine_category(product),
                "medium": product.metadata.get('medium', 'Canvas'),
                "materials": product.metadata.get('materials', 'Canvas, Acrylic'),
                "style": self._determine_style(product),
                "subject": self._determine_subject(product),
                "dimensions": self._format_dimensions(product),
                "year": product.metadata.get('year', 2024),
                "price": product.price,
                "is_original": product.metadata.get('is_original', False),
                "is_limited_edition": product.metadata.get('is_limited_edition', True),
                "edition_size": product.metadata.get('edition_size', 100),
                "keywords": product.tags[:10],
                "shipping": {
                    "ships_from": product.metadata.get('ships_from', 'United States'),
                    "processing_time": product.metadata.get('processing_days', 3),
                    "ready_to_hang": product.metadata.get('ready_to_hang', True)
                }
            }
        }
        
        if product.metadata.get('is_limited_edition'):
            artwork_data['artwork']['certificate_of_authenticity'] = True
            artwork_data['artwork']['signed'] = True
        
        response = requests.post(url, headers=self.headers, json=artwork_data)
        
        if response.status_code == 201:
            result = response.json()
            artwork_id = result['artwork']['id']
            
            return ListingResult(
                success=True,
                marketplace=self.name,
                product_id=str(artwork_id),
                listing_url=f"https://www.saatchiart.com/art/{artwork_id}",
                error=None
            )
        
        return ListingResult(
            success=False,
            marketplace=self.name,
            product_id=None,
            listing_url=None,
            error=f"API error: {response.status_code} - {response.text}"
        )
    
    def _determine_category(self, product: Product) -> str:
        categories = {
            'painting': 'Paintings',
            'photography': 'Photography',
            'sculpture': 'Sculpture',
            'drawing': 'Drawings',
            'print': 'Prints',
            'digital': 'Digital Art',
            'mixed': 'Mixed Media'
        }
        
        for tag in product.tags:
            if tag.lower() in categories:
                return categories[tag.lower()]
        
        return 'Paintings'
    
    def _determine_style(self, product: Product) -> str:
        styles = {
            'abstract': 'Abstract',
            'modern': 'Modern',
            'contemporary': 'Contemporary',
            'impressionist': 'Impressionist',
            'pop': 'Pop Art',
            'minimalist': 'Minimalist',
            'surreal': 'Surrealism',
            'expressionist': 'Expressionism'
        }
        
        for tag in product.tags:
            if tag.lower() in styles:
                return styles[tag.lower()]
        
        return 'Contemporary'
    
    def _determine_subject(self, product: Product) -> str:
        subjects = {
            'landscape': 'Landscape',
            'portrait': 'Portrait',
            'abstract': 'Abstract',
            'nature': 'Nature',
            'people': 'People',
            'animal': 'Animals',
            'architecture': 'Architecture',
            'still life': 'Still Life'
        }
        
        for tag in product.tags:
            if tag.lower() in subjects:
                return subjects[tag.lower()]
        
        return 'Abstract'
    
    def _format_dimensions(self, product: Product) -> Dict:
        size = product.metadata.get('size', '24x36')
        if isinstance(size, str) and 'x' in size:
            width, height = size.split('x')
            return {
                'width': float(width),
                'height': float(height),
                'depth': product.metadata.get('depth', 1.5),
                'unit': 'in'
            }
        return {'width': 24, 'height': 36, 'depth': 1.5, 'unit': 'in'}
    
    def update_listing(self, product_id: str, product: Product) -> bool:
        url = f"{self.base_url}/artworks/{product_id}"
        
        update_data = {
            "artwork": {
                "title": product.title,
                "description": product.description,
                "price": product.price,
                "keywords": product.tags[:10]
            }
        }
        
        response = requests.put(url, headers=self.headers, json=update_data)
        return response.status_code == 200
    
    def delete_listing(self, product_id: str) -> bool:
        url = f"{self.base_url}/artworks/{product_id}"
        response = requests.delete(url, headers=self.headers)
        return response.status_code in [200, 204]
    
    def get_orders(self) -> List[Order]:
        url = f"{self.base_url}/orders"
        response = requests.get(url, headers=self.headers)
        
        if response.status_code != 200:
            return []
        
        orders = []
        for saatchi_order in response.json().get('orders', []):
            order = Order(
                order_id=str(saatchi_order['id']),
                marketplace=self.name,
                product_id=str(saatchi_order['artwork_id']),
                quantity=1,  # Saatchi Art typically sells single pieces
                customer_info={
                    'email': saatchi_order.get('buyer_email'),
                    'name': saatchi_order.get('buyer_name')
                },
                shipping_address={
                    'line1': saatchi_order.get('shipping_address'),
                    'city': saatchi_order.get('shipping_city'),
                    'state': saatchi_order.get('shipping_state'),
                    'zip': saatchi_order.get('shipping_zip'),
                    'country': saatchi_order.get('shipping_country')
                },
                total_amount=float(saatchi_order.get('total_amount', 0)),
                metadata=saatchi_order
            )
            orders.append(order)
        
        return orders
    
    def handle_webhook(self, data: Dict[str, Any]) -> Optional[Order]:
        if data.get('event') == 'artwork.sold':
            order_data = data.get('order', {})
            
            return Order(
                order_id=str(order_data.get('id')),
                marketplace=self.name,
                product_id=str(order_data.get('artwork_id')),
                quantity=1,
                customer_info={
                    'email': order_data.get('buyer_email'),
                    'name': order_data.get('buyer_name')
                },
                shipping_address={
                    'line1': order_data.get('shipping_address'),
                    'city': order_data.get('shipping_city'),
                    'state': order_data.get('shipping_state'),
                    'zip': order_data.get('shipping_zip'),
                    'country': order_data.get('shipping_country')
                },
                total_amount=float(order_data.get('total_amount', 0)),
                metadata=order_data
            )
        
        return None