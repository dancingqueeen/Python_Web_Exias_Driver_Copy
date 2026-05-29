"""
Configuration Handler for SBSI Gateway
Single source of truth for configuration management
"""

import json
import os
import logging
from typing import Dict, Any, Optional, Tuple

CONFIG_DIR = os.path.join(os.getcwd(), "configurations")
os.makedirs(CONFIG_DIR, exist_ok=True)
CONFIG_FILE = os.path.join(CONFIG_DIR, "config.txt")


def load_config(filename: str = CONFIG_FILE, debug: bool = False) -> Dict[str, Any]:
    """Load the configuration file if it exists."""
    if debug:
        print(f"[DEBUG] Loading config from {filename}")

    try:
        with open(filename, "r", encoding='utf-8') as f:
            config = json.load(f)
            if debug:
                print(f"[DEBUG] Config loaded successfully")
            return config
    except FileNotFoundError:
        if debug:
            print(f"[DEBUG] Config file not found: {filename}")
        logging.warning("Configuration file not found.")
    except json.JSONDecodeError as e:
        if debug:
            print(f"[DEBUG] Config file corrupted: {e}")
        logging.error(f"Configuration file is corrupted: {e}")
    return {}


def save_config(config: Any, filename: str = CONFIG_FILE, debug: bool = False) -> bool:
    """
    Save configuration data to file.

    Accepts both:
        - save_config({"machine": ..., "database": ...})  # Dict style (web)
        - save_config(machine_config, db_config)          # Tuple style (for backward compat)

    Returns:
        True if save successful, False otherwise
    """
    if debug:
        print(f"[DEBUG] Saving config, type: {type(config)}")

    try:
        # Normalize input to dict format
        if isinstance(config, tuple) and len(config) == 2:
            # Old style: save_config(machine_config, db_config) from CLI
            machine_config, db_config = config
            data = {"machine": machine_config, "database": db_config}
            if debug:
                print(f"[DEBUG] Converted tuple to dict")
        elif isinstance(config, dict):
            # New style: save_config({"machine": ..., "database": ...}) from web
            data = config
            if debug:
                print(f"[DEBUG] Using dict directly")
        else:
            raise TypeError(f"save_config expects dict or tuple, got {type(config)}")

        # Validate required sections
        if "machine" not in data or "database" not in data:
            logging.error("Configuration missing required sections")
            if debug:
                print("[DEBUG] Config missing required sections")
            return False

        # Ensure directory exists
        os.makedirs(os.path.dirname(filename), exist_ok=True)

        # Save to file
        with open(filename, "w", encoding='utf-8') as f:
            json.dump(data, f, indent=4, ensure_ascii=False)

        logging.info("Configuration saved successfully.")
        if debug:
            print("[DEBUG] Config saved successfully")
        return True

    except Exception as e:
        logging.error(f"Failed to save configuration: {e}")
        if debug:
            print(f"[DEBUG] Save error: {e}")
        return False


def configure_all(debug: bool = False) -> Tuple[Dict[str, Any], Dict[str, Any]]:
    """Prompt the user to enter both machine and database configurations."""
    print("\n=== SBSI Gateway Setup ===")
    print("Please enter your configuration settings:\n")

    machine_config = get_machine_config(debug)
    db_config = get_database_config(debug)

    print("\n" + "=" * 50)
    print("Configuration Summary:")
    print(f"  Machine: {machine_config['ip']}:{machine_config['port']}")
    print(f"  Database: {db_config['ip']}:{db_config['port']}/{db_config['name']}")
    print("=" * 50)

    confirm = input("\nSave this configuration? (yes/no): ").strip().lower()
    if confirm == 'yes':
        if save_config({"machine": machine_config, "database": db_config}, debug=debug):
            print("\n✅ Configuration saved successfully!")
        else:
            print("\n❌ Failed to save configuration.")
    else:
        print("\nConfiguration cancelled.")

    return machine_config, db_config


def get_machine_config(debug: bool = False) -> Dict[str, Any]:
    """Prompt for machine configuration."""
    print("--- Machine/Analyzer Configuration ---")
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


def get_database_config(debug: bool = False) -> Dict[str, Any]:
    """Prompt for database configuration."""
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
    """Get integer input with validation."""
    while True:
        try:
            val = input(prompt).strip()
            if not val and default is not None:
                return default
            return int(val)
        except ValueError:
            print("  ❌ Invalid input. Please enter a number.")


def overwrite_menu(config: Dict[str, Any], debug: bool = False) -> Tuple[Dict[str, Any], Dict[str, Any]]:
    """Handle modifications to existing configurations."""
    print("\n" + "=" * 50)
    print("Current Configuration:")
    print("=" * 50)

    print("\nMachine Configuration:")
    for key, value in config["machine"].items():
        print(f"  {key}: {value}")

    print("\nDatabase Configuration:")
    for key, value in config["database"].items():
        display = "******" if key == "password" else value
        print(f"  {key}: {display}")

    print("\n" + "=" * 50)

    choice = input("\nWhat would you like to do?\n"
                   "1. Edit Machine Configuration\n"
                   "2. Edit Database Configuration\n"
                   "3. Keep current configuration\n"
                   "Enter choice (1-3): ").strip()

    if choice == '1':
        config["machine"] = get_machine_config(debug)
        save_config(config, debug=debug)
        print("✅ Machine configuration updated.")
    elif choice == '2':
        config["database"] = get_database_config(debug)
        save_config(config, debug=debug)
        print("✅ Database configuration updated.")
    elif choice == '3':
        print("Configuration unchanged.")
    else:
        print("Invalid choice. Configuration unchanged.")

    return config["machine"], config["database"]