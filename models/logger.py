"""
System Logger for SBSI Gateway Monitor
Consistent field naming for UI
"""

import os
import logging
from datetime import datetime
from collections import deque
from typing import List, Dict, Any, Optional
from logging.handlers import RotatingFileHandler
from models.base_model import BaseModel


class SystemLogger(BaseModel):
    """Centralized logging system"""

    _instance = None
    _logs = deque(maxlen=2000)

    def __new__(cls):
        if cls._instance is None:
            cls._instance = super().__new__(cls)
        return cls._instance

    def __init__(self):
        if not hasattr(self, 'initialized'):
            self.created_at = datetime.now()
            self.updated_at = datetime.now()
            self.setup_file_logging()
            self.initialized = True

    def setup_file_logging(self, log_dir: str = None):
        """Setup file-based logging with rotation"""
        if log_dir is None:
            log_dir = os.path.join(os.path.dirname(os.path.dirname(__file__)), "logs")

        os.makedirs(log_dir, exist_ok=True)

        self.astm_log = os.path.join(log_dir, "astm_traffic.txt")
        self.system_log = os.path.join(log_dir, "system_events.txt")
        self.error_log = os.path.join(log_dir, "errors.txt")

        # Configure Python logging with rotation
        main_handler = RotatingFileHandler(
            os.path.join(log_dir, "middleware.log"),
            maxBytes=10*1024*1024,
            backupCount=10
        )

        logging.basicConfig(
            level=logging.INFO,
            format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
            handlers=[main_handler, logging.StreamHandler()]
        )
        self.file_logger = logging.getLogger('SBSI')

    def log_event(self, message: str, level: str = "INFO"):
        """
        Log an event to all destinations
        level: INFO, SUCCESS, ERROR, WARNING, DEBUG, RAW
        """
        timestamp = datetime.now()
        time_str = timestamp.strftime("%H:%M:%S")
        full_time_str = timestamp.strftime("%Y-%m-%d %H:%M:%S")

        # Normalize level to uppercase
        level = level.upper()

        # Create log entry with BOTH fields for UI compatibility
        entry = {
            'time': time_str,
            'full_time': full_time_str,
            'level': level,        # For backend
            'category': level,     # For frontend (dashboard expects 'category')
            'message': message
        }

        self._logs.append(entry)
        self._console_log(entry)
        self._file_log(entry)

        if level == "ERROR":
            self.file_logger.error(message)
        elif level == "WARNING":
            self.file_logger.warning(message)
        elif level == "DEBUG":
            self.file_logger.debug(message)
        else:
            self.file_logger.info(message)

    def _console_log(self, entry: Dict[str, Any]):
        """Log to console with colors"""
        level = entry['level']
        message = entry['message']

        colors = {
            'SUCCESS': '\033[92m',
            'ERROR': '\033[91m',
            'WARNING': '\033[93m',
            'INFO': '\033[94m',
            'DEBUG': '\033[90m',
            'RAW': '\033[96m'
        }
        reset = '\033[0m'

        color = colors.get(level, '')
        print(f"{color}[{entry['time']}] [{level}] {message}{reset}")

    def _file_log(self, entry: Dict[str, Any]):
        """Log to appropriate file"""
        full_line = f"[{entry['full_time']}] [{entry['level']}] {entry['message']}\n"

        if entry['level'] == "RAW":
            log_file = self.astm_log
        elif entry['level'] == "ERROR":
            log_file = self.error_log
        else:
            log_file = self.system_log

        try:
            with open(log_file, 'a', encoding='utf-8') as f:
                f.write(full_line)
                if entry['level'] == "RAW":
                    f.write("-" * 80 + "\n")
        except Exception as e:
            print(f"Log file error: {e}")

    def get_logs(self, category: str = None, limit: int = 100) -> List[Dict]:
        """Get logs from memory buffer with system category support"""
        logs = list(self._logs)

        if category and category.lower() != 'all':
            category_upper = category.upper()

            # Map 'system' to INFO, SUCCESS, WARNING
            if category_upper == 'SYSTEM':
                system_categories = ['INFO', 'SUCCESS', 'WARNING']
                logs = [log for log in logs if log['level'] in system_categories]
            else:
                logs = [log for log in logs if log['level'] == category_upper]

        # Ensure both fields exist for UI compatibility
        for log in logs:
            if 'category' not in log:
                log['category'] = log['level']
            if 'level' not in log:
                log['level'] = log['category']

        return logs[:limit]

    def clear_logs(self, category: str = None) -> int:
        """Clear logs, optionally by category (system maps to INFO+SUCCESS+WARNING)"""
        if not category or category.lower() == 'all':
            cleared = len(self._logs)
            self._logs.clear()
            self.log_event(f"All logs cleared ({cleared} entries)", "INFO")
            return cleared

        category_upper = category.upper()
        remaining = deque(maxlen=2000)
        cleared = 0

        # Map 'system' to multiple categories
        if category_upper == 'SYSTEM':
            system_categories = ['INFO', 'SUCCESS', 'WARNING']
            for log in self._logs:
                if log['level'] in system_categories:
                    cleared += 1
                else:
                    remaining.append(log)
        else:
            for log in self._logs:
                if log['level'] == category_upper:
                    cleared += 1
                else:
                    remaining.append(log)

        self._logs = remaining
        self.log_event(f"Cleared {cleared} {category} logs", "INFO")
        return cleared

    def get_logs_by_category(self) -> Dict[str, List[Dict]]:
        """Get logs organized by category"""
        result = {
            'RAW': [],
            'ERROR': [],
            'WARNING': [],
            'SUCCESS': [],
            'INFO': [],
            'DEBUG': []
        }

        for log in self._logs:
            category = log['level']
            if category in result:
                result[category].append(log)
            else:
                result['INFO'].append(log)

        return result

    def get_recent_logs(self, limit: int = 100) -> List[Dict]:
        """Get recent logs for UI"""
        logs = self.get_logs(limit=limit)
        for log in logs:
            log['category'] = log['level']
        return logs

    def get_statistics(self) -> Dict[str, int]:
        """Get log statistics by category (UPPERCASE keys)"""
        stats = {
            'total': len(self._logs),
            'SUCCESS': 0,
            'ERROR': 0,
            'WARNING': 0,
            'INFO': 0,
            'DEBUG': 0,
            'RAW': 0
        }

        for log in self._logs:
            category = log['level']
            if category in stats:
                stats[category] += 1
            else:
                stats['INFO'] += 1

        return stats

    def export_logs(self, category: str = None, max_lines: int = 5000) -> str:
        """Export logs as text"""
        logs = self.get_logs(category, limit=max_lines)

        output = []
        output.append("=" * 80)
        output.append(f"SBSI Gateway Monitor Logs - {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
        if category:
            output.append(f"Category: {category.upper()}")
        output.append(f"Total: {len(logs)} entries")
        output.append("=" * 80)

        for log in logs:
            output.append(f"[{log['time']}] [{log['level']}] {log['message']}")

        return '\n'.join(output)

    # Standard logging methods
    def info(self, message: str):
        self.log_event(message, "INFO")

    def error(self, message: str):
        self.log_event(message, "ERROR")

    def warning(self, message: str):
        self.log_event(message, "WARNING")

    def debug(self, message: str):
        self.log_event(message, "DEBUG")

    def success(self, message: str):
        self.log_event(message, "SUCCESS")

    def raw(self, message: str):
        self.log_event(message, "RAW")
