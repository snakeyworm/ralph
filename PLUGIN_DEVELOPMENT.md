# Plugin Development Guide

## Architecture Overview

The system uses a plugin-based architecture with three types of plugins:
1. **Marketplace Plugins** - Connect to selling platforms
2. **Fulfillment Plugins** - Handle product creation and order fulfillment
3. **File Processor Plugins** - Process different file types

## Creating a New Marketplace Plugin

1. Create a new file in `plugins/marketplaces/`
2. Inherit from `MarketplacePlugin` base class
3. Implement all required methods

```python
from core.base import MarketplacePlugin, Product, Order, ListingResult

class MyMarketplacePlugin(MarketplacePlugin):
    @property
    def name(self) -> str:
        return 'my_marketplace'
    
    @property
    def requires_oauth(self) -> bool:
        return True
    
    def authenticate(self, credentials: Dict[str, str]) -> bool:
        # Implement authentication logic
        pass
    
    def create_listing(self, product: Product) -> ListingResult:
        # Create product listing
        pass
    
    def handle_webhook(self, data: Dict[str, Any]) -> Optional[Order]:
        # Parse webhook data into Order
        pass
```

## Creating a New Fulfillment Plugin

1. Create a new file in `plugins/fulfillment/`
2. Inherit from `FulfillmentPlugin` base class
3. Implement fulfillment service integration

```python
from core.base import FulfillmentPlugin, Product, Order

class MyFulfillmentPlugin(FulfillmentPlugin):
    @property
    def name(self) -> str:
        return 'my_fulfillment'
    
    def upload_asset(self, file_path: str, metadata: Dict[str, Any]) -> str:
        # Upload file to fulfillment service
        pass
    
    def place_order(self, order: Order) -> Dict[str, Any]:
        # Send order to fulfillment service
        pass
```

## Creating a New File Processor Plugin

1. Create a new file in `plugins/processors/`
2. Inherit from `FileProcessorPlugin` base class
3. Define supported file extensions

```python
from core.base import FileProcessorPlugin

class MyProcessorPlugin(FileProcessorPlugin):
    @property
    def supported_extensions(self) -> List[str]:
        return ['.xyz', '.abc']
    
    def validate(self, file_path: str) -> bool:
        # Validate file meets requirements
        pass
    
    def process(self, file_path: str, options: Dict[str, Any]) -> str:
        # Process file and return output path
        pass
```

## Plugin Discovery

Plugins are automatically discovered when placed in the correct directories:
- `plugins/marketplaces/` - Marketplace integrations
- `plugins/fulfillment/` - Fulfillment services
- `plugins/processors/` - File processors

The system loads all plugins on startup using the `PluginLoader` class.

## Configuration

Update `pipeline_config.json` to configure plugin behavior:

```json
{
  "active_marketplaces": ["etsy", "my_marketplace"],
  "active_fulfillment": ["gelato", "my_fulfillment"],
  "marketplace_settings": {
    "my_marketplace": {
      "enabled": true,
      "custom_setting": "value"
    }
  }
}
```

## Testing Your Plugin

```bash
# Test plugin loading
python new_main.py --mode process --file test.jpg

# Check loaded plugins
curl http://localhost:8000/api/plugins

# Test webhook handling
curl -X POST http://localhost:8000/webhook/my_marketplace \
  -H "Content-Type: application/json" \
  -d '{"order_id": "123"}'
```

## Example: Adding Shopify Support

```python
# plugins/marketplaces/shopify.py
from core.base import MarketplacePlugin, Product, Order, ListingResult
import shopify

class ShopifyPlugin(MarketplacePlugin):
    def __init__(self):
        self.shop_url = os.getenv('SHOPIFY_SHOP_URL')
        self.api_key = os.getenv('SHOPIFY_API_KEY')
        self.password = os.getenv('SHOPIFY_PASSWORD')
        
        shopify.ShopifyResource.set_site(
            f"https://{self.api_key}:{self.password}@{self.shop_url}/admin/api/2023-10"
        )
    
    @property
    def name(self) -> str:
        return 'shopify'
    
    @property
    def requires_oauth(self) -> bool:
        return False
    
    def create_listing(self, product: Product) -> ListingResult:
        shopify_product = shopify.Product()
        shopify_product.title = product.title
        shopify_product.body_html = product.description
        shopify_product.tags = ','.join(product.tags)
        
        if shopify_product.save():
            return ListingResult(
                success=True,
                marketplace=self.name,
                product_id=str(shopify_product.id),
                listing_url=f"https://{self.shop_url}/products/{shopify_product.handle}",
                error=None
            )
        
        return ListingResult(
            success=False,
            marketplace=self.name,
            product_id=None,
            listing_url=None,
            error="Failed to create product"
        )
```

The plugin will be automatically loaded and available for use!