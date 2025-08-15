from abc import ABC, abstractmethod
from typing import Dict, Any, List, Optional
from dataclasses import dataclass

@dataclass
class Product:
    title: str
    description: str
    price: float
    tags: List[str]
    metadata: Dict[str, Any]
    source_file: str
    variants: List[Dict[str, Any]]
    product_type: str = 'physical'  # 'physical', 'digital', 'book', 'hybrid'
    delivery_method: str = 'shipped'  # 'shipped', 'download', 'both'
    digital_file_path: Optional[str] = None
    isbn: Optional[str] = None

@dataclass
class Order:
    order_id: str
    marketplace: str
    product_id: str
    quantity: int
    customer_info: Dict[str, Any]
    shipping_address: Dict[str, Any]
    total_amount: float
    metadata: Dict[str, Any]

@dataclass
class ListingResult:
    success: bool
    marketplace: str
    product_id: Optional[str]
    listing_url: Optional[str]
    error: Optional[str]

class MarketplacePlugin(ABC):
    @property
    @abstractmethod
    def name(self) -> str:
        pass
    
    @property
    @abstractmethod
    def requires_oauth(self) -> bool:
        pass
    
    @abstractmethod
    def authenticate(self, credentials: Dict[str, str]) -> bool:
        pass
    
    @abstractmethod
    def create_listing(self, product: Product) -> ListingResult:
        pass
    
    @abstractmethod
    def update_listing(self, product_id: str, product: Product) -> bool:
        pass
    
    @abstractmethod
    def delete_listing(self, product_id: str) -> bool:
        pass
    
    @abstractmethod
    def get_orders(self) -> List[Order]:
        pass
    
    @abstractmethod
    def handle_webhook(self, data: Dict[str, Any]) -> Optional[Order]:
        pass

class FulfillmentPlugin(ABC):
    @property
    @abstractmethod
    def name(self) -> str:
        pass
    
    @abstractmethod
    def upload_asset(self, file_path: str, metadata: Dict[str, Any]) -> str:
        pass
    
    @abstractmethod
    def create_product(self, asset_id: str, product: Product) -> str:
        pass
    
    @abstractmethod
    def place_order(self, order: Order) -> Dict[str, Any]:
        pass
    
    @abstractmethod
    def get_order_status(self, order_id: str) -> str:
        pass
    
    @abstractmethod
    def get_shipping_info(self, order_id: str) -> Dict[str, Any]:
        pass
    
    @abstractmethod
    def get_production_cost(self, product: Product) -> float:
        pass

class FileProcessorPlugin(ABC):
    @property
    @abstractmethod
    def supported_extensions(self) -> List[str]:
        pass
    
    @abstractmethod
    def validate(self, file_path: str) -> bool:
        pass
    
    @abstractmethod
    def extract_metadata(self, file_path: str) -> Dict[str, Any]:
        pass
    
    @abstractmethod
    def process(self, file_path: str, options: Dict[str, Any]) -> str:
        pass
    
    @abstractmethod
    def generate_preview(self, file_path: str, size: tuple) -> str:
        pass