import os
import importlib
import inspect
from typing import Dict, List, Type, Any
from core.base import MarketplacePlugin, FulfillmentPlugin, FileProcessorPlugin
import logging

logger = logging.getLogger(__name__)

class PluginLoader:
    def __init__(self, plugin_dirs: List[str] = None):
        self.plugin_dirs = plugin_dirs or ['plugins/marketplaces', 'plugins/fulfillment', 'plugins/processors']
        self.marketplace_plugins: Dict[str, MarketplacePlugin] = {}
        self.fulfillment_plugins: Dict[str, FulfillmentPlugin] = {}
        self.processor_plugins: Dict[str, FileProcessorPlugin] = {}
        
    def load_all(self):
        for plugin_dir in self.plugin_dirs:
            if os.path.exists(plugin_dir):
                self._load_plugins_from_directory(plugin_dir)
    
    def _load_plugins_from_directory(self, directory: str):
        for filename in os.listdir(directory):
            if filename.endswith('.py') and not filename.startswith('__'):
                module_name = filename[:-3]
                module_path = directory.replace('/', '.') + '.' + module_name
                
                try:
                    module = importlib.import_module(module_path)
                    self._register_plugins_from_module(module)
                except Exception as e:
                    logger.error(f"Failed to load plugin from {module_path}: {str(e)}")
    
    def _register_plugins_from_module(self, module):
        for name, obj in inspect.getmembers(module):
            if inspect.isclass(obj):
                if issubclass(obj, MarketplacePlugin) and obj != MarketplacePlugin:
                    instance = obj()
                    self.marketplace_plugins[instance.name] = instance
                    logger.info(f"Loaded marketplace plugin: {instance.name}")
                    
                elif issubclass(obj, FulfillmentPlugin) and obj != FulfillmentPlugin:
                    instance = obj()
                    self.fulfillment_plugins[instance.name] = instance
                    logger.info(f"Loaded fulfillment plugin: {instance.name}")
                    
                elif issubclass(obj, FileProcessorPlugin) and obj != FileProcessorPlugin:
                    instance = obj()
                    for ext in instance.supported_extensions:
                        self.processor_plugins[ext] = instance
                    logger.info(f"Loaded processor plugin for: {instance.supported_extensions}")
    
    def get_marketplace(self, name: str) -> MarketplacePlugin:
        return self.marketplace_plugins.get(name)
    
    def get_fulfillment(self, name: str) -> FulfillmentPlugin:
        return self.fulfillment_plugins.get(name)
    
    def get_processor(self, file_extension: str) -> FileProcessorPlugin:
        return self.processor_plugins.get(file_extension.lower())
    
    def list_marketplaces(self) -> List[str]:
        return list(self.marketplace_plugins.keys())
    
    def list_fulfillment_services(self) -> List[str]:
        return list(self.fulfillment_plugins.keys())
    
    def list_supported_files(self) -> List[str]:
        return list(self.processor_plugins.keys())

plugin_loader = PluginLoader()