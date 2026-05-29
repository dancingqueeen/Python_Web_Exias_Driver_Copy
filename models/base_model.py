"""
Base Model Class for SBSI Gateway Monitor
Provides common functionality for all models
"""

import json
import logging
from datetime import datetime
from typing import Any, Dict, Optional, Union


class BaseModel:
    """Base class for all models with common functionality"""

    def __init__(self):
        self.created_at = datetime.now()
        self.updated_at = datetime.now()
        self._logger = None

    @property
    def logger(self):
        """Get logger instance - lazy initialization"""
        if self._logger is None:
            try:
                from models.logger import SystemLogger
                self._logger = SystemLogger()
            except ImportError:
                self._logger = logging.getLogger(self.__class__.__name__)
        return self._logger

    @logger.setter
    def logger(self, value):
        """Allow setting logger externally"""
        self._logger = value

    def to_dict(self) -> Dict[str, Any]:
        """Convert model to dictionary"""
        return {
            'created_at': self.created_at.isoformat(),
            'updated_at': self.updated_at.isoformat()
        }

    def to_json(self) -> str:
        """Convert model to JSON string"""
        return json.dumps(self.to_dict(), indent=2)

    def update_timestamp(self):
        """Update the updated_at timestamp"""
        self.updated_at = datetime.now()

    def validate(self) -> tuple[bool, Optional[str]]:
        """
        Validate model data
        Returns: (is_valid, error_message)
        """
        return True, None

    @staticmethod
    def sanitize_input(data: str) -> str:
        """Sanitize input data"""
        if not data:
            return ""
        # Remove potentially harmful characters
        return ''.join(char for char in data if ord(char) >= 32 or char in '\n\r\t')

    @staticmethod
    def parse_bool(value: Any) -> bool:
        """Parse boolean from various formats"""
        if isinstance(value, bool):
            return value
        if isinstance(value, str):
            return value.lower() in ('true', '1', 'yes', 'on')
        return bool(value)

    def log_debug(self, message: str):
        """Log debug message"""
        try:
            self.logger.debug(f"[{self.__class__.__name__}] {message}")
        except:
            print(f"DEBUG [{self.__class__.__name__}] {message}")

    def log_info(self, message: str):
        """Log info message"""
        try:
            self.logger.info(f"[{self.__class__.__name__}] {message}")
        except:
            print(f"INFO [{self.__class__.__name__}] {message}")

    def log_error(self, message: str):
        """Log error message"""
        try:
            self.logger.error(f"[{self.__class__.__name__}] {message}")
        except:
            print(f"ERROR [{self.__class__.__name__}] {message}")

    def log_warning(self, message: str):
        """Log warning message"""
        try:
            self.logger.warning(f"[{self.__class__.__name__}] {message}")
        except:
            print(f"WARNING [{self.__class__.__name__}] {message}")