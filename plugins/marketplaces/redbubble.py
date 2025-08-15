from typing import Dict, Any, List, Optional
from core.base import MarketplacePlugin, Product, Order, ListingResult
import os
import json
import logging
from datetime import datetime

logger = logging.getLogger(__name__)

class RedbubblePlugin(MarketplacePlugin):
    """
    Redbubble - Print-on-demand marketplace
    Note: Redbubble doesn't provide public API, this creates upload queue
    Products must be manually uploaded through their interface
    """
    
    def __init__(self):
        self.username = os.getenv('REDBUBBLE_USERNAME')
        self.queue_file = 'redbubble_queue.json'
        self.queue = self._load_queue()
    
    @property
    def name(self) -> str:
        return 'redbubble'
    
    @property
    def requires_oauth(self) -> bool:
        return False
    
    def authenticate(self, credentials: Dict[str, str]) -> bool:
        if 'username' in credentials:
            self.username = credentials['username']
            return True
        return False
    
    def create_listing(self, product: Product) -> ListingResult:
        if product.product_type not in ['physical', 'digital']:
            return ListingResult(
                success=False,
                marketplace=self.name,
                product_id=None,
                listing_url=None,
                error="Redbubble only supports artwork for physical products"
            )
        
        queue_id = f"rb_{datetime.utcnow().strftime('%Y%m%d_%H%M%S')}_{len(self.queue)}"
        
        redbubble_data = {
            'queue_id': queue_id,
            'title': product.title[:50],  # Redbubble title limit
            'description': product.description,
            'tags': self._format_tags(product.tags),
            'default_products': self._select_default_products(product),
            'mature_content': product.metadata.get('mature_content', False),
            'media_type': 'Graphic Design',
            'status': 'pending_upload',
            'created_at': datetime.utcnow().isoformat(),
            'instructions': self._generate_upload_instructions(product)
        }
        
        self.queue[queue_id] = redbubble_data
        self._save_queue()
        
        return ListingResult(
            success=True,
            marketplace=self.name,
            product_id=queue_id,
            listing_url=None,
            error="Queued for manual upload to Redbubble"
        )
    
    def _format_tags(self, tags: List[str]) -> str:
        """Redbubble requires specific tag formatting"""
        formatted_tags = []
        for tag in tags[:15]:  # Redbubble tag limit
            # Remove special characters, keep alphanumeric and spaces
            clean_tag = ''.join(c for c in tag if c.isalnum() or c.isspace())
            formatted_tags.append(clean_tag.lower())
        return ' '.join(formatted_tags)
    
    def _select_default_products(self, product: Product) -> List[str]:
        """Select which Redbubble products to enable"""
        products = ['Art Print', 'Canvas Print', 'Poster']
        
        if 'apparel' not in product.metadata.get('exclude', []):
            products.extend(['T-Shirt', 'Hoodie', 'Tank Top'])
        
        if 'accessories' not in product.metadata.get('exclude', []):
            products.extend(['Sticker', 'iPhone Case', 'Tote Bag', 'Mug'])
        
        if 'home' not in product.metadata.get('exclude', []):
            products.extend(['Throw Pillow', 'Duvet Cover', 'Bath Mat'])
        
        return products
    
    def _generate_upload_instructions(self, product: Product) -> Dict[str, Any]:
        return {
            'steps': [
                "1. Go to https://www.redbubble.com/portfolio/upload",
                f"2. Upload image file: {product.source_file}",
                f"3. Title: {product.title[:50]}",
                f"4. Tags: {self._format_tags(product.tags)}",
                "5. Select products: " + ', '.join(self._select_default_products(product)),
                "6. Set pricing markup (recommended 20-40%)",
                "7. Publish artwork"
            ],
            'recommended_settings': {
                'default_markup': '30%',
                'enable_all_products': False,
                'safe_for_work': not product.metadata.get('mature_content', False)
            },
            'file_requirements': {
                'min_resolution': '2400x3200px',
                'format': 'PNG with transparent background preferred',
                'color_space': 'sRGB',
                'max_file_size': '25MB'
            }
        }
    
    def update_listing(self, product_id: str, product: Product) -> bool:
        if product_id in self.queue:
            self.queue[product_id]['title'] = product.title[:50]
            self.queue[product_id]['tags'] = self._format_tags(product.tags)
            self.queue[product_id]['updated_at'] = datetime.utcnow().isoformat()
            self._save_queue()
            return True
        return False
    
    def delete_listing(self, product_id: str) -> bool:
        if product_id in self.queue:
            self.queue[product_id]['status'] = 'deleted'
            self._save_queue()
            return True
        return False
    
    def get_orders(self) -> List[Order]:
        # Redbubble handles fulfillment directly
        return []
    
    def handle_webhook(self, data: Dict[str, Any]) -> Optional[Order]:
        # Redbubble doesn't provide webhooks
        return None
    
    def mark_as_uploaded(self, queue_id: str, redbubble_url: str = None):
        """Mark a queued item as uploaded to Redbubble"""
        if queue_id in self.queue:
            self.queue[queue_id]['status'] = 'uploaded'
            self.queue[queue_id]['uploaded_at'] = datetime.utcnow().isoformat()
            if redbubble_url:
                self.queue[queue_id]['redbubble_url'] = redbubble_url
            self._save_queue()
            logger.info(f"Marked {queue_id} as uploaded to Redbubble")
    
    def export_pending_uploads(self) -> List[Dict]:
        """Get all pending uploads for manual processing"""
        pending = []
        for queue_id, data in self.queue.items():
            if data['status'] == 'pending_upload':
                pending.append(data)
        return pending
    
    def _load_queue(self) -> Dict[str, Any]:
        if os.path.exists(self.queue_file):
            with open(self.queue_file, 'r') as f:
                return json.load(f)
        return {}
    
    def _save_queue(self):
        with open(self.queue_file, 'w') as f:
            json.dump(self.queue, f, indent=2)