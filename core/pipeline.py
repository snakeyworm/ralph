import os
import json
from typing import Dict, Any, List, Optional
from core.plugin_loader import plugin_loader
from core.base import Product, Order, ListingResult
from core.digital_delivery import DigitalDeliveryManager
from models import Image, ProductListing, Order as DBOrder, SessionLocal
from datetime import datetime
import logging

logger = logging.getLogger(__name__)

class Pipeline:
    def __init__(self):
        plugin_loader.load_all()
        self.db = SessionLocal()
        self.config = self._load_config()
    
    def _load_config(self) -> Dict[str, Any]:
        config_path = 'pipeline_config.json'
        if os.path.exists(config_path):
            with open(config_path, 'r') as f:
                return json.load(f)
        
        return {
            'active_marketplaces': plugin_loader.list_marketplaces(),
            'active_fulfillment': plugin_loader.list_fulfillment_services(),
            'default_fulfillment': 'gelato',
            'auto_process': True,
            'batch_size': 10
        }
    
    def process_file(self, file_path: str, metadata_path: Optional[str] = None):
        ext = os.path.splitext(file_path)[1].lower()
        processor = plugin_loader.get_processor(ext)
        
        if not processor:
            logger.error(f"No processor found for {ext} files")
            return False
        
        if not processor.validate(file_path):
            logger.error(f"File validation failed: {file_path}")
            return False
        
        file_metadata = processor.extract_metadata(file_path)
        
        product_metadata = {}
        if metadata_path and os.path.exists(metadata_path):
            with open(metadata_path, 'r') as f:
                product_metadata = json.load(f)
        
        product = Product(
            title=product_metadata.get('title', 'Untitled'),
            description=product_metadata.get('description', ''),
            price=product_metadata.get('price', 0),
            tags=product_metadata.get('tags', []),
            metadata={**file_metadata, **product_metadata},
            source_file=file_path,
            variants=self._generate_variants(product_metadata),
            product_type=product_metadata.get('product_type', 'physical'),
            delivery_method=product_metadata.get('delivery_method', 'shipped'),
            digital_file_path=product_metadata.get('digital_file_path'),
            isbn=product_metadata.get('isbn')
        )
        
        # Route based on product type
        if product.product_type == 'digital':
            return self._process_digital_product(product, file_path)
        elif product.product_type == 'book':
            fulfillment_service = product_metadata.get('fulfillment', 'lulu')
            if product_metadata.get('use_kdp'):
                fulfillment_service = 'kdp_queue'
            return self._process_book_product(product, file_path, fulfillment_service)
        
        # Physical product processing
        fulfillment_service = product_metadata.get('fulfillment', self.config['default_fulfillment'])
        fulfillment = plugin_loader.get_fulfillment(fulfillment_service)
        
        if not fulfillment:
            logger.error(f"Fulfillment service not found: {fulfillment_service}")
            return False
        
        try:
            asset_id = fulfillment.upload_asset(file_path, product.metadata)
            
            for variant in product.variants:
                variant_product = Product(
                    title=f"{product.title} - {variant['name']}",
                    description=product.description,
                    price=variant.get('price', product.price),
                    tags=product.tags,
                    metadata={**product.metadata, **variant},
                    source_file=product.source_file,
                    variants=[],
                    product_type=product.product_type,
                    delivery_method=product.delivery_method,
                    digital_file_path=product.digital_file_path,
                    isbn=product.isbn
                )
                
                product_id = fulfillment.create_product(asset_id, variant_product)
                
                self._create_marketplace_listings(variant_product, product_id, fulfillment_service)
            
            processed_path = os.path.join('processed', os.path.basename(file_path))
            import shutil
            shutil.move(file_path, processed_path)
            
            logger.info(f"Successfully processed: {file_path}")
            return True
            
        except Exception as e:
            logger.error(f"Processing failed: {str(e)}")
            return False
    
    def _generate_variants(self, metadata: Dict[str, Any]) -> List[Dict[str, Any]]:
        variants = []
        
        if 'sizes' in metadata:
            for size in metadata['sizes']:
                if isinstance(size, list) and len(size) == 2:
                    variants.append({
                        'name': f"{size[0]}x{size[1]}",
                        'size': f"{size[0]}x{size[1]}",
                        'width': size[0],
                        'height': size[1]
                    })
                elif isinstance(size, dict):
                    variants.append(size)
        
        if 'variants' in metadata:
            variants.extend(metadata['variants'])
        
        if not variants:
            variants.append({'name': 'Standard', 'size': 'standard'})
        
        return variants
    
    def _create_marketplace_listings(self, product: Product, fulfillment_product_id: str, 
                                    fulfillment_service: str):
        marketplaces = self._get_compatible_marketplaces(product)
        
        for marketplace_name in marketplaces:
            marketplace = plugin_loader.get_marketplace(marketplace_name)
            
            if not marketplace:
                logger.warning(f"Marketplace not found: {marketplace_name}")
                continue
            
            try:
                result = marketplace.create_listing(product)
                
                if result.success:
                    listing = ProductListing(
                        image_id=0,
                        marketplace=marketplace_name,
                        product_id=result.product_id or fulfillment_product_id,
                        listing_url=result.listing_url,
                        size=product.metadata.get('size', 'standard'),
                        status='active'
                    )
                    self.db.add(listing)
                    self.db.commit()
                    
                    logger.info(f"Created {marketplace_name} listing: {result.product_id}")
                else:
                    logger.error(f"Failed to create {marketplace_name} listing: {result.error}")
                    
            except Exception as e:
                logger.error(f"Error creating {marketplace_name} listing: {str(e)}")
    
    def handle_order(self, marketplace_name: str, webhook_data: Dict[str, Any]):
        marketplace = plugin_loader.get_marketplace(marketplace_name)
        
        if not marketplace:
            logger.error(f"Marketplace not found: {marketplace_name}")
            return False
        
        order = marketplace.handle_webhook(webhook_data)
        
        if not order:
            logger.warning("No order extracted from webhook data")
            return False
        
        listing = self.db.query(ProductListing).filter_by(
            marketplace=marketplace_name,
            product_id=order.product_id
        ).first()
        
        if not listing:
            logger.error(f"Product listing not found: {order.product_id}")
            return False
        
        fulfillment_service = self.config['default_fulfillment']
        fulfillment = plugin_loader.get_fulfillment(fulfillment_service)
        
        if not fulfillment:
            logger.error(f"Fulfillment service not found: {fulfillment_service}")
            return False
        
        try:
            fulfillment_order = fulfillment.place_order(order)
            
            db_order = DBOrder(
                marketplace=marketplace_name,
                order_id=order.order_id,
                product_listing_id=listing.id,
                gelato_order_id=fulfillment_order.get('id'),
                customer_email=order.customer_info.get('email'),
                shipping_address=order.shipping_address,
                total_amount=order.total_amount,
                profit=self._calculate_profit(order, fulfillment),
                status='fulfillment_ordered'
            )
            
            self.db.add(db_order)
            self.db.commit()
            
            logger.info(f"Order processed: {marketplace_name} order {order.order_id}")
            return True
            
        except Exception as e:
            logger.error(f"Failed to process order: {str(e)}")
            return False
    
    def _calculate_profit(self, order: Order, fulfillment) -> float:
        try:
            mock_product = Product(
                title="",
                description="",
                price=order.total_amount,
                tags=[],
                metadata=order.metadata,
                source_file="",
                variants=[],
                product_type='physical',
                delivery_method='shipped'
            )
            
            cost = fulfillment.get_production_cost(mock_product)
            return order.total_amount - cost
        except:
            return 0.0
    
    def _process_digital_product(self, product: Product, file_path: str) -> bool:
        """Process digital products with instant delivery"""
        try:
            delivery_manager = DigitalDeliveryManager()
            digital_key = delivery_manager.upload_file(file_path, product.metadata.get('product_id'))
            
            product.digital_file_path = digital_key
            product.metadata['digital_file_key'] = digital_key
            
            fulfillment = plugin_loader.get_fulfillment('digital_delivery')
            if not fulfillment:
                logger.error("Digital delivery plugin not found")
                return False
            
            asset_id = fulfillment.upload_asset(file_path, product.metadata)
            product_id = fulfillment.create_product(asset_id, product)
            
            self._create_marketplace_listings(product, product_id, 'digital_delivery')
            
            processed_path = os.path.join('processed', os.path.basename(file_path))
            os.makedirs('processed', exist_ok=True)
            import shutil
            shutil.copy2(file_path, processed_path)
            
            logger.info(f"Successfully processed digital product: {file_path}")
            return True
            
        except Exception as e:
            logger.error(f"Failed to process digital product: {str(e)}")
            return False
    
    def _process_book_product(self, product: Product, file_path: str, fulfillment_service: str) -> bool:
        """Process book products with print-on-demand or KDP queue"""
        try:
            fulfillment = plugin_loader.get_fulfillment(fulfillment_service)
            if not fulfillment:
                logger.error(f"Book fulfillment service not found: {fulfillment_service}")
                return False
            
            asset_id = fulfillment.upload_asset(file_path, product.metadata)
            
            book_variants = self._generate_book_variants(product.metadata)
            
            for variant in book_variants:
                variant_product = Product(
                    title=f"{product.title} - {variant['format']}",
                    description=product.description,
                    price=variant.get('price', product.price),
                    tags=product.tags,
                    metadata={**product.metadata, **variant},
                    source_file=product.source_file,
                    variants=[],
                    product_type='book' if variant['format'] != 'ebook' else 'digital',
                    delivery_method='shipped' if variant['format'] != 'ebook' else 'download',
                    digital_file_path=product.digital_file_path,
                    isbn=product.isbn if variant['format'] != 'ebook' else None
                )
                
                product_id = fulfillment.create_product(asset_id, variant_product)
                self._create_marketplace_listings(variant_product, product_id, fulfillment_service)
            
            processed_path = os.path.join('processed', os.path.basename(file_path))
            os.makedirs('processed', exist_ok=True)
            import shutil
            shutil.copy2(file_path, processed_path)
            
            logger.info(f"Successfully processed book: {file_path}")
            return True
            
        except Exception as e:
            logger.error(f"Failed to process book: {str(e)}")
            return False
    
    def _generate_book_variants(self, metadata: Dict[str, Any]) -> List[Dict[str, Any]]:
        """Generate book format variants (paperback, hardcover, ebook)"""
        variants = []
        
        if metadata.get('formats'):
            for format_type in metadata['formats']:
                if format_type == 'paperback':
                    variants.append({
                        'format': 'paperback',
                        'price': metadata.get('paperback_price', 14.99),
                        'trim_size': metadata.get('trim_size', '6x9'),
                        'page_count': metadata.get('page_count', 200)
                    })
                elif format_type == 'hardcover':
                    variants.append({
                        'format': 'hardcover',
                        'price': metadata.get('hardcover_price', 24.99),
                        'trim_size': metadata.get('trim_size', '6x9'),
                        'page_count': metadata.get('page_count', 200)
                    })
                elif format_type == 'ebook':
                    variants.append({
                        'format': 'ebook',
                        'price': metadata.get('ebook_price', 9.99),
                        'file_format': metadata.get('ebook_format', 'epub')
                    })
        else:
            variants.append({
                'format': 'paperback',
                'price': metadata.get('price', 14.99)
            })
        
        return variants
    
    def _get_compatible_marketplaces(self, product: Product) -> List[str]:
        """Filter marketplaces based on product type compatibility"""
        # Books ONLY go to StreetLib and Amazon
        if product.product_type == 'book':
            return ['streetlib', 'amazon']
        
        product_marketplaces = product.metadata.get('marketplaces', self.config['active_marketplaces'])
        compatible = []
        
        capability_matrix = self.config.get('marketplace_capabilities', {})
        
        for marketplace in product_marketplaces:
            caps = capability_matrix.get(marketplace, {})
            
            if product.product_type == 'digital' and caps.get('supports_digital', False):
                compatible.append(marketplace)
            elif product.product_type == 'physical' and caps.get('supports_physical', True):
                compatible.append(marketplace)
        
        if not compatible:
            compatible = product_marketplaces
        
        return compatible
    
    def close(self):
        self.db.close()