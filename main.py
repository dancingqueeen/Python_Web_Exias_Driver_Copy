"""
Main entry point for SBSI Gateway Console Application
"""

import sys
import threading
import time
from config_handler import load_config, save_config, overwrite_menu
from connection_to_machine import start_server
from logging_config import setup_logging
from live_logs import log_event


def get_machine_config_interactive(debug=False):
    """Prompt for machine configuration interactively"""
    print("\n--- Machine/Analyzer Configuration ---")
    ip = input("  Enter IP Address: ").strip()
    port = get_safe_int("  Enter Port: ")
    name = input("  Enter Machine Name: ").strip()
    serial_number = input("  Enter Serial Number: ").strip()

    if debug:
        print(f"[DEBUG] Machine config: {ip}:{port} - {name} ({serial_number})")

    return {
        "ip": ip,
        "port": port,
        "name": name,
        "serial_number": serial_number
    }


def get_database_config_interactive(debug=False):
    """Prompt for database configuration interactively"""
    print("\n--- Database Configuration ---")
    ip = input("  Enter DB Server IP: ").strip()
    port = get_safe_int("  Enter DB Port (default 3306): ", default=3306)
    name = input("  Enter Database Name: ").strip()
    user = input("  Enter Username: ").strip()
    password = input("  Enter Password: ").strip()

    if debug:
        print(f"[DEBUG] DB config: {ip}:{port}/{name} - user: {user}")

    return {
        "ip": ip,
        "port": port,
        "name": name,
        "user": user,
        "password": password
    }


def get_safe_int(prompt: str, default: int = None) -> int:
    """Get integer input with validation"""
    while True:
        try:
            val = input(prompt).strip()
            if not val and default is not None:
                return default
            return int(val)
        except ValueError:
            print("  ❌ Invalid input. Please enter a number.")


