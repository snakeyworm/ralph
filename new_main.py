#!/usr/bin/env python3

import os
import sys
import argparse
import logging
from watchdog.observers import Observer
from watchdog.events import FileSystemEventHandler
from flask import Flask, request, jsonify
from core.pipeline import Pipeline
from core.plugin_loader import plugin_loader
import json
import time

logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler('logs/pipeline.log'),
        logging.StreamHandler(sys.stdout)
    ]
)

logger = logging.getLogger(__name__)

app = Flask(__name__)
pipeline = Pipeline()

class FileWatcher(FileSystemEventHandler):
    def on_created(self, event):
        if event.is_directory:
            return
        
        file_path = event.src_path
        ext = os.path.splitext(file_path)[1].lower()
        
        if plugin_loader.get_processor(ext):
            logger.info(f"New file detected: {file_path}")
            
            metadata_dir = os.path.dirname(file_path).replace('images', 'metadata')
            filename = os.path.basename(file_path)
            name, _ = os.path.splitext(filename)
            metadata_path = os.path.join(metadata_dir, f"{name}.json")
            
            time.sleep(1)
            
            pipeline.process_file(file_path, metadata_path)

@app.route('/webhook/<marketplace>', methods=['POST'])
def handle_webhook(marketplace):
    try:
        data = request.json
        success = pipeline.handle_order(marketplace, data)
        
        if success:
            return jsonify({'status': 'success'}), 200
        else:
            return jsonify({'status': 'failed'}), 400
            
    except Exception as e:
        logger.error(f"Webhook error for {marketplace}: {str(e)}")
        return jsonify({'error': str(e)}), 500

@app.route('/api/status', methods=['GET'])
def get_status():
    return jsonify({
        'marketplaces': plugin_loader.list_marketplaces(),
        'fulfillment_services': plugin_loader.list_fulfillment_services(),
        'supported_files': plugin_loader.list_supported_files()
    })

@app.route('/api/process', methods=['POST'])
def process_file_api():
    data = request.json
    file_path = data.get('file_path')
    metadata_path = data.get('metadata_path')
    
    if not file_path or not os.path.exists(file_path):
        return jsonify({'error': 'Invalid file path'}), 400
    
    success = pipeline.process_file(file_path, metadata_path)
    
    if success:
        return jsonify({'status': 'success'}), 200
    else:
        return jsonify({'status': 'failed'}), 400

@app.route('/api/plugins', methods=['GET'])
def list_plugins():
    return jsonify({
        'marketplaces': {
            name: {
                'requires_oauth': plugin.requires_oauth
            }
            for name, plugin in plugin_loader.marketplace_plugins.items()
        },
        'fulfillment': list(plugin_loader.fulfillment_plugins.keys()),
        'processors': {
            ext: type(processor).__name__
            for ext, processor in plugin_loader.processor_plugins.items()
        }
    })

def run_file_watcher(directories):
    event_handler = FileWatcher()
    observer = Observer()
    
    for directory in directories:
        if os.path.exists(directory):
            observer.schedule(event_handler, directory, recursive=True)
            logger.info(f"Watching directory: {directory}")
    
    observer.start()
    
    try:
        while True:
            time.sleep(1)
    except KeyboardInterrupt:
        observer.stop()
    
    observer.join()

def main():
    parser = argparse.ArgumentParser(description='Modular Pipeline System')
    parser.add_argument('--mode', choices=['all', 'watcher', 'webhook', 'process'], 
                       default='all', help='Run mode')
    parser.add_argument('--file', help='File to process (for process mode)')
    parser.add_argument('--metadata', help='Metadata file path')
    parser.add_argument('--port', type=int, default=8000, help='Webhook server port')
    
    args = parser.parse_args()
    
    plugin_loader.load_all()
    logger.info(f"Loaded marketplaces: {plugin_loader.list_marketplaces()}")
    logger.info(f"Loaded fulfillment: {plugin_loader.list_fulfillment_services()}")
    logger.info(f"Supported files: {plugin_loader.list_supported_files()}")
    
    if args.mode == 'process':
        if not args.file:
            logger.error("File path required for process mode")
            sys.exit(1)
        
        success = pipeline.process_file(args.file, args.metadata)
        sys.exit(0 if success else 1)
    
    elif args.mode == 'watcher':
        with open('pipeline_config.json', 'r') as f:
            config = json.load(f)
        
        directories = config.get('file_watchers', {}).get('directories', ['images'])
        run_file_watcher(directories)
    
    elif args.mode == 'webhook':
        app.run(host='0.0.0.0', port=args.port, debug=False)
    
    elif args.mode == 'all':
        from multiprocessing import Process
        
        with open('pipeline_config.json', 'r') as f:
            config = json.load(f)
        
        directories = config.get('file_watchers', {}).get('directories', ['images'])
        
        p1 = Process(target=run_file_watcher, args=(directories,))
        p2 = Process(target=lambda: app.run(host='0.0.0.0', port=args.port, debug=False))
        
        p1.start()
        p2.start()
        
        try:
            p1.join()
            p2.join()
        except KeyboardInterrupt:
            p1.terminate()
            p2.terminate()

if __name__ == "__main__":
    main()