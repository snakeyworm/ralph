from typing import Dict, Any, Optional
from core.base import FulfillmentPlugin, Product, Order
from core.digital_delivery import DigitalDeliveryManager
import os
import logging

logger = logging.getLogger(__name__)

class DigitalDeliveryPlugin(FulfillmentPlugin):
    """
    Fulfillment plugin for digital products (ebooks, PDFs, digital art, etc.)
    No physical production - just secure download delivery
    """
    
    def __init__(self):
        self.delivery_manager = DigitalDeliveryManager()
        self.products = {}
        self._load_products()
    
    @property
    def name(self) -> str:
        return 'digital_delivery'
    
    def upload_asset(self, file_path: str, metadata: Dict[str, Any]) -> str:
        """Upload digital file to storage and get back an asset ID"""
        
        product_id = metadata.get('product_id')
        asset_key = self.delivery_manager.upload_file(file_path, product_id)
        
        logger.info(f"Uploaded digital asset: {asset_key}")
        return asset_key
    
    def create_product(self, asset_id: str, product: Product) -> str:
        """Create a digital product entry"""
        
        import hashlib
        from datetime import datetime
        
        product_id = f"digital_{hashlib.md5(f'{asset_id}_{datetime.utcnow()}'.encode()).hexdigest()[:12]}"
        
        product_entry = {
            'id': product_id,
            'asset_id': asset_id,
            'title': product.title,
            'description': product.description,
            'price': product.price,
            'file_type': os.path.splitext(product.source_file)[1],
            'metadata': product.metadata,
            'created_at': datetime.utcnow().isoformat(),
            'download_count': 0,
            'variants': product.variants
        }
        
        self.products[product_id] = product_entry
        self._save_products()
        
        logger.info(f"Created digital product: {product_id}")
        return product_id
    
    def place_order(self, order: Order) -> Dict[str, Any]:
        """Process a digital order - generate download link and send to customer"""
        
        if order.product_id not in self.products:
            raise Exception(f"Digital product {order.product_id} not found")
        
        product = self.products[order.product_id]
        asset_id = product['asset_id']
        
        download_info = self.delivery_manager.generate_download_link(
            file_key=asset_id,
            customer_email=order.customer_info.get('email'),
            order_id=order.order_id
        )
        
        product['download_count'] += 1
        self._save_products()
        
        result = {
            'order_id': order.order_id,
            'product_id': order.product_id,
            'status': 'completed',
            'download_url': download_info['download_url'],
            'expires_at': download_info['expires_at'],
            'delivery_method': 'instant_download',
            'customer_notified': True
        }
        
        logger.info(f"Digital order processed: {order.order_id}")
        return result
    
    def get_order_status(self, order_id: str) -> str:
        """Digital orders are instant - always completed or failed"""
        return 'completed'
    
    def get_shipping_info(self, order_id: str) -> Dict[str, Any]:
        """No shipping for digital products"""
        return {
            'type': 'digital_delivery',
            'method': 'email',
            'status': 'delivered',
            'tracking': None
        }
    
    def get_production_cost(self, product: Product) -> float:
        """Digital products have minimal cost - just storage and bandwidth"""
        
        file_size_mb = product.metadata.get('file_size', 0) / (1024 * 1024)
        
        storage_cost_per_gb_month = 0.023
        bandwidth_cost_per_gb = 0.09
        estimated_downloads_per_month = 10
        
        storage_cost = (file_size_mb / 1024) * storage_cost_per_gb_month
        bandwidth_cost = (file_size_mb / 1024) * bandwidth_cost_per_gb * estimated_downloads_per_month
        
        platform_fee = 0.30
        
        total_cost = storage_cost + bandwidth_cost + platform_fee
        
        return round(total_cost, 2)
    
    def validate_delivery(self, token: str) -> Optional[Dict[str, Any]]:
        """Validate a download token and return download info"""
        return self.delivery_manager.validate_download_token(token)
    
    def get_download_stats(self, product_id: str) -> Dict[str, Any]:
        """Get download statistics for a product"""
        
        if product_id not in self.products:
            return {}
        
        product = self.products[product_id]
        
        return {
            'product_id': product_id,
            'title': product['title'],
            'total_downloads': product['download_count'],
            'created_at': product['created_at'],
            'file_type': product['file_type']
        }
    
    def _load_products(self):
        """Load digital products from storage"""
        products_file = 'digital_products.json'
        if os.path.exists(products_file):
            import json
            with open(products_file, 'r') as f:
                self.products = json.load(f)
    
    def _save_products(self):
        """Save digital products to storage"""
        products_file = 'digital_products.json'
        import json
        with open(products_file, 'w') as f:
            json.dump(self.products, f, indent=2)