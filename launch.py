#!/usr/bin/env python
"""
SBSI Gateway - Professional Launcher
Always uses venv39 Python with ACK/NAK support and debug output
"""

import os
import sys
import subprocess
import time
import socket
import json
from pathlib import Path


class Colors:
    GREEN = '\033[92m'
    RED = '\033[91m'
    YELLOW = '\033[93m'
    BLUE = '\033[94m'
    CYAN = '\033[96m'
    BOLD = '\033[1m'
    END = '\033[0m'

    @staticmethod
    def success(text):
        return f"{Colors.GREEN}✓ {text}{Colors.END}"

    @staticmethod
    def error(text):
        return f"{Colors.RED}✗ {text}{Colors.END}"

    @staticmethod
    def warning(text):
        return f"{Colors.YELLOW}⚠ {text}{Colors.END}"

    @staticmethod
    def info(text):
        return f"{Colors.BLUE}• {text}{Colors.END}"

    @staticmethod
    def title(text):
        return f"{Colors.CYAN}{Colors.BOLD}{text}{Colors.END}"


def get_project_root():
    return Path(__file__).parent.absolute()


def find_python_exe():
    """Find the correct Python executable - ALWAYS use venv39"""
    root = get_project_root()

    # Always use venv39 (the working environment)
    venv_python = root / 'venv39' / 'Scripts' / 'python.exe'
    if venv_python.exists():
        return str(venv_python)

    # Fall back to system Python only if venv39 doesn't exist
    print(Colors.warning("venv39 not found, using system Python"))
    return sys.executable


def check_dependencies(python_exe, debug=False):
    """Check required dependencies"""
    print(Colors.title("\n📦 DEPENDENCIES"))

    required = ['flask', 'mysql.connector']
    all_good = True

    for module in required:
        try:
            result = subprocess.run(
                [python_exe, '-c', f'import {module}'],
                capture_output=True,
                timeout=5
            )
            if result.returncode == 0:
                print(Colors.success(f"{module}"))
                if debug:
                    print(f"[DEBUG] {module} import successful")
            else:
                print(Colors.error(f"{module} - missing"))
                if debug:
                    print(f"[DEBUG] {module} import failed")
                all_good = False
        except Exception as e:
            print(Colors.error(f"{module} - check failed: {e}"))
            if debug:
                print(f"[DEBUG] {module} check error: {e}")
            all_good = False

    return all_good


def check_configuration(debug=False):
    """Check configuration"""
    root = get_project_root()
    config_file = root / 'configurations' / 'config.txt'

    print(Colors.title("\n⚙️  CONFIGURATION"))

    if config_file.exists():
        try:
            with open(config_file, 'r', encoding='utf-8') as f:
                config = json.load(f)
                machine = config.get('machine', {})
                db = config.get('database', {})

                print(Colors.success(f"Configuration found"))
                print(f"   Machine: {machine.get('ip', 'N/A')}:{machine.get('port', 'N/A')}")
                print(f"   Database: {db.get('ip', 'N/A')}:{db.get('port', 'N/A')}/{db.get('name', 'N/A')}")

                if debug:
                    print(f"[DEBUG] Config loaded from {config_file}")
                return True
        except Exception as e:
            print(Colors.warning(f"Configuration file may be corrupted: {e}"))
            if debug:
                print(f"[DEBUG] Config read error: {e}")
            return False
    else:
        print(Colors.warning("No configuration found - will use defaults"))
        if debug:
            print(f"[DEBUG] Config file not found at {config_file}")
        return False


def get_local_ip():
    try:
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        s.connect(("8.8.8.8", 80))
        ip = s.getsockname()[0]
        s.close()
        return ip
    except:
        return "127.0.0.1"


