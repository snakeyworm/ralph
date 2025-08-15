# API Requirements List

## Required APIs and Services

### 1. **Gelato API** (Print-on-Demand)
- **Purpose**: Upload artwork, create products, fulfill orders
- **Required Credentials**:
  - `GELATO_API_KEY`: API key for authentication
  - `GELATO_API_URL`: Base URL (default: https://api.gelato.com/v1)
- **Sign Up**: https://www.gelato.com/api
- **Documentation**: https://apidocs.gelato.com/

### 2. **Etsy API**
- **Purpose**: List products on Etsy marketplace
- **Required Credentials**:
  - `ETSY_CLIENT_ID`: OAuth 2.0 client ID
  - `ETSY_CLIENT_SECRET`: OAuth 2.0 client secret
  - `ETSY_REDIRECT_URI`: OAuth callback URL
- **Sign Up**: https://www.etsy.com/developers/
- **Documentation**: https://developers.etsy.com/documentation/

### 3. **eBay API**
- **Purpose**: List products on eBay marketplace
- **Required Credentials**:
  - `EBAY_CLIENT_ID`: Application ID
  - `EBAY_CLIENT_SECRET`: Certificate ID
  - `EBAY_REDIRECT_URI`: OAuth callback URL
- **Sign Up**: https://developer.ebay.com/
- **Documentation**: https://developer.ebay.com/api-docs/

### 4. **Facebook Commerce API**
- **Purpose**: List products on Facebook Shop/Marketplace
- **Required Credentials**:
  - `FACEBOOK_APP_ID`: Facebook App ID
  - `FACEBOOK_APP_SECRET`: Facebook App Secret
- **Sign Up**: https://developers.facebook.com/
- **Documentation**: https://developers.facebook.com/docs/commerce-platform/

### 5. **Square API**
- **Purpose**: List products in Square catalog
- **Required Credentials**:
  - `SQUARE_APPLICATION_ID`: Application ID
  - `SQUARE_ACCESS_TOKEN`: Personal access token or OAuth token
- **Sign Up**: https://developer.squareup.com/
- **Documentation**: https://developer.squareup.com/docs/

### 6. **WooCommerce REST API**
- **Purpose**: List products on WooCommerce store
- **Required Credentials**:
  - `WOOCOMMERCE_URL`: Your WooCommerce store URL
  - `WOOCOMMERCE_CONSUMER_KEY`: REST API consumer key
  - `WOOCOMMERCE_CONSUMER_SECRET`: REST API consumer secret
- **Setup**: Generated from WooCommerce > Settings > Advanced > REST API
- **Documentation**: https://woocommerce.github.io/woocommerce-rest-api-docs/

### 7. **Redis** (Local Service)
- **Purpose**: Message broker for Celery task queue
- **Required**: Redis server running locally
- **Installation**: `sudo apt-get install redis-server` or `brew install redis`
- **Default URL**: redis://localhost:6379/0

## Setup Order

1. Install Redis locally
2. Create Gelato account and get API credentials
3. Set up marketplace developer accounts (Etsy, eBay, Facebook, Square)
4. Configure WooCommerce store (if applicable)
5. Copy `.env.example` to `.env` and fill in all credentials

## OAuth Callback URLs

For OAuth-based APIs, you'll need to register these callback URLs:
- Etsy: `http://localhost:8000/auth/etsy/callback`
- eBay: `http://localhost:8000/auth/ebay/callback`

## Webhook URLs to Register

Register these webhook endpoints with each marketplace:
- Etsy: `https://yourdomain.com/webhook/etsy`
- eBay: `https://yourdomain.com/webhook/ebay`
- Facebook: `https://yourdomain.com/webhook/facebook`
- Square: `https://yourdomain.com/webhook/square`
- WooCommerce: `https://yourdomain.com/webhook/woocommerce`