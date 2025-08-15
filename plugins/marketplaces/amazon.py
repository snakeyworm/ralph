from typing import Dict, Any, List, Optional
from core.base import MarketplacePlugin, Product, Order, ListingResult
import os
import json
import logging

logger = logging.getLogger(__name__)

class AmazonPlugin(MarketplacePlugin):
    """
    Amazon doesn't provide direct listing API for individual sellers.
    This plugin creates structured data for:
    - Amazon Handmade (application required)
    - Amazon Seller Central (manual listing)
    - KDP for books (uses kdp_queue fulfillment)
    """
    
    def __init__(self):
        self.seller_id = os.getenv('AMAZON_SELLER_ID')
        self.mws_auth_token = os.getenv('AMAZON_MWS_TOKEN')
        self.base_url = 'https://sellercentral.amazon.com'
        self.queue_file = 'amazon_listing_queue.json'
        self.queue = self._load_queue()
    
    @property
    def name(self) -> str:
        return 'amazon'
    
    @property
    def requires_oauth(self) -> bool:
        return False
    
    def authenticate(self, credentials: Dict[str, str]) -> bool:
        if credentials.get('seller_id'):
            self.seller_id = credentials['seller_id']
            return True
        return False
    
    def create_listing(self, product: Product) -> ListingResult:
        if product.product_type == 'book':
            return self._queue_book_for_kdp(product)
        
        listing_data = {
            'product_id': f"AMZ_{product.metadata.get('sku', os.urandom(8).hex())}",
            'title': product.title[:200],
            'description': product.description[:2000],
            'bullet_points': self._generate_bullet_points(product),
            'search_terms': product.tags[:5],
            'price': product.price,
            'category': self._map_category(product),
            'product_type': product.product_type,
            'brand': product.metadata.get('brand', 'Generic'),
            'manufacturer': product.metadata.get('manufacturer', 'Custom'),
            'item_type': self._determine_item_type(product)
        }
        
        if product.product_type == 'physical':
            listing_data['fulfillment_channel'] = 'MFN'
            listing_data['handling_time'] = 3
            listing_data['shipping_template'] = 'standard'
        
        queue_id = f"amz_queue_{len(self.queue)}"
        self.queue[queue_id] = {
            'listing_data': listing_data,
            'status': 'pending',
            'created_at': datetime.utcnow().isoformat(),
            'product': product.__dict__
        }
        self._save_queue()
        
        return ListingResult(
            success=True,
            marketplace=self.name,
            product_id=queue_id,
            listing_url=None,
            error=None
        )
    
    def _queue_book_for_kdp(self, product: Product) -> ListingResult:
        return ListingResult(
            success=True,
            marketplace=self.name,
            product_id=f"kdp_{product.isbn or 'pending'}",
            listing_url=None,
            error="Book queued for KDP - use kdp_queue fulfillment"
        )
    
    def _generate_bullet_points(self, product: Product) -> List[str]:
        points = []
        
        if product.metadata.get('material'):
            points.append(f"Premium {product.metadata['material']} construction")
        
        if product.metadata.get('size'):
            points.append(f"Size: {product.metadata['size']}")
        
        if product.product_type == 'digital':
            points.append("Instant digital download")
            points.append(f"File formats: {', '.join(product.metadata.get('formats', ['Digital']))}")
        
        for tag in product.tags[:3]:
            points.append(f"Perfect for {tag} enthusiasts")
        
        return points[:5]
    
    def _map_category(self, product: Product) -> str:
        category_map = {
            'art': 'Handmade Products > Artwork > Prints',
            'canvas': 'Handmade Products > Artwork > Paintings',
            'digital': 'Digital Products > Graphics',
            'book': 'Books > Arts & Photography',
            'photography': 'Handmade Products > Artwork > Photography'
        }
        
        for tag in product.tags:
            if tag.lower() in category_map:
                return category_map[tag.lower()]
        
        return 'Handmade Products > Artwork > Other'
    
    def _determine_item_type(self, product: Product) -> str:
        if 'canvas' in product.title.lower():
            return 'canvas-print'
        elif 'poster' in product.title.lower():
            return 'poster'
        elif product.product_type == 'digital':
            return 'digital-download'
        elif product.product_type == 'book':
            return 'book'
        return 'artwork'
    
    def update_listing(self, product_id: str, product: Product) -> bool:
        if product_id in self.queue:
            self.queue[product_id]['listing_data']['title'] = product.title
            self.queue[product_id]['listing_data']['price'] = product.price
            self._save_queue()
            return True
        return False
    
    def delete_listing(self, product_id: str) -> bool:
        if product_id in self.queue:
            del self.queue[product_id]
            self._save_queue()
            return True
        return False
    
    def get_orders(self) -> List[Order]:
        return []
    
    def handle_webhook(self, data: Dict[str, Any]) -> Optional[Order]:
        return None
    
    def _load_queue(self) -> Dict[str, Any]:
        if os.path.exists(self.queue_file):
            with open(self.queue_file, 'r') as f:
                return json.load(f)
        return {}
    
    def _save_queue(self):
        with open(self.queue_file, 'w') as f:
            json.dump(self.queue, f, indent=2)
    
    def export_bulk_upload_file(self) -> str:
        """Generate Amazon bulk upload template file"""
        import csv
        from datetime import datetime
        
        filename = f"amazon_bulk_upload_{datetime.now().strftime('%Y%m%d_%H%M%S')}.csv"
        
        with open(filename, 'w', newline='') as csvfile:
            fieldnames = ['SKU', 'Title', 'Description', 'Price', 'Quantity', 'Brand']
            writer = csv.DictWriter(csvfile, fieldnames=fieldnames)
            writer.writeheader()
            
            for queue_id, item in self.queue.items():
                if item['status'] == 'pending':
                    data = item['listing_data']
                    writer.writerow({
                        'SKU': data['product_id'],
                        'Title': data['title'],
                        'Description': data['description'],
                        'Price': data['price'],
                        'Quantity': 100,
                        'Brand': data['brand']
                    })
        
        logger.info(f"Exported Amazon bulk upload file: {filename}")
        return filename