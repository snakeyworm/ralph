from typing import Dict, Any, List
from core.base import FileProcessorPlugin
import subprocess
import json
import os

class VideoProcessor(FileProcessorPlugin):
    @property
    def supported_extensions(self) -> List[str]:
        return ['.mp4', '.avi', '.mov', '.mkv', '.webm', '.flv', '.wmv']
    
    def validate(self, file_path: str) -> bool:
        try:
            cmd = [
                'ffprobe', '-v', 'quiet',
                '-print_format', 'json',
                '-show_format', '-show_streams',
                file_path
            ]
            
            result = subprocess.run(cmd, capture_output=True, text=True)
            if result.returncode != 0:
                return False
            
            data = json.loads(result.stdout)
            
            video_stream = next((s for s in data.get('streams', []) 
                               if s.get('codec_type') == 'video'), None)
            
            if not video_stream:
                return False
            
            width = video_stream.get('width', 0)
            height = video_stream.get('height', 0)
            min_resolution = int(os.getenv('MIN_VIDEO_RESOLUTION', '720'))
            
            return min(width, height) >= min_resolution
            
        except:
            return False
    
    def extract_metadata(self, file_path: str) -> Dict[str, Any]:
        cmd = [
            'ffprobe', '-v', 'quiet',
            '-print_format', 'json',
            '-show_format', '-show_streams',
            file_path
        ]
        
        result = subprocess.run(cmd, capture_output=True, text=True)
        data = json.loads(result.stdout)
        
        video_stream = next((s for s in data.get('streams', []) 
                           if s.get('codec_type') == 'video'), {})
        audio_stream = next((s for s in data.get('streams', []) 
                           if s.get('codec_type') == 'audio'), None)
        
        format_info = data.get('format', {})
        
        metadata = {
            'width': video_stream.get('width'),
            'height': video_stream.get('height'),
            'codec': video_stream.get('codec_name'),
            'duration': float(format_info.get('duration', 0)),
            'bitrate': int(format_info.get('bit_rate', 0)),
            'fps': eval(video_stream.get('r_frame_rate', '0/1')) if '/' in video_stream.get('r_frame_rate', '') else 0,
            'has_audio': audio_stream is not None,
            'file_size': int(format_info.get('size', 0))
        }
        
        if audio_stream:
            metadata['audio_codec'] = audio_stream.get('codec_name')
            metadata['audio_bitrate'] = int(audio_stream.get('bit_rate', 0))
        
        return metadata
    
    def process(self, file_path: str, options: Dict[str, Any]) -> str:
        output_dir = options.get('output_dir', 'processed')
        os.makedirs(output_dir, exist_ok=True)
        
        filename = os.path.basename(file_path)
        name, _ = os.path.splitext(filename)
        output_format = options.get('format', 'mp4')
        output_path = os.path.join(output_dir, f"{name}.{output_format}")
        
        cmd = ['ffmpeg', '-i', file_path, '-y']
        
        if options.get('resize'):
            width, height = options['resize']
            cmd.extend(['-vf', f'scale={width}:{height}'])
        
        if options.get('bitrate'):
            cmd.extend(['-b:v', options['bitrate']])
        
        if options.get('fps'):
            cmd.extend(['-r', str(options['fps'])])
        
        if options.get('codec'):
            cmd.extend(['-c:v', options['codec']])
        else:
            cmd.extend(['-c:v', 'h264'])
        
        cmd.extend(['-c:a', 'aac'])
        cmd.append(output_path)
        
        subprocess.run(cmd, check=True)
        
        return output_path
    
    def generate_preview(self, file_path: str, size: tuple) -> str:
        preview_dir = 'previews'
        os.makedirs(preview_dir, exist_ok=True)
        
        filename = os.path.basename(file_path)
        name, _ = os.path.splitext(filename)
        preview_path = os.path.join(preview_dir, f"{name}_preview.jpg")
        
        width, height = size
        
        cmd = [
            'ffmpeg', '-i', file_path,
            '-ss', '00:00:01',
            '-vframes', '1',
            '-vf', f'scale={width}:{height}',
            '-y', preview_path
        ]
        
        subprocess.run(cmd, check=True)
        
        return preview_path