def launch_application(python_exe, debug=False):
    """Launch the web application"""
    root = get_project_root()
    web_app_path = root / 'web_app.py'

    if not web_app_path.exists():
        print(Colors.error(f"web_app.py not found"))
        if debug:
            print(f"[DEBUG] web_app.py not found at {web_app_path}")
        return False

    env = os.environ.copy()
    env['PYTHONIOENCODING'] = 'utf-8'
    env['PYTHONUTF8'] = '1'
    env['SBSI_DEBUG'] = 'True' if debug else 'False'

    print(Colors.info(f"\n🚀 Launching with: {python_exe}"))
    if debug:
        print(f"[DEBUG] Debug mode enabled in web app")

    try:
        process = subprocess.Popen(
            [python_exe, str(web_app_path)],
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            universal_newlines=True,
            bufsize=1,
            env=env,
            cwd=str(root),
            encoding='utf-8',
            errors='replace'
        )

        # Show access URLs first
        local_ip = get_local_ip()
        print(f"\n{Colors.title('=' * 60)}")
        print(f"{Colors.title('🌐 SERVER RUNNING')}")
        print(f"{Colors.info(f'Local:   http://localhost:5000')}")
        print(f"{Colors.info(f'Network: http://{local_ip}:5000')}")
        print(f"{Colors.title('=' * 60)}")
        print(f"{Colors.warning('Press Ctrl+C to stop the server')}\n")

        # Filter and display output
        for line in process.stdout:
            clean_line = line.strip()
            if not clean_line:
                continue

            # Filter out Flask development server noise (unless debug mode)
            if not debug:
                skip_patterns = [
                    'WARNING: This is a',
                    'Debugger is active',
                    'Debugger PIN',
                    ' * Running on',
                    ' * Restarting',
                    ' * Debugger',
                    'werkzeug'
                ]
                if any(pattern in clean_line for pattern in skip_patterns):
                    continue

            # Colorize based on content
            if '✅' in clean_line or 'SUCCESS' in clean_line:
                print(Colors.success(clean_line))
            elif '❌' in clean_line or 'ERROR' in clean_line:
                print(Colors.error(clean_line))
            elif '⚠️' in clean_line or 'WARNING' in clean_line:
                print(Colors.warning(clean_line))
            elif debug and '[DEBUG]' in clean_line:
                print(Colors.info(clean_line))
            else:
                print(clean_line)

        return True

    except KeyboardInterrupt:
        print(f"\n{Colors.success('Shutting down...')}")
        process.terminate()
        time.sleep(1)
        return True
    except Exception as e:
        print(Colors.error(f"Failed to launch: {e}"))
        if debug:
            print(f"[DEBUG] Launch error: {e}")
        return False


def main():
    # Parse arguments
    debug = '--debug' in sys.argv or '-d' in sys.argv

    os.system('cls' if os.name == 'nt' else 'clear')

    print(f"\n{Colors.title('=' * 60)}")
    print(f"{Colors.title('      SBSI GATEWAY MONITOR')}")
    print(f"{Colors.title('   Medical Laboratory Middleware')}")
    print(f"{Colors.title('=' * 60)}")

    python_exe = find_python_exe()
    print(f"\n{Colors.info(f'Using Python: {python_exe}')}")

    deps_ok = check_dependencies(python_exe, debug)
    config_ok = check_configuration(debug)

    print(f"\n{Colors.title('📊 SUMMARY')}")
    print(f"  {Colors.success('Dependencies') if deps_ok else Colors.error('Dependencies')}")
    print(f"  {Colors.success('Configuration') if config_ok else Colors.warning('Configuration')}")

    if debug:
        print(f"[DEBUG] Dependencies OK: {deps_ok}")
        print(f"[DEBUG] Configuration OK: {config_ok}")

    if not deps_ok:
        print(f"\n{Colors.error('Missing dependencies. Please install:')}")
        print(f"  {Colors.info('pip install flask mysql-connector-python')}")
        return

    print()
    try:
        response = input(f"{Colors.info('Press Enter to launch (or Ctrl+C to cancel)... ')}")
        if debug:
            print(f"[DEBUG] User pressed Enter")
    except KeyboardInterrupt:
        print(f"\n{Colors.success('Goodbye!')}")
        sys.exit(0)

    launch_application(python_exe, debug)


if __name__ == '__main__':
    try:
        main()
    except KeyboardInterrupt:
        print(f"\n{Colors.success('Goodbye!')}")
        sys.exit(0)