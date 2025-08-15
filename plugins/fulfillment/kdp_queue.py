from typing import Dict, Any, Optional, List
from core.base import FulfillmentPlugin, Product, Order
import json
import os
from datetime import datetime
import logging

logger = logging.getLogger(__name__)

class KDPQueuePlugin(FulfillmentPlugin):
    """
    Amazon KDP (Kindle Direct Publishing) doesn't provide an API.
    This plugin creates a queue of books to be manually uploaded to KDP.
    It generates all necessary metadata and formatting for manual processing.
    """
    
    def __init__(self):
        self.queue_file = 'kdp_queue.json'
        self.queue_dir = 'kdp_ready'
        os.makedirs(self.queue_dir, exist_ok=True)
        self.queue = self._load_queue()
    
    @property
    def name(self) -> str:
        return 'kdp_queue'
    
    def upload_asset(self, file_path: str, metadata: Dict[str, Any]) -> str:
        import shutil
        import hashlib
        
        file_hash = hashlib.md5(open(file_path, 'rb').read()).hexdigest()[:8]
        timestamp = datetime.utcnow().strftime('%Y%m%d_%H%M%S')
        asset_id = f"kdp_{file_hash}_{timestamp}"
        
        filename = os.path.basename(file_path)
        destination = os.path.join(self.queue_dir, asset_id, filename)
        os.makedirs(os.path.dirname(destination), exist_ok=True)
        
        shutil.copy2(file_path, destination)
        
        metadata_file = os.path.join(self.queue_dir, asset_id, 'metadata.json')
        with open(metadata_file, 'w') as f:
            json.dump(metadata, f, indent=2)
        
        logger.info(f"Queued asset for KDP: {asset_id}")
        return asset_id
    
    def create_product(self, asset_id: str, product: Product) -> str:
        product_id = f"{asset_id}_product"
        
        kdp_metadata = self._generate_kdp_metadata(product)
        
        queue_entry = {
            'id': product_id,
            'asset_id': asset_id,
            'title': product.title,
            'description': product.description,
            'status': 'pending',
            'created_at': datetime.utcnow().isoformat(),
            'kdp_metadata': kdp_metadata,
            'product_data': {
                'price': product.price,
                'tags': product.tags,
                'metadata': product.metadata,
                'variants': product.variants,
                'isbn': product.isbn
            }
        }
        
        self.queue[product_id] = queue_entry
        self._save_queue()
        
        self._create_kdp_package(product_id, product, kdp_metadata)
        
        logger.info(f"Created KDP queue entry: {product_id}")
        return product_id
    
    def _generate_kdp_metadata(self, product: Product) -> Dict[str, Any]:
        """Generate KDP-specific metadata for manual entry"""
        
        categories = self._map_categories(product.tags)
        keywords = self._generate_keywords(product)
        
        return {
            'book_title': product.title[:200],
            'subtitle': product.metadata.get('subtitle', ''),
            'series': product.metadata.get('series', ''),
            'edition_number': product.metadata.get('edition', ''),
            'author': product.metadata.get('author', 'Unknown Author'),
            'contributors': product.metadata.get('contributors', []),
            'description': product.description[:4000],
            'publishing_rights': 'I own the copyright',
            'keywords': keywords[:7],
            'categories': categories[:2],
            'adult_content': product.metadata.get('adult_content', False),
            'primary_marketplace': 'Amazon.com',
            
            'print_options': {
                'trim_size': product.metadata.get('trim_size', '6 x 9 in'),
                'interior_color': product.metadata.get('color_interior', False),
                'paper_type': product.metadata.get('paper_type', 'White'),
                'cover_finish': product.metadata.get('cover_finish', 'Matte'),
                'page_count': product.metadata.get('page_count', 100)
            },
            
            'pricing': {
                'us_price': product.price,
                'print_cost': self.get_production_cost(product),
                'royalty_option': '70%' if product.price >= 2.99 and product.price <= 9.99 else '35%',
                'territories': product.metadata.get('territories', ['All territories'])
            },
            
            'isbn': product.isbn or 'Use free KDP ISBN',
            'publication_date': product.metadata.get('publication_date', datetime.utcnow().strftime('%Y-%m-%d'))
        }
    
    def _map_categories(self, tags: List[str]) -> List[str]:
        """Map generic tags to Amazon KDP categories"""
        category_map = {
            'fiction': 'Fiction > General',
            'romance': 'Fiction > Romance > Contemporary',
            'mystery': 'Fiction > Mystery & Detective > General',
            'scifi': 'Fiction > Science Fiction > General',
            'fantasy': 'Fiction > Fantasy > General',
            'business': 'Business & Money > Business Culture',
            'self-help': 'Self-Help > Personal Transformation',
            'cookbook': 'Cookbooks, Food & Wine > General',
            'history': 'History > General',
            'biography': 'Biographies & Memoirs > General'
        }
        
        categories = []
        for tag in tags:
            if tag.lower() in category_map:
                categories.append(category_map[tag.lower()])
        
        if not categories:
            categories.append('Fiction > General')
        
        return categories
    
    def _generate_keywords(self, product: Product) -> List[str]:
        """Generate KDP search keywords"""
        keywords = product.tags[:5]
        
        if product.metadata.get('genre'):
            keywords.append(product.metadata['genre'])
        
        if product.metadata.get('author'):
            keywords.append(product.metadata['author'])
        
        return list(set(keywords))[:7]
    
    def _create_kdp_package(self, product_id: str, product: Product, kdp_metadata: Dict[str, Any]):
        """Create a ready-to-upload package for KDP"""
        
        package_dir = os.path.join(self.queue_dir, product_id)
        os.makedirs(package_dir, exist_ok=True)
        
        instructions_file = os.path.join(package_dir, 'KDP_UPLOAD_INSTRUCTIONS.md')
        with open(instructions_file, 'w') as f:
            f.write(f"""# KDP Upload Instructions

## Book Details
- **Title**: {kdp_metadata['book_title']}
- **Author**: {kdp_metadata['author']}
- **ISBN**: {kdp_metadata['isbn']}
- **Publication Date**: {kdp_metadata['publication_date']}

## Upload Steps

1. **Login to KDP**
   - Go to https://kdp.amazon.com
   - Sign in with your Amazon account

2. **Create New Title**
   - Click "Create" > "Kindle eBook" or "Paperback"
   - Select marketplace: {kdp_metadata['primary_marketplace']}

3. **Enter Book Details**
   - Title: {kdp_metadata['book_title']}
   - Subtitle: {kdp_metadata['subtitle']}
   - Author: {kdp_metadata['author']}
   - Description: See description.txt file
   - Keywords: {', '.join(kdp_metadata['keywords'])}
   - Categories: {', '.join(kdp_metadata['categories'])}
   - Adult Content: {'Yes' if kdp_metadata['adult_content'] else 'No'}

4. **Upload Files**
   - Interior file: Upload the PDF/EPUB from this folder
   - Cover file: Upload the cover image if available

5. **Set Pricing**
   - List Price: ${kdp_metadata['pricing']['us_price']}
   - Royalty Option: {kdp_metadata['pricing']['royalty_option']}
   - Territories: {', '.join(kdp_metadata['pricing']['territories'])}

6. **Print Options** (if paperback)
   - Trim Size: {kdp_metadata['print_options']['trim_size']}
   - Interior: {'Color' if kdp_metadata['print_options']['interior_color'] else 'Black & White'}
   - Paper: {kdp_metadata['print_options']['paper_type']}
   - Cover: {kdp_metadata['print_options']['cover_finish']}

7. **Review and Publish**
   - Review all details
   - Click "Publish Your Kindle eBook" or "Publish Your Paperback"

## Important Notes
- Print cost estimate: ${kdp_metadata['pricing']['print_cost']}
- Review time: 24-72 hours
- Make sure interior file meets KDP requirements
- Cover must include spine and back for paperback

## Files in This Package
- Interior file (PDF/EPUB)
- metadata.json (full metadata)
- description.txt (book description)
""")
        
        description_file = os.path.join(package_dir, 'description.txt')
        with open(description_file, 'w') as f:
            f.write(kdp_metadata['description'])
        
        metadata_file = os.path.join(package_dir, 'kdp_metadata.json')
        with open(metadata_file, 'w') as f:
            json.dump(kdp_metadata, f, indent=2)
        
        logger.info(f"Created KDP package at: {package_dir}")
    
    def place_order(self, order: Order) -> Dict[str, Any]:
        """KDP doesn't support direct orders - this marks the product as ready for manual publishing"""
        
        if order.product_id in self.queue:
            self.queue[order.product_id]['status'] = 'ready_for_publish'
            self.queue[order.product_id]['order_data'] = {
                'order_id': order.order_id,
                'marketplace': order.marketplace,
                'customer_info': order.customer_info,
                'requested_at': datetime.utcnow().isoformat()
            }
            self._save_queue()
            
            logger.info(f"KDP product {order.product_id} marked as ready for publish")
            
            return {
                'status': 'queued',
                'message': 'Product queued for manual KDP publishing',
                'product_id': order.product_id,
                'instructions_path': os.path.join(self.queue_dir, order.product_id, 'KDP_UPLOAD_INSTRUCTIONS.md')
            }
        
        raise Exception(f"Product {order.product_id} not found in KDP queue")
    
    def get_order_status(self, order_id: str) -> str:
        for product_id, entry in self.queue.items():
            if entry.get('order_data', {}).get('order_id') == order_id:
                return entry['status']
        return 'not_found'
    
    def get_shipping_info(self, order_id: str) -> Dict[str, Any]:
        return {
            'type': 'digital',
            'message': 'KDP handles delivery directly through Amazon'
        }
    
    def get_production_cost(self, product: Product) -> float:
        """Calculate KDP printing cost"""
        
        page_count = product.metadata.get('page_count', 100)
        is_color = product.metadata.get('color_interior', False)
        trim_size = product.metadata.get('trim_size', '6 x 9')
        
        fixed_cost = 0.85
        
        if is_color:
            per_page = 0.07
            if '8.5 x 11' in trim_size:
                per_page = 0.10
        else:
            per_page = 0.012
            if '8.5 x 11' in trim_size:
                per_page = 0.02
        
        return round(fixed_cost + (page_count * per_page), 2)
    
    def get_queue_status(self) -> List[Dict[str, Any]]:
        """Get status of all items in KDP queue"""
        
        status_list = []
        for product_id, entry in self.queue.items():
            status_list.append({
                'product_id': product_id,
                'title': entry['title'],
                'status': entry['status'],
                'created_at': entry['created_at'],
                'instructions': os.path.join(self.queue_dir, product_id, 'KDP_UPLOAD_INSTRUCTIONS.md')
            })
        
        return sorted(status_list, key=lambda x: x['created_at'], reverse=True)
    
    def mark_as_published(self, product_id: str, asin: str = None):
        """Mark a queued item as published on KDP"""
        
        if product_id in self.queue:
            self.queue[product_id]['status'] = 'published'
            self.queue[product_id]['published_at'] = datetime.utcnow().isoformat()
            if asin:
                self.queue[product_id]['asin'] = asin
            self._save_queue()
            logger.info(f"Marked {product_id} as published on KDP")
    
    def _load_queue(self) -> Dict[str, Any]:
        if os.path.exists(self.queue_file):
            with open(self.queue_file, 'r') as f:
                return json.load(f)
        return {}
    
    def _save_queue(self):
        with open(self.queue_file, 'w') as f:
            json.dump(self.queue, f, indent=2)