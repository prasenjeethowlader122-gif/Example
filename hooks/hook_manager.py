import logging

class HookManager:
    """Central hook orchestrator for messaging apps."""
    def __init__(self):
        self.hooks = {}

    def register_hook(self, app_name, hook_module):
        self.hooks[app_name] = hook_module
        logging.info(f"Registered hook for {app_name}")

    def extract_all(self):
        results = {}
        for app, hook in self.hooks.items():
            results[app] = hook.extract_data()
        return results
