from flask import Flask, request, jsonify
import json
from datetime import datetime
from models import Order, ProductListing, SessionLocal
from gelato_api import GelatoAPI
import logging

logger = logging.getLogger(__name__)

app = Flask(__name__)
gelato = GelatoAPI()

@app.route('/webhook/etsy', methods=['POST'])
def handle_etsy_webhook():
    try:
        data = request.json
        
        if data.get('event_type') == 'order_paid':
            order_data = data.get('data', {})
            process_order('etsy', order_data)
        
        return jsonify({'status': 'success'}), 200
    except Exception as e:
        logger.error(f"Etsy webhook error: {str(e)}")
        return jsonify({'error': str(e)}), 500

@app.route('/webhook/ebay', methods=['POST'])
def handle_ebay_webhook():
    try:
        data = request.json
        
        if data.get('eventType') == 'ORDER.PAID':
            order_data = data.get('notification', {})
            process_order('ebay', order_data)
        
        return jsonify({'status': 'success'}), 200
    except Exception as e:
        logger.error(f"eBay webhook error: {str(e)}")
        return jsonify({'error': str(e)}), 500

@app.route('/webhook/facebook', methods=['POST'])
def handle_facebook_webhook():
    try:
        data = request.json
        
        if data.get('object') == 'page':
            for entry in data.get('entry', []):
                for change in entry.get('changes', []):
                    if change.get('field') == 'orders':
                        order_data = change.get('value')
                        process_order('facebook', order_data)
        
        return jsonify({'status': 'success'}), 200
    except Exception as e:
        logger.error(f"Facebook webhook error: {str(e)}")
        return jsonify({'error': str(e)}), 500

@app.route('/webhook/square', methods=['POST'])
def handle_square_webhook():
    try:
        data = request.json
        
        if data.get('type') == 'order.created':
            order_data = data.get('data', {}).get('object', {})
            process_order('square', order_data)
        
        return jsonify({'status': 'success'}), 200
    except Exception as e:
        logger.error(f"Square webhook error: {str(e)}")
        return jsonify({'error': str(e)}), 500

@app.route('/webhook/woocommerce', methods=['POST'])
def handle_woocommerce_webhook():
    try:
        data = request.json
        
        if data.get('status') == 'processing':
            process_order('woocommerce', data)
        
        return jsonify({'status': 'success'}), 200
    except Exception as e:
        logger.error(f"WooCommerce webhook error: {str(e)}")
        return jsonify({'error': str(e)}), 500

def process_order(marketplace, order_data):
    db = SessionLocal()
    
    try:
        order_id = extract_order_id(marketplace, order_data)
        product_listing_id = extract_product_listing_id(marketplace, order_data)
        customer_info = extract_customer_info(marketplace, order_data)
        shipping_address = extract_shipping_address(marketplace, order_data)
        total_amount = extract_total_amount(marketplace, order_data)
        
        listing = db.query(ProductListing).filter_by(id=product_listing_id).first()
        if not listing:
            logger.error(f"Product listing not found: {product_listing_id}")
            return
        
        gelato_order = gelato.create_order(
            product_id=listing.product_id,
            quantity=1,
            shipping_address=shipping_address,
            customer_info=customer_info
        )
        
        if not gelato_order:
            logger.error("Failed to create Gelato order")
            return
        
        order = Order(
            marketplace=marketplace,
            order_id=order_id,
            product_listing_id=product_listing_id,
            gelato_order_id=gelato_order.get('id'),
            customer_email=customer_info.get('email'),
            shipping_address=shipping_address,
            total_amount=total_amount,
            profit=calculate_profit(total_amount, listing.size),
            status='gelato_ordered'
        )
        
        db.add(order)
        db.commit()
        
        logger.info(f"Order processed: {marketplace} order {order_id}")
        
    except Exception as e:
        logger.error(f"Error processing order: {str(e)}")
        db.rollback()
    finally:
        db.close()

