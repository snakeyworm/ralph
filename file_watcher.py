import os
import json
import time
from watchdog.observers import Observer
from watchdog.events import FileSystemEventHandler
from PIL import Image as PILImage
from config import Config
from models import Image, SessionLocal
import logging

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

class ImageHandler(FileSystemEventHandler):
    def __init__(self):
        self.db = SessionLocal()
    
    def on_created(self, event):
        if event.is_directory:
            return
        
        file_path = event.src_path
        filename = os.path.basename(file_path)
        
        if not any(filename.lower().endswith(ext) for ext in Config.SUPPORTED_FORMATS):
            return
        
        logger.info(f"New image detected: {filename}")
        self.process_image(file_path, filename)
    
    def process_image(self, file_path, filename):
        try:
            metadata_path = os.path.join('metadata', f"{os.path.splitext(filename)[0]}.json")
            
            if not os.path.exists(metadata_path):
                logger.warning(f"Metadata not found for {filename}")
                return
            
            with open(metadata_path, 'r') as f:
                metadata = json.load(f)
            
            if not self.validate_metadata(metadata):
                logger.error(f"Invalid metadata for {filename}")
                return
            
            with PILImage.open(file_path) as img:
                width, height = img.size
                
                if min(width, height) < Config.MIN_IMAGE_SIZE:
                    logger.error(f"Image {filename} below minimum size requirement")
                    return
            
            existing = self.db.query(Image).filter_by(filename=filename).first()
            if existing:
                logger.info(f"Image {filename} already exists in database")
                return
            
            image_record = Image(
                filename=filename,
                title=metadata['title'],
                tags=metadata.get('tags', []),
                price=metadata['price'],
                sizes=metadata.get('sizes', Config.CANVAS_SIZES),
                width=width,
                height=height,
                status='validated'
            )
            
            self.db.add(image_record)
            self.db.commit()
            
            logger.info(f"Image {filename} processed and added to queue")
            
        except Exception as e:
            logger.error(f"Error processing {filename}: {str(e)}")
            self.db.rollback()
    
    def validate_metadata(self, metadata):
        required_fields = ['title', 'price']
        return all(field in metadata for field in required_fields)

def start_watcher():
    event_handler = ImageHandler()
    observer = Observer()
    observer.schedule(event_handler, 'images', recursive=False)
    observer.start()
    
    logger.info("File watcher started. Monitoring images/ directory...")
    
    try:
        while True:
            time.sleep(1)
    except KeyboardInterrupt:
        observer.stop()
        logger.info("File watcher stopped")
    
    observer.join()

if __name__ == "__main__":
    start_watcher()