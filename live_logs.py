"""
Live logs module for backward compatibility
"""

from models.logger import SystemLogger

# Create a global logger instance
_logger = SystemLogger()
logs = _logger._logs


def log_event(message, level="INFO", debug=False):
    """Legacy function for backward compatibility"""
    if debug:
        print(f"[DEBUG] log_event called: {level} - {message[:50]}...")
    return _logger.log_event(message, level)