def extract_order_id(marketplace, data):
    mappings = {
        'etsy': lambda d: d.get('receipt_id'),
        'ebay': lambda d: d.get('orderId'),
        'facebook': lambda d: d.get('id'),
        'square': lambda d: d.get('id'),
        'woocommerce': lambda d: d.get('id')
    }
    return mappings.get(marketplace, lambda d: None)(data)

def extract_product_listing_id(marketplace, data):
    db = SessionLocal()
    try:
        if marketplace == 'etsy':
            listing_id = data.get('listing_id')
        elif marketplace == 'ebay':
            listing_id = data.get('legacyOrderId')
        elif marketplace == 'facebook':
            listing_id = data.get('product_id')
        elif marketplace == 'square':
            listing_id = data.get('line_items', [{}])[0].get('catalog_object_id')
        elif marketplace == 'woocommerce':
            listing_id = str(data.get('line_items', [{}])[0].get('product_id'))
        else:
            return None
        
        listing = db.query(ProductListing).filter_by(
            marketplace=marketplace,
            product_id=str(listing_id)
        ).first()
        
        return listing.id if listing else None
    finally:
        db.close()

def extract_customer_info(marketplace, data):
    mappings = {
        'etsy': lambda d: {
            'email': d.get('buyer_email'),
            'name': d.get('name')
        },
        'ebay': lambda d: {
            'email': d.get('buyer', {}).get('email'),
            'name': d.get('buyer', {}).get('username')
        },
        'facebook': lambda d: {
            'email': d.get('buyer_info', {}).get('email'),
            'name': d.get('buyer_info', {}).get('name')
        },
        'square': lambda d: {
            'email': d.get('fulfillments', [{}])[0].get('recipient', {}).get('email_address'),
            'name': d.get('fulfillments', [{}])[0].get('recipient', {}).get('display_name')
        },
        'woocommerce': lambda d: {
            'email': d.get('billing', {}).get('email'),
            'name': f"{d.get('billing', {}).get('first_name')} {d.get('billing', {}).get('last_name')}"
        }
    }
    return mappings.get(marketplace, lambda d: {})(data)

def extract_shipping_address(marketplace, data):
    mappings = {
        'etsy': lambda d: {
            'line1': d.get('first_line'),
            'line2': d.get('second_line'),
            'city': d.get('city'),
            'state': d.get('state'),
            'zip': d.get('zip'),
            'country': d.get('country_iso')
        },
        'ebay': lambda d: d.get('fulfillmentStartInstructions', [{}])[0].get('shippingStep', {}).get('shipTo', {}),
        'facebook': lambda d: d.get('shipping_address', {}),
        'square': lambda d: d.get('fulfillments', [{}])[0].get('shipment_details', {}).get('recipient', {}).get('address', {}),
        'woocommerce': lambda d: {
            'line1': d.get('shipping', {}).get('address_1'),
            'line2': d.get('shipping', {}).get('address_2'),
            'city': d.get('shipping', {}).get('city'),
            'state': d.get('shipping', {}).get('state'),
            'zip': d.get('shipping', {}).get('postcode'),
            'country': d.get('shipping', {}).get('country')
        }
    }
    return mappings.get(marketplace, lambda d: {})(data)

def extract_total_amount(marketplace, data):
    mappings = {
        'etsy': lambda d: float(d.get('grandtotal', 0)),
        'ebay': lambda d: float(d.get('pricingSummary', {}).get('total', {}).get('value', 0)),
        'facebook': lambda d: float(d.get('total', {}).get('amount', 0)),
        'square': lambda d: float(d.get('total_money', {}).get('amount', 0)) / 100,
        'woocommerce': lambda d: float(d.get('total', 0))
    }
    return mappings.get(marketplace, lambda d: 0.0)(data)

def calculate_profit(total_amount, size):
    base_costs = {
        '16x20': 25.0,
        '24x36': 45.0,
        '30x40': 65.0
    }
    cost = base_costs.get(size, 30.0)
    return total_amount - cost

if __name__ == '__main__':
    app.run(debug=True, port=8000)