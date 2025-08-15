from typing import Dict, Any, List
from core.base import FileProcessorPlugin
import os
import hashlib

try:
    import PyPDF2
    HAS_PYPDF2 = True
except ImportError:
    HAS_PYPDF2 = False
    PyPDF2 = None

from PIL import Image

try:
    import fitz
    HAS_FITZ = True
except ImportError:
    HAS_FITZ = False
    fitz = None

class DocumentProcessor(FileProcessorPlugin):
    @property
    def supported_extensions(self) -> List[str]:
        return ['.pdf', '.eps', '.ai', '.svg']
    
    def validate(self, file_path: str) -> bool:
        try:
            ext = os.path.splitext(file_path)[1].lower()
            
            if ext == '.pdf':
                if not HAS_PYPDF2:
                    return os.path.getsize(file_path) > 1000
                with open(file_path, 'rb') as file:
                    pdf = PyPDF2.PdfReader(file)
                    return len(pdf.pages) > 0
            
            elif ext in ['.eps', '.ai']:
                with open(file_path, 'rb') as file:
                    header = file.read(4)
                    return header.startswith(b'%!PS')
            
            elif ext == '.svg':
                with open(file_path, 'r') as file:
                    content = file.read(1000)
                    return '<svg' in content.lower()
            
            return False
        except:
            return False
    
    def extract_metadata(self, file_path: str) -> Dict[str, Any]:
        ext = os.path.splitext(file_path)[1].lower()
        metadata = {
            'file_size': os.path.getsize(file_path),
            'hash': self._calculate_hash(file_path),
            'format': ext[1:]
        }
        
        if ext == '.pdf':
            with open(file_path, 'rb') as file:
                pdf = PyPDF2.PdfReader(file)
                metadata['pages'] = len(pdf.pages)
                
                if pdf.metadata:
                    metadata['title'] = pdf.metadata.get('/Title', '')
                    metadata['author'] = pdf.metadata.get('/Author', '')
                    metadata['subject'] = pdf.metadata.get('/Subject', '')
                
                page = pdf.pages[0]
                mediabox = page.mediabox
                metadata['width'] = float(mediabox.width)
                metadata['height'] = float(mediabox.height)
        
        elif ext == '.svg':
            with open(file_path, 'r') as file:
                content = file.read()
                
                import re
                width_match = re.search(r'width="([^"]+)"', content)
                height_match = re.search(r'height="([^"]+)"', content)
                
                if width_match:
                    metadata['width'] = width_match.group(1)
                if height_match:
                    metadata['height'] = height_match.group(1)
        
        return metadata
    
    def process(self, file_path: str, options: Dict[str, Any]) -> str:
        output_dir = options.get('output_dir', 'processed')
        os.makedirs(output_dir, exist_ok=True)
        
        ext = os.path.splitext(file_path)[1].lower()
        
        if options.get('convert_to_image'):
            return self._convert_to_image(file_path, output_dir, options)
        
        filename = os.path.basename(file_path)
        output_path = os.path.join(output_dir, filename)
        
        if ext == '.pdf' and options.get('compress'):
            return self._compress_pdf(file_path, output_path)
        
        import shutil
        shutil.copy2(file_path, output_path)
        return output_path
    
    def generate_preview(self, file_path: str, size: tuple) -> str:
        preview_dir = 'previews'
        os.makedirs(preview_dir, exist_ok=True)
        
        ext = os.path.splitext(file_path)[1].lower()
        filename = os.path.basename(file_path)
        name, _ = os.path.splitext(filename)
        preview_path = os.path.join(preview_dir, f"{name}_preview.jpg")
        
        if ext == '.pdf':
            doc = fitz.open(file_path)
            page = doc[0]
            
            mat = fitz.Matrix(2, 2)
            pix = page.get_pixmap(matrix=mat)
            
            img = Image.frombytes("RGB", [pix.width, pix.height], pix.samples)
            img.thumbnail(size, Image.Resampling.LANCZOS)
            img.save(preview_path, quality=85)
            
            doc.close()
        
        elif ext == '.svg':
            import cairosvg
            cairosvg.svg2png(url=file_path, write_to=preview_path, 
                           output_width=size[0], output_height=size[1])
        
        return preview_path
    
    def _convert_to_image(self, file_path: str, output_dir: str, options: Dict[str, Any]) -> str:
        ext = os.path.splitext(file_path)[1].lower()
        filename = os.path.basename(file_path)
        name, _ = os.path.splitext(filename)
        
        dpi = options.get('dpi', 300)
        output_format = options.get('image_format', 'png')
        output_path = os.path.join(output_dir, f"{name}.{output_format}")
        
        if ext == '.pdf':
            doc = fitz.open(file_path)
            page = doc[0]
            
            zoom = dpi / 72
            mat = fitz.Matrix(zoom, zoom)
            pix = page.get_pixmap(matrix=mat)
            
            pix.save(output_path)
            doc.close()
        
        elif ext == '.svg':
            import cairosvg
            cairosvg.svg2png(url=file_path, write_to=output_path, dpi=dpi)
        
        return output_path
    
    def _compress_pdf(self, input_path: str, output_path: str) -> str:
        with open(input_path, 'rb') as file:
            reader = PyPDF2.PdfReader(file)
            writer = PyPDF2.PdfWriter()
            
            for page in reader.pages:
                page.compress_content_streams()
                writer.add_page(page)
            
            with open(output_path, 'wb') as output_file:
                writer.write(output_file)
        
        return output_path
    
    def _calculate_hash(self, file_path: str) -> str:
        hash_md5 = hashlib.md5()
        with open(file_path, "rb") as f:
            for chunk in iter(lambda: f.read(4096), b""):
                hash_md5.update(chunk)
        return hash_md5.hexdigest()