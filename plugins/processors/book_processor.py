from typing import Dict, Any, List
from core.base import FileProcessorPlugin
import os
import hashlib
import zipfile
import json
try:
    import ebooklib
    from ebooklib import epub
    HAS_EBOOKLIB = True
except ImportError:
    HAS_EBOOKLIB = False
    ebooklib = None
    epub = None

try:
    import PyPDF2
    HAS_PYPDF2 = True
except ImportError:
    HAS_PYPDF2 = False
    PyPDF2 = None

try:
    from docx import Document
    HAS_DOCX = True
except ImportError:
    HAS_DOCX = False
    Document = None
import logging

logger = logging.getLogger(__name__)

class BookProcessor(FileProcessorPlugin):
    @property
    def supported_extensions(self) -> List[str]:
        return ['.epub', '.mobi', '.azw3', '.pdf', '.docx', '.txt', '.rtf']
    
    def validate(self, file_path: str) -> bool:
        try:
            ext = os.path.splitext(file_path)[1].lower()
            file_size = os.path.getsize(file_path)
            
            if file_size == 0:
                return False
            
            max_size = int(os.getenv('MAX_BOOK_SIZE_MB', '100')) * 1024 * 1024
            if file_size > max_size:
                logger.warning(f"Book file too large: {file_size} bytes")
                return False
            
            if ext == '.epub':
                return self._validate_epub(file_path)
            elif ext == '.pdf':
                return self._validate_pdf(file_path)
            elif ext == '.docx':
                return self._validate_docx(file_path)
            elif ext in ['.txt', '.rtf']:
                return True
            elif ext in ['.mobi', '.azw3']:
                return os.path.getsize(file_path) > 100
            
            return False
            
        except Exception as e:
            logger.error(f"Validation error for {file_path}: {str(e)}")
            return False
    
    def _validate_epub(self, file_path: str) -> bool:
        if not HAS_EBOOKLIB:
            return False
        try:
            book = epub.read_epub(file_path)
            return book is not None and len(list(book.get_items())) > 0
        except:
            return False
    
    def _validate_pdf(self, file_path: str) -> bool:
        if not HAS_PYPDF2:
            return os.path.getsize(file_path) > 1000
        try:
            with open(file_path, 'rb') as file:
                pdf = PyPDF2.PdfReader(file)
                return len(pdf.pages) > 0
        except:
            return False
    
    def _validate_docx(self, file_path: str) -> bool:
        if not HAS_DOCX:
            return False
        try:
            doc = Document(file_path)
            return len(doc.paragraphs) > 0
        except:
            return False
    
    def extract_metadata(self, file_path: str) -> Dict[str, Any]:
        ext = os.path.splitext(file_path)[1].lower()
        metadata = {
            'file_size': os.path.getsize(file_path),
            'format': ext[1:],
            'hash': self._calculate_hash(file_path)
        }
        
        try:
            if ext == '.epub':
                metadata.update(self._extract_epub_metadata(file_path))
            elif ext == '.pdf':
                metadata.update(self._extract_pdf_metadata(file_path))
            elif ext == '.docx':
                metadata.update(self._extract_docx_metadata(file_path))
            elif ext == '.txt':
                metadata.update(self._extract_txt_metadata(file_path))
            
            metadata['estimated_pages'] = self._estimate_pages(metadata.get('word_count', 0))
            
        except Exception as e:
            logger.error(f"Metadata extraction error: {str(e)}")
        
        return metadata
    
    def _extract_epub_metadata(self, file_path: str) -> Dict[str, Any]:
        book = epub.read_epub(file_path)
        metadata = {}
        
        metadata['title'] = book.get_metadata('DC', 'title')[0][0] if book.get_metadata('DC', 'title') else ''
        metadata['author'] = book.get_metadata('DC', 'creator')[0][0] if book.get_metadata('DC', 'creator') else ''
        metadata['language'] = book.get_metadata('DC', 'language')[0][0] if book.get_metadata('DC', 'language') else 'en'
        metadata['publisher'] = book.get_metadata('DC', 'publisher')[0][0] if book.get_metadata('DC', 'publisher') else ''
        
        identifiers = book.get_metadata('DC', 'identifier')
        for identifier in identifiers:
            if 'isbn' in str(identifier).lower():
                metadata['isbn'] = identifier[0]
                break
        
        word_count = 0
        for item in book.get_items():
            if item.get_type() == ebooklib.ITEM_DOCUMENT:
                content = item.get_content().decode('utf-8', errors='ignore')
                from bs4 import BeautifulSoup
                soup = BeautifulSoup(content, 'html.parser')
                text = soup.get_text()
                word_count += len(text.split())
        
        metadata['word_count'] = word_count
        metadata['chapter_count'] = len([item for item in book.get_items() 
                                        if item.get_type() == ebooklib.ITEM_DOCUMENT])
        
        return metadata
    
    def _extract_pdf_metadata(self, file_path: str) -> Dict[str, Any]:
        metadata = {}
        
        with open(file_path, 'rb') as file:
            pdf = PyPDF2.PdfReader(file)
            metadata['page_count'] = len(pdf.pages)
            
            if pdf.metadata:
                metadata['title'] = pdf.metadata.get('/Title', '')
                metadata['author'] = pdf.metadata.get('/Author', '')
                metadata['subject'] = pdf.metadata.get('/Subject', '')
                metadata['creator'] = pdf.metadata.get('/Creator', '')
            
            text_content = ''
            for page_num in range(min(10, len(pdf.pages))):
                page = pdf.pages[page_num]
                text_content += page.extract_text()
            
            metadata['word_count'] = len(text_content.split())
            metadata['estimated_total_words'] = metadata['word_count'] * len(pdf.pages) // min(10, len(pdf.pages))
        
        return metadata
    
    def _extract_docx_metadata(self, file_path: str) -> Dict[str, Any]:
        metadata = {}
        doc = Document(file_path)
        
        core_props = doc.core_properties
        metadata['title'] = core_props.title or ''
        metadata['author'] = core_props.author or ''
        metadata['subject'] = core_props.subject or ''
        metadata['created'] = core_props.created.isoformat() if core_props.created else ''
        
        text_content = '\n'.join([para.text for para in doc.paragraphs])
        metadata['word_count'] = len(text_content.split())
        metadata['paragraph_count'] = len(doc.paragraphs)
        
        return metadata
    
    def _extract_txt_metadata(self, file_path: str) -> Dict[str, Any]:
        metadata = {}
        
        with open(file_path, 'r', encoding='utf-8', errors='ignore') as file:
            content = file.read()
            metadata['word_count'] = len(content.split())
            metadata['character_count'] = len(content)
            metadata['line_count'] = content.count('\n')
        
        return metadata
    
    def process(self, file_path: str, options: Dict[str, Any]) -> str:
        output_dir = options.get('output_dir', 'processed')
        os.makedirs(output_dir, exist_ok=True)
        
        ext = os.path.splitext(file_path)[1].lower()
        filename = os.path.basename(file_path)
        
        if options.get('convert_to_epub') and ext != '.epub':
            return self._convert_to_epub(file_path, output_dir, options)
        
        if options.get('convert_to_pdf') and ext != '.pdf':
            return self._convert_to_pdf(file_path, output_dir, options)
        
        output_path = os.path.join(output_dir, filename)
        import shutil
        shutil.copy2(file_path, output_path)
        
        return output_path
    
    def generate_preview(self, file_path: str, size: tuple) -> str:
        preview_dir = 'previews'
        os.makedirs(preview_dir, exist_ok=True)
        
        filename = os.path.basename(file_path)
        name, _ = os.path.splitext(filename)
        preview_path = os.path.join(preview_dir, f"{name}_preview.txt")
        
        ext = os.path.splitext(file_path)[1].lower()
        preview_text = ""
        
        try:
            if ext == '.epub':
                book = epub.read_epub(file_path)
                for item in book.get_items():
                    if item.get_type() == ebooklib.ITEM_DOCUMENT:
                        content = item.get_content().decode('utf-8', errors='ignore')
                        from bs4 import BeautifulSoup
                        soup = BeautifulSoup(content, 'html.parser')
                        preview_text = soup.get_text()[:5000]
                        break
            
            elif ext == '.pdf':
                with open(file_path, 'rb') as file:
                    pdf = PyPDF2.PdfReader(file)
                    if len(pdf.pages) > 0:
                        preview_text = pdf.pages[0].extract_text()[:5000]
            
            elif ext == '.docx':
                doc = Document(file_path)
                preview_text = '\n'.join([para.text for para in doc.paragraphs[:10]])[:5000]
            
            elif ext in ['.txt', '.rtf']:
                with open(file_path, 'r', encoding='utf-8', errors='ignore') as file:
                    preview_text = file.read(5000)
            
            else:
                preview_text = f"Preview not available for {ext} files"
            
        except Exception as e:
            preview_text = f"Error generating preview: {str(e)}"
        
        with open(preview_path, 'w', encoding='utf-8') as f:
            f.write(preview_text)
        
        return preview_path
    
    def _convert_to_epub(self, file_path: str, output_dir: str, options: Dict[str, Any]) -> str:
        logger.info(f"EPUB conversion requested for {file_path}")
        filename = os.path.basename(file_path)
        name, _ = os.path.splitext(filename)
        output_path = os.path.join(output_dir, f"{name}.epub")
        
        import shutil
        shutil.copy2(file_path, output_path)
        return output_path
    
    def _convert_to_pdf(self, file_path: str, output_dir: str, options: Dict[str, Any]) -> str:
        logger.info(f"PDF conversion requested for {file_path}")
        filename = os.path.basename(file_path)
        name, _ = os.path.splitext(filename)
        output_path = os.path.join(output_dir, f"{name}.pdf")
        
        import shutil
        shutil.copy2(file_path, output_path)
        return output_path
    
    def _estimate_pages(self, word_count: int) -> int:
        words_per_page = 250
        return max(1, word_count // words_per_page)
    
    def _calculate_hash(self, file_path: str) -> str:
        hash_md5 = hashlib.md5()
        with open(file_path, "rb") as f:
            for chunk in iter(lambda: f.read(4096), b""):
                hash_md5.update(chunk)
        return hash_md5.hexdigest()