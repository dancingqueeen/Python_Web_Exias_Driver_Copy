"""
Configuration Manager for SBSI Gateway Monitor
Handles loading, saving, and validating configuration
"""

import os
import json
from typing import Dict, Any, Optional
from models.base_model import BaseModel


class ConfigManager(BaseModel):
    """Manages application configuration"""

    DEFAULT_CONFIG = {
        "machine": {
            "ip": "0.0.0.0",
            "port": 12345,
            "name": "Analyzer1",
            "serial_number": "SN001"
        },
        "database": {
            "ip": "localhost",
            "port": 3306,
            "name": "sbsi_db",
            "user": "root",
            "password": ""
        },
        "log_file": "middleware.log"
    }

    def __init__(self, config_path: str = None):
        super().__init__()
        self.config_path = config_path or self._get_default_path()
        self.config = self.load_config()
        self.log_info(f"ConfigManager initialized with path: {self.config_path}")

    def _get_default_path(self) -> str:
        """Get default configuration path"""
        base_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        return os.path.join(base_dir, "configurations", "config.txt")

    def load_config(self) -> Dict[str, Any]:
        """Load configuration from file"""
        try:
            if os.path.exists(self.config_path):
                with open(self.config_path, 'r', encoding='utf-8') as f:
                    config = json.load(f)
                    self.log_info("Configuration loaded successfully")
                    return self._merge_with_defaults(config)
            else:
                self.log_warning(f"Config file not found: {self.config_path}")
                return self.DEFAULT_CONFIG.copy()
        except json.JSONDecodeError as e:
            self.log_error(f"Invalid JSON in config file: {e}")
            return self.DEFAULT_CONFIG.copy()
        except Exception as e:
            self.log_error(f"Error loading config: {e}")
            return self.DEFAULT_CONFIG.copy()

    def save_config(self, config: Dict[str, Any]) -> bool:
        """Save configuration to file"""
        try:
            # Ensure directory exists
            os.makedirs(os.path.dirname(self.config_path), exist_ok=True)

            # Validate before saving
            is_valid, error = self.validate_config_dict(config)
            if not is_valid:
                self.log_error(f"Invalid configuration: {error}")
                return False

            # Save config
            with open(self.config_path, 'w', encoding='utf-8') as f:
                json.dump(config, f, indent=4, ensure_ascii=False)

            self.config = config
            self.log_info("Configuration saved successfully")
            return True

        except Exception as e:
            self.log_error(f"Error saving config: {e}")
            return False

    def export_config(self) -> Dict[str, Any]:
        """Export configuration for backup - NEW"""
        return self.config.copy()

    def import_config(self, imported_config: Dict[str, Any]) -> bool:
        """Import configuration from backup - NEW"""
        try:
            is_valid, error = self.validate_config_dict(imported_config)
            if not is_valid:
                self.log_error(f"Invalid imported config: {error}")
                return False

            return self.save_config(imported_config)
        except Exception as e:
            self.log_error(f"Error importing config: {e}")
            return False

    def validate_config_dict(self, config: Dict[str, Any]) -> tuple[bool, Optional[str]]:
        """Validate configuration dictionary"""
        try:
            # Check required sections
            if 'machine' not in config:
                return False, "Missing 'machine' section"
            if 'database' not in config:
                return False, "Missing 'database' section"

            # Validate machine config
            machine = config['machine']
            required_machine = ['ip', 'port', 'name', 'serial_number']
            for field in required_machine:
                if field not in machine:
                    return False, f"Missing machine field: {field}"

            # Validate IP address format
            if not self._validate_ip(machine['ip']):
                return False, f"Invalid IP address: {machine['ip']}"

            # Validate port
            if not 1 <= machine['port'] <= 65535:
                return False, f"Invalid port number: {machine['port']}"

            # Validate database config
            db = config['database']
            required_db = ['ip', 'port', 'name', 'user', 'password']
            for field in required_db:
                if field not in db:
                    return False, f"Missing database field: {field}"

            # Validate database port
            if not 1 <= db['port'] <= 65535:
                return False, f"Invalid database port: {db['port']}"

            return True, None

        except Exception as e:
            return False, str(e)

    def _validate_ip(self, ip: str) -> bool:
        """Validate IP address format"""
        parts = ip.split('.')
        if len(parts) != 4:
            return False
        for part in parts:
            try:
                num = int(part)
                if not 0 <= num <= 255:
                    return False
            except ValueError:
                return False
        return True

    def _merge_with_defaults(self, config: Dict) -> Dict:
        """Merge loaded config with defaults for missing fields"""
        merged = self.DEFAULT_CONFIG.copy()

        # Merge machine config
        if 'machine' in config:
            merged['machine'].update(config['machine'])

        # Merge database config
        if 'database' in config:
            merged['database'].update(config['database'])

        # Merge log_file
        if 'log_file' in config:
            merged['log_file'] = config['log_file']

        return merged

    def get_machine_config(self) -> Dict[str, Any]:
        """Get machine configuration"""
        return self.config.get('machine', self.DEFAULT_CONFIG['machine'])

    def get_database_config(self) -> Dict[str, Any]:
        """Get database configuration"""
        return self.config.get('database', self.DEFAULT_CONFIG['database'])

    def update_machine_config(self, updates: Dict[str, Any]) -> bool:
        """Update machine configuration"""
        self.config['machine'].update(updates)
        return self.save_config(self.config)

    def update_database_config(self, updates: Dict[str, Any]) -> bool:
        """Update database configuration"""
        self.config['database'].update(updates)
        return self.save_config(self.config)

    def test_connection_direct(self, config_type: str, config: Dict) -> tuple[bool, str]:
        """Test connection using provided config (not saved)"""
        import socket
        import mysql.connector

        try:
            if config_type == 'machine':
                # Test TCP connection
                sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
                sock.settimeout(5)
                result = sock.connect_ex((config['ip'], config['port']))
                sock.close()

                if result == 0:
                    return True, "Connection successful"
                else:
                    return False, f"Connection failed (error: {result})"

            elif config_type == 'database':
                # Test database connection
                conn = mysql.connector.connect(
                    host=config['ip'],
                    port=config['port'],
                    user=config['user'],
                    password=config['password'],
                    database=config['name'],
                    connection_timeout=5
                )
                conn.close()
                return True, "Connection successful"

            else:
                return False, f"Invalid config type: {config_type}"

        except mysql.connector.Error as e:
            return False, f"Database error: {str(e)}"
        except socket.error as e:
            return False, f"Network error: {str(e)}"
        except Exception as e:
            return False, f"Connection error: {str(e)}"