#!/usr/bin/env python3

import sys
import os

def test_imports():
    """Test all critical imports"""
    print("Testing imports...")
    errors = []
    
    try:
        from core.base import Product, Order, ListingResult
        print("✓ Core base classes")
    except Exception as e:
        errors.append(f"Core base: {e}")
    
    try:
        from core.plugin_loader import plugin_loader
        print("✓ Plugin loader")
    except Exception as e:
        errors.append(f"Plugin loader: {e}")
    
    try:
        from core.pipeline import Pipeline
        print("✓ Pipeline")
    except Exception as e:
        errors.append(f"Pipeline: {e}")
    
    try:
        from core.digital_delivery import DigitalDeliveryManager
        print("✓ Digital delivery")
    except Exception as e:
        errors.append(f"Digital delivery: {e}")
    
    try:
        from models import Image, ProductListing, Order as DBOrder, SessionLocal
        print("✓ Database models")
    except Exception as e:
        errors.append(f"Database models: {e}")
    
    return errors

def test_plugin_loading():
    """Test plugin discovery and loading"""
    print("\nTesting plugin loading...")
    errors = []
    
    try:
        from core.plugin_loader import plugin_loader
        plugin_loader.load_all()
        
        marketplaces = plugin_loader.list_marketplaces()
        print(f"✓ Found {len(marketplaces)} marketplace plugins: {marketplaces}")
        
        fulfillment = plugin_loader.list_fulfillment_services()
        print(f"✓ Found {len(fulfillment)} fulfillment plugins: {fulfillment}")
        
        processors = plugin_loader.list_supported_files()
        print(f"✓ Found {len(processors)} file processors: {processors[:5]}...")
        
    except Exception as e:
        errors.append(f"Plugin loading: {e}")
    
    return errors

def test_product_creation():
    """Test product dataclass creation"""
    print("\nTesting product creation...")
    errors = []
    
    try:
        from core.base import Product
        
        # Test physical product
        physical = Product(
            title="Test Canvas",
            description="Test description",
            price=99.99,
            tags=["art", "canvas"],
            metadata={},
            source_file="test.jpg",
            variants=[],
            product_type="physical",
            delivery_method="shipped"
        )
        print(f"✓ Physical product: {physical.title}")
        
        # Test digital product
        digital = Product(
            title="Digital Art",
            description="Digital download",
            price=25.00,
            tags=["digital"],
            metadata={},
            source_file="art.png",
            variants=[],
            product_type="digital",
            delivery_method="download",
            digital_file_path="digital/art.png"
        )
        print(f"✓ Digital product: {digital.title}")
        
        # Test book product
        book = Product(
            title="My Book",
            description="A great book",
            price=19.99,
            tags=["book"],
            metadata={"page_count": 200},
            source_file="book.pdf",
            variants=[],
            product_type="book",
            delivery_method="shipped",
            isbn="978-0-123456-78-9"
        )
        print(f"✓ Book product: {book.title} (ISBN: {book.isbn})")
        
    except Exception as e:
        errors.append(f"Product creation: {e}")
    
    return errors

def test_pipeline_config():
    """Test pipeline configuration loading"""
    print("\nTesting pipeline configuration...")
    errors = []
    
    try:
        import json
        
        if os.path.exists('pipeline_config.json'):
            with open('pipeline_config.json', 'r') as f:
                config = json.load(f)
            
            if 'marketplace_capabilities' in config:
                print("✓ Marketplace capabilities loaded")
            else:
                errors.append("Missing marketplace_capabilities in config")
            
            if 'digital_storage' in config:
                print("✓ Digital storage config loaded")
            else:
                errors.append("Missing digital_storage in config")
            
            if 'book_settings' in config:
                print("✓ Book settings loaded")
            else:
                errors.append("Missing book_settings in config")
        else:
            errors.append("pipeline_config.json not found")
    
    except Exception as e:
        errors.append(f"Config loading: {e}")
    
    return errors

def main():
    print("=== System Test Suite ===\n")
    
    all_errors = []
    
    # Run all tests
    all_errors.extend(test_imports())
    all_errors.extend(test_plugin_loading())
    all_errors.extend(test_product_creation())
    all_errors.extend(test_pipeline_config())
    
    # Summary
    print("\n=== Test Summary ===")
    if all_errors:
        print(f"\n❌ {len(all_errors)} errors found:\n")
        for error in all_errors:
            print(f"  - {error}")
        sys.exit(1)
    else:
        print("\n✅ All tests passed!")
        sys.exit(0)

if __name__ == "__main__":
    main()