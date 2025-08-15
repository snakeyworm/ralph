#!/usr/bin/env python3

import argparse
import logging
import sys
from multiprocessing import Process
from file_watcher import start_watcher
from webhook_handler import app as webhook_app
from profit_tracker import generate_daily_report
from task_queue import app as celery_app

logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler('logs/canvas_seller.log'),
        logging.StreamHandler(sys.stdout)
    ]
)

logger = logging.getLogger(__name__)

def run_file_watcher():
    logger.info("Starting file watcher...")
    start_watcher()

def run_webhook_server():
    logger.info("Starting webhook server...")
    webhook_app.run(host='0.0.0.0', port=8000, debug=False)

def run_celery_worker():
    logger.info("Starting Celery worker...")
    celery_app.worker_main(['worker', '--loglevel=info'])

def run_celery_beat():
    logger.info("Starting Celery beat scheduler...")
    from celery import current_app
    from celery.bin import beat
    beat = beat.beat(app=celery_app)
    beat.run(loglevel='info')

def main():
    parser = argparse.ArgumentParser(description='Canvas Art Seller Pipeline')
    parser.add_argument('--component', choices=['all', 'watcher', 'webhook', 'worker', 'beat', 'report'], 
                       default='all', help='Component to run')
    
    args = parser.parse_args()
    
    if args.component == 'report':
        generate_daily_report()
        return
    
    processes = []
    
    try:
        if args.component in ['all', 'watcher']:
            p1 = Process(target=run_file_watcher)
            p1.start()
            processes.append(p1)
        
        if args.component in ['all', 'webhook']:
            p2 = Process(target=run_webhook_server)
            p2.start()
            processes.append(p2)
        
        if args.component in ['all', 'worker']:
            p3 = Process(target=run_celery_worker)
            p3.start()
            processes.append(p3)
        
        if args.component in ['all', 'beat']:
            p4 = Process(target=run_celery_beat)
            p4.start()
            processes.append(p4)
        
        logger.info(f"Canvas Art Seller started with {len(processes)} processes")
        
        for process in processes:
            process.join()
    
    except KeyboardInterrupt:
        logger.info("Shutting down...")
        for process in processes:
            process.terminate()
            process.join()

if __name__ == "__main__":
    main()