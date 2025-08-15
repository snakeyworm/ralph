from typing import Dict, Any, List
from core.base import FileProcessorPlugin
from PIL import Image
import os
import hashlib

class ImageProcessor(FileProcessorPlugin):
    @property
    def supported_extensions(self) -> List[str]:
        return ['.jpg', '.jpeg', '.png', '.gif', '.bmp', '.tiff', '.webp']
    
    def validate(self, file_path: str) -> bool:
        try:
            with Image.open(file_path) as img:
                width, height = img.size
                min_size = int(os.getenv('MIN_IMAGE_SIZE', '2000'))
                
                if min(width, height) < min_size:
                    return False
                
                if img.mode not in ['RGB', 'RGBA']:
                    return False
                
                return True
        except:
            return False
    
    def extract_metadata(self, file_path: str) -> Dict[str, Any]:
        with Image.open(file_path) as img:
            metadata = {
                'width': img.width,
                'height': img.height,
                'mode': img.mode,
                'format': img.format,
                'dpi': img.info.get('dpi', (72, 72)),
                'file_size': os.path.getsize(file_path),
                'hash': self._calculate_hash(file_path)
            }
            
            if hasattr(img, '_getexif') and img._getexif():
                exif = img._getexif()
                metadata['exif'] = {k: v for k, v in exif.items() if k < 1000}
            
            return metadata
    
    def process(self, file_path: str, options: Dict[str, Any]) -> str:
        output_dir = options.get('output_dir', 'processed')
        os.makedirs(output_dir, exist_ok=True)
        
        with Image.open(file_path) as img:
            if options.get('resize'):
                size = options['resize']
                img = img.resize(size, Image.Resampling.LANCZOS)
            
            if options.get('convert_rgb') and img.mode != 'RGB':
                img = img.convert('RGB')
            
            if options.get('optimize'):
                quality = options.get('quality', 95)
            else:
                quality = 100
            
            filename = os.path.basename(file_path)
            output_path = os.path.join(output_dir, filename)
            
            img.save(output_path, quality=quality, optimize=options.get('optimize', False))
            
            return output_path
    
    def generate_preview(self, file_path: str, size: tuple) -> str:
        preview_dir = 'previews'
        os.makedirs(preview_dir, exist_ok=True)
        
        with Image.open(file_path) as img:
            img.thumbnail(size, Image.Resampling.LANCZOS)
            
            filename = os.path.basename(file_path)
            name, ext = os.path.splitext(filename)
            preview_path = os.path.join(preview_dir, f"{name}_preview{ext}")
            
            img.save(preview_path, quality=85, optimize=True)
            
            return preview_path
    
    def _calculate_hash(self, file_path: str) -> str:
        hash_md5 = hashlib.md5()
        with open(file_path, "rb") as f:
            for chunk in iter(lambda: f.read(4096), b""):
                hash_md5.update(chunk)
        return hash_md5.hexdigest()