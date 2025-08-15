from celery import Celery
from config import Config
from models import Image, ProductListing, SessionLocal
from gelato_api import GelatoAPI
from marketplace_apis import EtsyAPI, EbayAPI, FacebookAPI, SquareAPI, WooCommerceAPI
import os
import shutil
import logging

logger = logging.getLogger(__name__)

app = Celery('canvas_seller', broker=Config.REDIS_URL)

gelato = GelatoAPI()
etsy = EtsyAPI()
ebay = EbayAPI()
facebook = FacebookAPI()
square = SquareAPI()
woocommerce = WooCommerceAPI()

@app.task
def process_image_batch():
    db = SessionLocal()
    
    try:
        pending_images = db.query(Image).filter_by(status='validated').limit(10).all()
        
        for image in pending_images:
            process_single_image.delay(image.id)
        
        logger.info(f"Queued {len(pending_images)} images for processing")
        
    except Exception as e:
        logger.error(f"Batch processing error: {str(e)}")
    finally:
        db.close()

@app.task
def process_single_image(image_id):
    db = SessionLocal()
    
    try:
        image = db.query(Image).filter_by(id=image_id).first()
        if not image:
            return
        
        image.status = 'processing'
        db.commit()
        
        image_path = os.path.join('images', image.filename)
        
        artwork = gelato.upload_artwork(image_path, image.title)
        if not artwork:
            image.status = 'gelato_failed'
            db.commit()
            return
        
        artwork_id = artwork.get('id')
        
        for size in image.sizes:
            width, height = size
            
            product = gelato.create_product(artwork_id, image.title, (width, height))
            if not product:
                continue
            
            product_id = product.get('id')
            
            create_marketplace_listings.delay(image_id, product_id, f"{width}x{height}")
        
        processed_path = os.path.join('processed', image.filename)
        shutil.move(image_path, processed_path)
        
        image.status = 'completed'
        db.commit()
        
        logger.info(f"Successfully processed image: {image.filename}")
        
    except Exception as e:
        logger.error(f"Error processing image {image_id}: {str(e)}")
        if image:
            image.status = 'failed'
            db.commit()
    finally:
        db.close()

@app.task
def create_marketplace_listings(image_id, gelato_product_id, size):
    db = SessionLocal()
    
    try:
        image = db.query(Image).filter_by(id=image_id).first()
        if not image:
            return
        
        marketplaces = [
            ('etsy', create_etsy_listing),
            ('ebay', create_ebay_listing),
            ('facebook', create_facebook_listing),
            ('square', create_square_listing),
            ('woocommerce', create_woocommerce_listing)
        ]
        
        for marketplace_name, create_func in marketplaces:
            try:
                listing_data = create_func(image, size)
                if listing_data:
                    listing = ProductListing(
                        image_id=image_id,
                        marketplace=marketplace_name,
                        product_id=listing_data.get('product_id', gelato_product_id),
                        listing_url=listing_data.get('url'),
                        size=size,
                        status='active'
                    )
                    db.add(listing)
            except Exception as e:
                logger.error(f"Failed to create {marketplace_name} listing: {str(e)}")
        
        db.commit()
        
    except Exception as e:
        logger.error(f"Error creating listings for image {image_id}: {str(e)}")
    finally:
        db.close()

def create_etsy_listing(image, size):
    listing_data = {
        'title': f"{image.title} - {size} Canvas Print",
        'description': f"High-quality canvas print of {image.title}. Size: {size} inches.",
        'price': image.price,
        'who_made': 'i_did',
        'when_made': '2020_2023',
        'taxonomy_id': 1,
        'shipping_template_id': 1,
        'materials': ['canvas', 'ink'],
        'tags': image.tags[:13] if image.tags else ['art', 'canvas', 'print']
    }
    
    try:
        result = etsy.create_listing(None, None, listing_data)
        if result:
            return {'url': result.get('url', ''), 'product_id': result.get('listing_id')}
    except Exception as e:
        logger.error(f"Etsy listing creation failed: {str(e)}")
    
    return None

def create_ebay_listing(image, size):
    listing_data = {
        'product': {
            'title': f"{image.title} - {size} Canvas Print",
            'description': f"High-quality canvas print. Size: {size} inches.",
            'aspects': {
                'Brand': ['Custom'],
                'Type': ['Canvas Print'],
                'Size': [size]
            }
        },
        'condition': 'NEW',
        'availability': {
            'shipToLocationAvailability': {
                'quantity': 100
            }
        }
    }
    
    try:
        result = ebay.create_listing(None, listing_data)
        if result:
            return {'url': result.get('itemUrl', ''), 'product_id': result.get('sku')}
    except Exception as e:
        logger.error(f"eBay listing creation failed: {str(e)}")
    
    return None

def create_facebook_listing(image, size):
    product_data = {
        'name': f"{image.title} - {size} Canvas Print",
        'description': f"High-quality canvas print. Size: {size} inches.",
        'price': int(image.price * 100),
        'currency': 'USD',
        'availability': 'in stock',
        'condition': 'new',
        'brand': 'Custom Art'
    }
    
    return {'url': 'facebook_listing_url'}

def create_square_listing(image, size):
    item_data = {
        'object': {
            'type': 'ITEM',
            'id': f"#{image.id}_{size}",
            'item_data': {
                'name': f"{image.title} - {size} Canvas Print",
                'description': f"High-quality canvas print. Size: {size} inches.",
                'variations': [
                    {
                        'type': 'ITEM_VARIATION',
                        'item_variation_data': {
                            'item_id': f"#{image.id}_{size}",
                            'name': size,
                            'pricing_type': 'FIXED_PRICING',
                            'price_money': {
                                'amount': int(image.price * 100),
                                'currency': 'USD'
                            }
                        }
                    }
                ]
            }
        }
    }
    
    return {'url': 'square_listing_url'}

def create_woocommerce_listing(image, size):
    product_data = {
        'name': f"{image.title} - {size} Canvas Print",
        'type': 'simple',
        'regular_price': str(image.price),
        'description': f"High-quality canvas print of {image.title}. Size: {size} inches.",
        'short_description': f"Canvas print - {size} inches",
        'categories': [{'id': 1}],
        'tags': [{'name': tag} for tag in (image.tags or [])]
    }
    
    return {'url': 'woocommerce_listing_url'}

@app.task
def sync_inventory():
    db = SessionLocal()
    
    try:
        active_listings = db.query(ProductListing).filter_by(status='active').all()
        
        for listing in active_listings:
            logger.info(f"Syncing inventory for {listing.marketplace} listing {listing.id}")
        
    except Exception as e:
        logger.error(f"Inventory sync error: {str(e)}")
    finally:
        db.close()

@app.task
def update_profit_tracking():
    db = SessionLocal()
    
    try:
        from datetime import datetime, timedelta
        from models import Order
        
        recent_orders = db.query(Order).filter(
            Order.created_at >= datetime.utcnow() - timedelta(days=30)
        ).all()
        
        total_profit = sum(order.profit or 0 for order in recent_orders)
        total_orders = len(recent_orders)
        
        logger.info(f"30-day summary: {total_orders} orders, ${total_profit:.2f} profit")
        
    except Exception as e:
        logger.error(f"Profit tracking error: {str(e)}")
    finally:
        db.close()

app.conf.beat_schedule = {
    'process-images': {
        'task': 'task_queue.process_image_batch',
        'schedule': 60.0,
    },
    'sync-inventory': {
        'task': 'task_queue.sync_inventory',
        'schedule': 3600.0,
    },
    'update-profits': {
        'task': 'task_queue.update_profit_tracking',
        'schedule': 86400.0,
    },
}