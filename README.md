# Canvas Art Seller

Automated Python pipeline for selling canvas art across multiple marketplaces.

## Pipeline Flow

1. **Watch** `/images` for new JPG/PNG files
2. **Match** with metadata JSON files
3. **Validate** 4000px minimum resolution
4. **Upload** to Gelato API for printing
5. **List** on marketplaces (Etsy, eBay, Facebook, Square, WooCommerce)
6. **Process** orders via webhooks → Gelato print → Ship

## Setup

1. Copy environment variables:
```bash
cp .env.example .env
```

2. Install dependencies:
```bash
pip install -r requirements.txt
```

3. Start Redis server:
```bash
redis-server
```

4. Configure your API keys in `.env`

## Usage

### Start all components:
```bash
python main.py
```

### Start specific components:
```bash
python main.py --component watcher    # File watcher only
python main.py --component webhook    # Webhook server only
python main.py --component worker     # Celery worker only
python main.py --component beat       # Celery scheduler only
```

### Generate profit report:
```bash
python main.py --component report
```

## Directory Structure

- `/images` - Upload your art files here
- `/metadata` - JSON files with title, tags, price, sizes
- `/processed` - Completed files moved here
- `/logs` - Application logs and reports

## Metadata Format

Create a JSON file for each image in `/metadata/`:

```json
{
  "title": "Abstract Sunset",
  "tags": ["abstract", "sunset", "colorful"],
  "price": 89.99,
  "sizes": [[16, 20], [24, 36], [30, 40]]
}
```

## API Setup Required

1. **Gelato** - Print-on-demand service
2. **Etsy** - OAuth app for marketplace listing
3. **eBay** - Developer account and REST API
4. **Facebook** - Business app for catalog API
5. **Square** - Application for catalog management
6. **WooCommerce** - REST API credentials

## Features

- Automatic image processing queue
- Multi-marketplace listing
- Webhook order processing
- Profit tracking and reporting
- Inventory synchronization
- Size variants (16x20, 24x36, 30x40)

## Webhook Endpoints

- `/webhook/etsy` - Etsy order notifications
- `/webhook/ebay` - eBay order notifications  
- `/webhook/facebook` - Facebook order notifications
- `/webhook/square` - Square order notifications
- `/webhook/woocommerce` - WooCommerce order notifications