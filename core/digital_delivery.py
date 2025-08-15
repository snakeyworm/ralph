import os
import hashlib
import secrets
import json
from datetime import datetime, timedelta
from typing import Dict, Any, Optional
try:
    import boto3
    from botocore.exceptions import ClientError
    HAS_BOTO3 = True
except ImportError:
    HAS_BOTO3 = False
    ClientError = Exception
import logging

logger = logging.getLogger(__name__)

class DigitalDeliveryManager:
    def __init__(self):
        self.storage_backend = os.getenv('DIGITAL_STORAGE_BACKEND', 'local')
        self.bucket_name = os.getenv('DIGITAL_STORAGE_BUCKET', 'digital-products')
        self.cdn_url = os.getenv('DIGITAL_CDN_URL', '')
        self.download_expiry_hours = int(os.getenv('DIGITAL_DOWNLOAD_EXPIRY_HOURS', '24'))
        
        if HAS_BOTO3:
            if self.storage_backend == 's3':
                self.s3_client = boto3.client(
                    's3',
                    aws_access_key_id=os.getenv('AWS_ACCESS_KEY_ID'),
                    aws_secret_access_key=os.getenv('AWS_SECRET_ACCESS_KEY'),
                    region_name=os.getenv('AWS_REGION', 'us-east-1')
                )
            elif self.storage_backend == 'r2':
                self.s3_client = boto3.client(
                    's3',
                    endpoint_url=os.getenv('R2_ENDPOINT_URL'),
                    aws_access_key_id=os.getenv('R2_ACCESS_KEY_ID'),
                    aws_secret_access_key=os.getenv('R2_SECRET_ACCESS_KEY'),
                    region_name='auto'
                )
        else:
            if self.storage_backend in ['s3', 'r2']:
                logger.warning("boto3 not installed, falling back to local storage")
                self.storage_backend = 'local'
        
        self.download_tokens = {}
        self._load_tokens()
    
    def upload_file(self, file_path: str, product_id: str = None) -> str:
        if not os.path.exists(file_path):
            raise FileNotFoundError(f"File not found: {file_path}")
        
        file_hash = self._calculate_file_hash(file_path)
        filename = os.path.basename(file_path)
        
        if not product_id:
            product_id = f"{file_hash[:8]}_{secrets.token_urlsafe(8)}"
        
        if self.storage_backend in ['s3', 'r2']:
            return self._upload_to_s3(file_path, product_id, filename)
        else:
            return self._upload_to_local(file_path, product_id, filename)
    
    def _upload_to_s3(self, file_path: str, product_id: str, filename: str) -> str:
        key = f"products/{product_id}/{filename}"
        
        try:
            with open(file_path, 'rb') as file:
                self.s3_client.put_object(
                    Bucket=self.bucket_name,
                    Key=key,
                    Body=file,
                    ContentType=self._get_content_type(filename),
                    Metadata={
                        'product_id': product_id,
                        'original_filename': filename,
                        'upload_date': datetime.utcnow().isoformat()
                    }
                )
            
            logger.info(f"Uploaded {filename} to {self.storage_backend}: {key}")
            return key
            
        except ClientError as e:
            logger.error(f"Failed to upload to {self.storage_backend}: {str(e)}")
            raise
    
    def _upload_to_local(self, file_path: str, product_id: str, filename: str) -> str:
        local_dir = os.path.join('digital_storage', 'products', product_id)
        os.makedirs(local_dir, exist_ok=True)
        
        destination = os.path.join(local_dir, filename)
        import shutil
        shutil.copy2(file_path, destination)
        
        logger.info(f"Copied {filename} to local storage: {destination}")
        return destination
    
    def generate_download_link(self, file_key: str, customer_email: str, 
                             order_id: str = None) -> Dict[str, Any]:
        token = secrets.token_urlsafe(32)
        expiry = datetime.utcnow() + timedelta(hours=self.download_expiry_hours)
        
        download_data = {
            'token': token,
            'file_key': file_key,
            'customer_email': customer_email,
            'order_id': order_id,
            'created_at': datetime.utcnow().isoformat(),
            'expires_at': expiry.isoformat(),
            'download_count': 0,
            'max_downloads': 5
        }
        
        self.download_tokens[token] = download_data
        self._save_tokens()
        
        if self.storage_backend in ['s3', 'r2']:
            download_url = self._generate_s3_signed_url(file_key, expiry)
        else:
            download_url = f"/download/{token}"
        
        return {
            'download_url': download_url,
            'token': token,
            'expires_at': expiry.isoformat(),
            'max_downloads': download_data['max_downloads']
        }
    
    def _generate_s3_signed_url(self, file_key: str, expiry: datetime) -> str:
        expiry_seconds = int((expiry - datetime.utcnow()).total_seconds())
        
        try:
            url = self.s3_client.generate_presigned_url(
                'get_object',
                Params={'Bucket': self.bucket_name, 'Key': file_key},
                ExpiresIn=expiry_seconds
            )
            
            if self.cdn_url:
                url = url.replace(f"https://{self.bucket_name}.s3.amazonaws.com", self.cdn_url)
            
            return url
            
        except ClientError as e:
            logger.error(f"Failed to generate signed URL: {str(e)}")
            raise
    
    def validate_download_token(self, token: str) -> Optional[Dict[str, Any]]:
        if token not in self.download_tokens:
            return None
        
        download_data = self.download_tokens[token]
        
        if datetime.fromisoformat(download_data['expires_at']) < datetime.utcnow():
            del self.download_tokens[token]
            self._save_tokens()
            return None
        
        if download_data['download_count'] >= download_data['max_downloads']:
            return None
        
        download_data['download_count'] += 1
        download_data['last_download'] = datetime.utcnow().isoformat()
        self._save_tokens()
        
        return download_data
    
    def handle_purchase(self, order: Dict[str, Any]) -> Dict[str, Any]:
        customer_email = order.get('customer_email')
        product_file_key = order.get('digital_file_key')
        order_id = order.get('order_id')
        
        if not product_file_key:
            raise ValueError("No digital file key provided for digital product")
        
        download_info = self.generate_download_link(
            product_file_key,
            customer_email,
            order_id
        )
        
        self._send_download_email(customer_email, download_info, order)
        
        return download_info
    
    def _send_download_email(self, email: str, download_info: Dict[str, Any], 
                            order: Dict[str, Any]):
        logger.info(f"Would send download email to {email}")
        logger.info(f"Download URL: {download_info['download_url']}")
        logger.info(f"Expires: {download_info['expires_at']}")
    
    def _calculate_file_hash(self, file_path: str) -> str:
        hash_sha256 = hashlib.sha256()
        with open(file_path, "rb") as f:
            for chunk in iter(lambda: f.read(4096), b""):
                hash_sha256.update(chunk)
        return hash_sha256.hexdigest()
    
    def _get_content_type(self, filename: str) -> str:
        ext = os.path.splitext(filename)[1].lower()
        content_types = {
            '.pdf': 'application/pdf',
            '.epub': 'application/epub+zip',
            '.mobi': 'application/x-mobipocket-ebook',
            '.azw3': 'application/vnd.amazon.ebook',
            '.zip': 'application/zip',
            '.mp3': 'audio/mpeg',
            '.mp4': 'video/mp4',
            '.jpg': 'image/jpeg',
            '.jpeg': 'image/jpeg',
            '.png': 'image/png'
        }
        return content_types.get(ext, 'application/octet-stream')
    
    def _load_tokens(self):
        token_file = 'download_tokens.json'
        if os.path.exists(token_file):
            try:
                with open(token_file, 'r') as f:
                    self.download_tokens = json.load(f)
            except:
                self.download_tokens = {}
    
    def _save_tokens(self):
        token_file = 'download_tokens.json'
        with open(token_file, 'w') as f:
            json.dump(self.download_tokens, f, indent=2)
    
    def cleanup_expired_tokens(self):
        current_time = datetime.utcnow()
        expired_tokens = []
        
        for token, data in self.download_tokens.items():
            if datetime.fromisoformat(data['expires_at']) < current_time:
                expired_tokens.append(token)
        
        for token in expired_tokens:
            del self.download_tokens[token]
        
        if expired_tokens:
            self._save_tokens()
            logger.info(f"Cleaned up {len(expired_tokens)} expired tokens")