from typing import Dict, Any, List, Optional
from core.base import MarketplacePlugin, Product, Order, ListingResult
import requests
import os
import json
import logging
from datetime import datetime

logger = logging.getLogger(__name__)

class StreetLibPlugin(MarketplacePlugin):
    """
    StreetLib - Global ebook and print book distribution platform
    Distributes to 200+ stores including Apple Books, Google Play Books, Kobo, Barnes & Noble
    BOOKS ONLY - rejects non-book products
    """
    
    def __init__(self):
        self.api_key = os.getenv('STREETLIB_API_KEY')
        self.publisher_id = os.getenv('STREETLIB_PUBLISHER_ID')
        self.base_url = 'https://api.streetlib.com/v1'
        self.headers = {
            'Authorization': f'Bearer {self.api_key}',
            'Content-Type': 'application/json'
        }
        # StreetLib distribution channels
        # Exclude Amazon since we handle that separately
        self.channels = [
            'apple_books', 'google_play', 'kobo', 'barnes_noble',
            'scribd', 'overdrive', 'bibliotheca',
            'hoopla', 'vivlio', 'tolino', 'bookmate', '24symbols'
        ]
    
    @property
    def name(self) -> str:
        return 'streetlib'
    
    @property
    def requires_oauth(self) -> bool:
        return False
    
    def authenticate(self, credentials: Dict[str, str]) -> bool:
        if 'api_key' in credentials:
            self.api_key = credentials['api_key']
            self.headers['Authorization'] = f'Bearer {self.api_key}'
            
            # Test authentication
            test_url = f"{self.base_url}/publisher/info"
            response = requests.get(test_url, headers=self.headers)
            return response.status_code == 200
        return False
    
    def create_listing(self, product: Product) -> ListingResult:
        # STRICTLY BOOKS ONLY
        if product.product_type != 'book':
            return ListingResult(
                success=False,
                marketplace=self.name,
                product_id=None,
                listing_url=None,
                error="StreetLib only accepts books. Product type must be 'book'"
            )
        
        # Validate book metadata
        if not product.isbn:
            return ListingResult(
                success=False,
                marketplace=self.name,
                product_id=None,
                listing_url=None,
                error="ISBN is required for StreetLib distribution"
            )
        
        url = f"{self.base_url}/books"
        
        # Prepare book data for StreetLib
        book_data = {
            "book": {
                "isbn": product.isbn,
                "title": product.title,
                "subtitle": product.metadata.get('subtitle', ''),
                "author": self._format_authors(product.metadata),
                "publisher": product.metadata.get('publisher', 'Self-Published'),
                "publication_date": product.metadata.get('publication_date', datetime.now().strftime('%Y-%m-%d')),
                "language": product.metadata.get('language', 'en'),
                "description": product.description[:4000],  # StreetLib limit
                "categories": self._map_categories(product),
                "keywords": product.tags[:10],
                "price_tiers": self._create_price_tiers(product),
                "formats": self._determine_formats(product),
                "distribution_channels": self._select_channels(product),
                "drm_protection": product.metadata.get('drm', False),
                "preview_percentage": product.metadata.get('preview_percentage', 10),
                "metadata": {
                    "page_count": product.metadata.get('page_count', 100),
                    "word_count": product.metadata.get('word_count'),
                    "edition": product.metadata.get('edition', '1st'),
                    "series": product.metadata.get('series'),
                    "series_number": product.metadata.get('series_number'),
                    "age_range": product.metadata.get('age_range'),
                    "reading_level": product.metadata.get('reading_level')
                }
            }
        }
        
        # Add contributor information
        if product.metadata.get('contributors'):
            book_data['book']['contributors'] = product.metadata['contributors']
        
        response = requests.post(url, headers=self.headers, json=book_data)
        
        if response.status_code == 201:
            result = response.json()
            book_id = result['book']['id']
            
            # Upload book files
            self._upload_book_files(book_id, product)
            
            return ListingResult(
                success=True,
                marketplace=self.name,
                product_id=str(book_id),
                listing_url=f"https://publisher.streetlib.com/books/{book_id}",
                error=None
            )
        
        return ListingResult(
            success=False,
            marketplace=self.name,
            product_id=None,
            listing_url=None,
            error=f"API error: {response.status_code} - {response.text}"
        )
    
    def _format_authors(self, metadata: Dict[str, Any]) -> List[Dict]:
        """Format author information for StreetLib"""
        authors = []
        
        if metadata.get('author'):
            # Handle single author string
            if isinstance(metadata['author'], str):
                authors.append({
                    'name': metadata['author'],
                    'role': 'author',
                    'primary': True
                })
            # Handle multiple authors
            elif isinstance(metadata['author'], list):
                for idx, author in enumerate(metadata['author']):
                    authors.append({
                        'name': author,
                        'role': 'author',
                        'primary': idx == 0
                    })
        
        return authors
    
    def _map_categories(self, product: Product) -> List[str]:
        """Map to BISAC categories used by StreetLib"""
        category_map = {
            'fiction': 'FIC000000',  # Fiction/General
            'nonfiction': 'NON000000',  # Non-fiction/General
            'romance': 'FIC027000',  # Fiction/Romance
            'mystery': 'FIC022000',  # Fiction/Mystery
            'scifi': 'FIC028000',  # Fiction/Science Fiction
            'fantasy': 'FIC009000',  # Fiction/Fantasy
            'business': 'BUS000000',  # Business & Economics
            'self-help': 'SEL000000',  # Self-Help
            'history': 'HIS000000',  # History
            'biography': 'BIO000000',  # Biography
            'cooking': 'CKB000000',  # Cooking
            'art': 'ART000000',  # Art
            'poetry': 'POE000000',  # Poetry
            'children': 'JUV000000',  # Juvenile Fiction
            'young_adult': 'YAF000000'  # Young Adult Fiction
        }
        
        categories = []
        for tag in product.tags:
            if tag.lower() in category_map:
                categories.append(category_map[tag.lower()])
        
        if not categories:
            categories.append('FIC000000')  # Default to Fiction/General
        
        return categories[:3]  # StreetLib allows up to 3 categories
    
    def _create_price_tiers(self, product: Product) -> Dict[str, float]:
        """Create regional pricing tiers"""
        base_price = product.price
        
        return {
            'USD': base_price,
            'EUR': round(base_price * 0.85, 2),
            'GBP': round(base_price * 0.75, 2),
            'CAD': round(base_price * 1.25, 2),
            'AUD': round(base_price * 1.35, 2),
            'JPY': round(base_price * 110, 0),
            'INR': round(base_price * 75, 0),
            'BRL': round(base_price * 5, 2)
        }
    
    def _determine_formats(self, product: Product) -> List[Dict]:
        """Determine book formats available"""
        formats = []
        
        for variant in product.variants:
            format_type = variant.get('format', 'ebook')
            
            if format_type == 'ebook':
                formats.append({
                    'type': 'epub',
                    'price': variant.get('price', product.price),
                    'drm': product.metadata.get('drm', False)
                })
                # Also create Kindle format
                formats.append({
                    'type': 'mobi',
                    'price': variant.get('price', product.price),
                    'drm': product.metadata.get('drm', False)
                })
            elif format_type in ['paperback', 'hardcover']:
                formats.append({
                    'type': 'print',
                    'binding': format_type,
                    'price': variant.get('price', product.price),
                    'pages': product.metadata.get('page_count', 200),
                    'trim_size': product.metadata.get('trim_size', '6x9'),
                    'paper_type': product.metadata.get('paper_type', 'cream')
                })
        
        if not formats:
            # Default to ebook if no formats specified
            formats.append({
                'type': 'epub',
                'price': product.price,
                'drm': False
            })
        
        return formats
    
    def _select_channels(self, product: Product) -> List[str]:
        """Select distribution channels based on metadata"""
        excluded_channels = product.metadata.get('exclude_channels', [])
        selected_channels = []
        
        for channel in self.channels:
            if channel not in excluded_channels:
                selected_channels.append(channel)
        
        # Amazon is always excluded since we handle it separately
        # This prevents any accidental Amazon distribution through StreetLib
        if 'amazon_kindle' in selected_channels:
            selected_channels.remove('amazon_kindle')
        
        return selected_channels
    
    def _upload_book_files(self, book_id: str, product: Product):
        """Upload book manuscript and cover files"""
        upload_url = f"{self.base_url}/books/{book_id}/files"
        
        # Upload manuscript
        if product.source_file:
            with open(product.source_file, 'rb') as file:
                files = {'manuscript': file}
                data = {'type': 'manuscript'}
                response = requests.post(
                    upload_url,
                    headers={'Authorization': f'Bearer {self.api_key}'},
                    files=files,
                    data=data
                )
                if response.status_code == 200:
                    logger.info(f"Uploaded manuscript for book {book_id}")
        
        # Upload cover if available
        cover_path = product.metadata.get('cover_file')
        if cover_path and os.path.exists(cover_path):
            with open(cover_path, 'rb') as file:
                files = {'cover': file}
                data = {'type': 'cover'}
                response = requests.post(
                    upload_url,
                    headers={'Authorization': f'Bearer {self.api_key}'},
                    files=files,
                    data=data
                )
                if response.status_code == 200:
                    logger.info(f"Uploaded cover for book {book_id}")
    
    def update_listing(self, product_id: str, product: Product) -> bool:
        if product.product_type != 'book':
            logger.error("StreetLib only accepts books")
            return False
        
        url = f"{self.base_url}/books/{product_id}"
        
        update_data = {
            "book": {
                "title": product.title,
                "description": product.description[:4000],
                "keywords": product.tags[:10],
                "price_tiers": self._create_price_tiers(product)
            }
        }
        
        response = requests.put(url, headers=self.headers, json=update_data)
        return response.status_code == 200
    
    def delete_listing(self, product_id: str) -> bool:
        url = f"{self.base_url}/books/{product_id}"
        
        # StreetLib typically unpublishes rather than deletes
        unpublish_data = {"book": {"status": "unpublished"}}
        response = requests.put(url, headers=self.headers, json=unpublish_data)
        
        return response.status_code == 200
    
    def get_orders(self) -> List[Order]:
        """Get sales reports from StreetLib"""
        url = f"{self.base_url}/sales/recent"
        response = requests.get(url, headers=self.headers)
        
        if response.status_code != 200:
            return []
        
        orders = []
        for sale in response.json().get('sales', []):
            # StreetLib aggregates sales by channel
            order = Order(
                order_id=str(sale['id']),
                marketplace=f"{self.name}_{sale['channel']}",
                product_id=str(sale['book_id']),
                quantity=sale['quantity'],
                customer_info={
                    'channel': sale['channel'],
                    'country': sale.get('country', 'Unknown')
                },
                shipping_address={},  # Digital only
                total_amount=float(sale['net_revenue']),
                metadata=sale
            )
            orders.append(order)
        
        return orders
    
    def handle_webhook(self, data: Dict[str, Any]) -> Optional[Order]:
        """Handle StreetLib webhook notifications"""
        if data.get('event') == 'sale':
            sale_data = data.get('sale', {})
            
            return Order(
                order_id=str(sale_data.get('id')),
                marketplace=f"{self.name}_{sale_data.get('channel')}",
                product_id=str(sale_data.get('book_id')),
                quantity=sale_data.get('quantity', 1),
                customer_info={
                    'channel': sale_data.get('channel'),
                    'country': sale_data.get('country')
                },
                shipping_address={},
                total_amount=float(sale_data.get('net_revenue', 0)),
                metadata=sale_data
            )
        
        return None
    
    def get_distribution_status(self, book_id: str) -> Dict[str, Any]:
        """Check distribution status across all channels"""
        url = f"{self.base_url}/books/{book_id}/distribution"
        response = requests.get(url, headers=self.headers)
        
        if response.status_code == 200:
            return response.json()
        return {}
    
    def get_sales_report(self, start_date: str, end_date: str) -> Dict[str, Any]:
        """Get detailed sales report for date range"""
        url = f"{self.base_url}/sales/report"
        params = {
            'start_date': start_date,
            'end_date': end_date,
            'group_by': 'channel'
        }
        
        response = requests.get(url, headers=self.headers, params=params)
        
        if response.status_code == 200:
            return response.json()
        return {}