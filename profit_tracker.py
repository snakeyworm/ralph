from models import Order, ProductListing, Image, SessionLocal
from datetime import datetime, timedelta
import json
import logging

logger = logging.getLogger(__name__)

class ProfitTracker:
    def __init__(self):
        self.db = SessionLocal()
    
    def get_profit_summary(self, days=30):
        start_date = datetime.utcnow() - timedelta(days=days)
        
        orders = self.db.query(Order).filter(
            Order.created_at >= start_date,
            Order.status.in_(['completed', 'shipped'])
        ).all()
        
        total_revenue = sum(order.total_amount or 0 for order in orders)
        total_profit = sum(order.profit or 0 for order in orders)
        total_orders = len(orders)
        
        marketplace_breakdown = {}
        for order in orders:
            if order.marketplace not in marketplace_breakdown:
                marketplace_breakdown[order.marketplace] = {
                    'orders': 0,
                    'revenue': 0,
                    'profit': 0
                }
            
            marketplace_breakdown[order.marketplace]['orders'] += 1
            marketplace_breakdown[order.marketplace]['revenue'] += order.total_amount or 0
            marketplace_breakdown[order.marketplace]['profit'] += order.profit or 0
        
        return {
            'period_days': days,
            'total_orders': total_orders,
            'total_revenue': total_revenue,
            'total_profit': total_profit,
            'profit_margin': (total_profit / total_revenue * 100) if total_revenue > 0 else 0,
            'marketplace_breakdown': marketplace_breakdown
        }
    
    def get_top_performing_images(self, limit=10):
        from sqlalchemy import func
        
        results = self.db.query(
            Image.id,
            Image.title,
            Image.filename,
            func.count(Order.id).label('order_count'),
            func.sum(Order.total_amount).label('total_revenue'),
            func.sum(Order.profit).label('total_profit')
        ).join(
            ProductListing, Image.id == ProductListing.image_id
        ).join(
            Order, ProductListing.id == Order.product_listing_id
        ).group_by(
            Image.id
        ).order_by(
            func.sum(Order.profit).desc()
        ).limit(limit).all()
        
        return [
            {
                'image_id': r.id,
                'title': r.title,
                'filename': r.filename,
                'order_count': r.order_count,
                'total_revenue': float(r.total_revenue or 0),
                'total_profit': float(r.total_profit or 0)
            }
            for r in results
        ]
    
    def get_inventory_status(self):
        from sqlalchemy import func
        
        inventory_data = self.db.query(
            ProductListing.marketplace,
            ProductListing.size,
            func.count(ProductListing.id).label('listing_count'),
            ProductListing.status
        ).group_by(
            ProductListing.marketplace,
            ProductListing.size,
            ProductListing.status
        ).all()
        
        inventory_summary = {}
        for item in inventory_data:
            marketplace = item.marketplace
            if marketplace not in inventory_summary:
                inventory_summary[marketplace] = {}
            
            size = item.size
            if size not in inventory_summary[marketplace]:
                inventory_summary[marketplace][size] = {}
            
            inventory_summary[marketplace][size][item.status] = item.listing_count
        
        return inventory_summary
    
    def calculate_roi_by_size(self):
        from sqlalchemy import func
        
        size_performance = self.db.query(
            ProductListing.size,
            func.count(Order.id).label('order_count'),
            func.sum(Order.total_amount).label('revenue'),
            func.sum(Order.profit).label('profit'),
            func.avg(Order.profit).label('avg_profit')
        ).join(
            Order, ProductListing.id == Order.product_listing_id
        ).group_by(
            ProductListing.size
        ).all()
        
        return [
            {
                'size': r.size,
                'order_count': r.order_count,
                'total_revenue': float(r.revenue or 0),
                'total_profit': float(r.profit or 0),
                'average_profit': float(r.avg_profit or 0)
            }
            for r in size_performance
        ]
    
    def export_profit_report(self, days=30):
        report_data = {
            'generated_at': datetime.utcnow().isoformat(),
            'summary': self.get_profit_summary(days),
            'top_images': self.get_top_performing_images(),
            'inventory_status': self.get_inventory_status(),
            'size_performance': self.calculate_roi_by_size()
        }
        
        filename = f"profit_report_{datetime.utcnow().strftime('%Y%m%d_%H%M%S')}.json"
        filepath = f"logs/{filename}"
        
        with open(filepath, 'w') as f:
            json.dump(report_data, f, indent=2, default=str)
        
        logger.info(f"Profit report exported to {filepath}")
        return filepath
    
    def close(self):
        self.db.close()

def generate_daily_report():
    tracker = ProfitTracker()
    try:
        report_path = tracker.export_profit_report(1)
        summary = tracker.get_profit_summary(1)
        
        logger.info(f"Daily Report Generated:")
        logger.info(f"Orders: {summary['total_orders']}")
        logger.info(f"Revenue: ${summary['total_revenue']:.2f}")
        logger.info(f"Profit: ${summary['total_profit']:.2f}")
        logger.info(f"Margin: {summary['profit_margin']:.1f}%")
        
        return report_path
    finally:
        tracker.close()

if __name__ == "__main__":
    generate_daily_report()