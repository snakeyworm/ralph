import os

try:
    from dotenv import load_dotenv
    load_dotenv()
except ImportError:
    pass

class Config:
    GELATO_API_KEY = os.getenv('GELATO_API_KEY')
    GELATO_API_URL = os.getenv('GELATO_API_URL', 'https://api.gelato.com/v1')
    
    ETSY_CLIENT_ID = os.getenv('ETSY_CLIENT_ID')
    ETSY_CLIENT_SECRET = os.getenv('ETSY_CLIENT_SECRET')
    ETSY_REDIRECT_URI = os.getenv('ETSY_REDIRECT_URI')
    
    EBAY_CLIENT_ID = os.getenv('EBAY_CLIENT_ID')
    EBAY_CLIENT_SECRET = os.getenv('EBAY_CLIENT_SECRET')
    EBAY_REDIRECT_URI = os.getenv('EBAY_REDIRECT_URI')
    
    FACEBOOK_APP_ID = os.getenv('FACEBOOK_APP_ID')
    FACEBOOK_APP_SECRET = os.getenv('FACEBOOK_APP_SECRET')
    
    SQUARE_APPLICATION_ID = os.getenv('SQUARE_APPLICATION_ID')
    SQUARE_ACCESS_TOKEN = os.getenv('SQUARE_ACCESS_TOKEN')
    
    WOOCOMMERCE_URL = os.getenv('WOOCOMMERCE_URL')
    WOOCOMMERCE_CONSUMER_KEY = os.getenv('WOOCOMMERCE_CONSUMER_KEY')
    WOOCOMMERCE_CONSUMER_SECRET = os.getenv('WOOCOMMERCE_CONSUMER_SECRET')
    
    DATABASE_URL = os.getenv('DATABASE_URL', 'sqlite:///canvas_seller.db')
    REDIS_URL = os.getenv('REDIS_URL', 'redis://localhost:6379/0')
    
    CANVAS_SIZES = [(16, 20), (24, 36), (30, 40)]
    MIN_IMAGE_SIZE = 4000
    SUPPORTED_FORMATS = ['.jpg', '.jpeg', '.png']