class SBSIConsoleApp:
    """Main console application class"""

    def __init__(self, debug=False):
        self.debug = debug
        self.is_listening = False
        self.config = load_config(debug=debug)

        log_file = self.config.get('log_file', 'middleware.log') if self.config else 'middleware.log'
        setup_logging(log_file)

        log_event("SBSI Gateway Console Application started", "INFO")

        if self.debug:
            print(f"[DEBUG] Console app initialized with config: {self.config is not None}")

    def run(self):
        """Main application loop"""
        while True:
            self._display_menu()
            choice = input("\nSelect option: ").strip()

            if choice == '1':
                self.start_monitoring()
            elif choice == '2':
                self.setup_config()
            elif choice == '3':
                self.show_status()
            elif choice == '4':
                self.view_logs()
            elif choice == '5':
                self.exit_app()
                break
            else:
                print("❌ Invalid choice. Please try again.")

    def _display_menu(self):
        """Display main menu"""
        print("\n" + "=" * 60)
        print("   🏥 SBSI GATEWAY MONITOR - MAIN MENU")
        print("=" * 60)
        print("1. 🚀 START MONITORING")
        print("2. ⚙️  SETUP / EDIT CONFIGURATION")
        print("3. 📊 SHOW SYSTEM STATUS")
        print("4. 📋 VIEW RECENT LOGS")
        print("5. 👋 EXIT")
        print("=" * 60)

        if self.is_listening:
            print("🔴 SERVER IS RUNNING")

    def start_monitoring(self):
        """Start the monitoring service"""
        if not self.config:
            print("\n❌ No configuration found! Please run SETUP first.")
            return

        machine_config = self.config['machine']
        print(f"\n✅ Starting server on {machine_config['ip']}:{machine_config['port']}...")

        self.is_listening = True
        server_thread = threading.Thread(
            target=start_server,
            args=(machine_config, self.config['database'], lambda: not self.is_listening, self.debug),
            daemon=True
        )
        server_thread.start()

        time.sleep(1)

        if server_thread.is_alive():
            print("\n" + "=" * 60)
            print("   🟢 MONITORING ACTIVE - Press ENTER to stop")
            print("=" * 60)
            input()
            self.is_listening = False
            print("\n🛑 Monitoring stopped")
        else:
            print("\n❌ Failed to start server. Check configuration and ports.")
            self.is_listening = False

    def setup_config(self):
        """Setup or edit configuration"""
        if self.config:
            print("\n📋 Current configuration found")
            # FIX: Use the correct function signature
            machine, db = overwrite_menu(self.config, self.debug)
            self.config = load_config(debug=self.debug)
            if self.debug:
                print(f"[DEBUG] Config after update: {self.config is not None}")
        else:
            print("\n🆕 Fresh setup - Enter your configuration:")
            machine_config = get_machine_config_interactive(self.debug)
            if machine_config:
                db_config = get_database_config_interactive(self.debug)
                if db_config:
                    # FIX: Use dict style for save_config
                    if save_config({"machine": machine_config, "database": db_config}, debug=self.debug):
                        self.config = load_config(debug=self.debug)
                        print("\n✅ Setup complete!")
                        if self.debug:
                            print(f"[DEBUG] Config saved and reloaded")
                    else:
                        print("\n❌ Failed to save configuration.")

    def show_status(self):
        """Show system status"""
        print("\n" + "=" * 60)
        print("   📊 SYSTEM STATUS")
        print("=" * 60)

        print(f"\n🔌 Server: {'RUNNING' if self.is_listening else 'STOPPED'}")

        if self.config:
            machine = self.config.get('machine', {})
            db = self.config.get('database', {})
            print(f"   Address: {machine.get('ip', 'N/A')}:{machine.get('port', 'N/A')}")
            print(f"   Database: {db.get('ip', 'N/A')}:{db.get('port', 'N/A')}/{db.get('name', 'N/A')}")
        else:
            print("   No configuration found")

        # FIX: Use uppercase keys to match logger
        try:
            from live_logs import logs
            stats = {
                'total': len(logs),
                'SUCCESS': len([l for l in logs if l.get('level') == 'SUCCESS']),
                'ERROR': len([l for l in logs if l.get('level') == 'ERROR']),
                'WARNING': len([l for l in logs if l.get('level') == 'WARNING'])
            }

            print(f"\n📝 Log Statistics:")
            print(f"   Total Logs: {stats['total']}")
            print(f"   Success: {stats['SUCCESS']}")
            print(f"   Errors: {stats['ERROR']}")
            print(f"   Warnings: {stats['WARNING']}")
        except Exception as e:
            print(f"\n⚠️ Could not retrieve log statistics: {e}")
            if self.debug:
                print(f"[DEBUG] Log stats error: {e}")

        print("\n" + "=" * 60)

    def view_logs(self):
        """View recent logs"""
        print("\n" + "=" * 60)
        print("   📋 RECENT LOGS")
        print("=" * 60)

        try:
            from live_logs import logs

            if not logs:
                print("No logs available")
                return

            for log in list(logs)[-20:]:
                level = log.get('level', 'INFO')
                time_str = log.get('time', '')
                message = log.get('message', '')

                if level == 'ERROR':
                    color = '\033[91m'
                elif level == 'SUCCESS':
                    color = '\033[92m'
                elif level == 'WARNING':
                    color = '\033[93m'
                else:
                    color = '\033[94m'
                reset = '\033[0m'

                print(f"{color}[{time_str}] [{level}] {message}{reset}")

        except Exception as e:
            print(f"Could not retrieve logs: {e}")
            if self.debug:
                print(f"[DEBUG] View logs error: {e}")

        print("\n" + "=" * 60)

    def exit_app(self):
        """Exit the application"""
        if self.is_listening:
            self.is_listening = False
            time.sleep(1)

        log_event("SBSI Gateway Console Application stopped", "INFO")
        print("\n👋 Thank you for using SBSI Gateway Monitor!")
        print("Goodbye!\n")


if __name__ == "__main__":
    # Enable debug mode with --debug flag
    debug = '--debug' in sys.argv or '-d' in sys.argv

    if debug:
        print("[DEBUG] Debug mode enabled")

    app = SBSIConsoleApp(debug=debug)
    app.run()