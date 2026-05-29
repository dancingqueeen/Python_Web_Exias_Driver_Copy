"""
TCP Server Manager for SBSI Gateway Monitor
Includes ASTM handshake support (ACK/NAK/ENQ/EOT)
"""

import socket
import threading
import sys
import os
from typing import Callable, Dict, Any, Tuple  # Add Tuple here
from models.base_model import BaseModel

root_dir = os.path.dirname(os.path.dirname(__file__))
if root_dir not in sys.path:
    sys.path.insert(0, root_dir)

from print_results import print_results


class ServerManager(BaseModel):
    """Manages TCP server for analyzer connections with ASTM handshake"""

    # ASTM control characters
    ENQ = '\x05'  # Enquiry - request to send
    ACK = '\x06'  # Acknowledge - ready to receive
    NAK = '\x15'  # Negative acknowledge - error, resend
    EOT = '\x04'  # End of transmission

    def __init__(self, config_manager, database_manager, parser, logger=None):
        super().__init__()
        self.config_manager = config_manager
        self.database_manager = database_manager
        self.parser = parser
        if logger:
            self.logger = logger
        self.debug = False

        self.server_socket = None
        self.is_running = False
        self.clients = []

        self.log_info("ServerManager initialized")

    def set_debug(self, enabled: bool = True):
        """Enable debug output"""
        self.debug = enabled
        if hasattr(self.parser, 'set_debug'):
            self.parser.set_debug(enabled)

    def start(self, stop_check: Callable[[], bool] = None) -> Tuple[bool, str]:
        """
        Start the TCP server
        Returns: (success, message)
        """
        try:
            machine_config = self.config_manager.get_machine_config()

            if self.debug:
                print(f"[DEBUG] Starting server on {machine_config['ip']}:{machine_config['port']}")

            self.server_socket = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            self.server_socket.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
            self.server_socket.settimeout(2.0)

            # Try to bind
            try:
                self.server_socket.bind((machine_config['ip'], machine_config['port']))
            except socket.error as e:
                return False, f"Failed to bind to {machine_config['ip']}:{machine_config['port']}: {e}"

            self.server_socket.listen(5)
            self.is_running = True

            self.logger.log_event(
                f"Server listening on {machine_config['ip']}:{machine_config['port']}",
                "SUCCESS"
            )

            if self.debug:
                print(f"[DEBUG] Server listening, waiting for connections...")

            threading.Thread(
                target=self._accept_connections,
                args=(stop_check or (lambda: False),),
                daemon=True
            ).start()

            return True, "Server started successfully"

        except Exception as e:
            self.logger.log_event(f"Failed to start server: {e}", "ERROR")
            if self.debug:
                print(f"[DEBUG] Server start error: {e}")
            return False, str(e)

    def stop(self):
        """Stop the TCP server"""
        self.is_running = False
        for client in self.clients:
            try:
                client.close()
            except:
                pass
        if self.server_socket:
            try:
                self.server_socket.close()
            except:
                pass
        self.logger.log_event("Server stopped", "INFO")
        if self.debug:
            print("[DEBUG] Server stopped")

    def _accept_connections(self, stop_check: Callable[[], bool]):
        """Accept incoming connections"""
        while self.is_running and not stop_check():
            try:
                client_socket, address = self.server_socket.accept()
                self.logger.log_event(f"Connection from {address}", "INFO")
                if self.debug:
                    print(f"[DEBUG] New connection from {address}")

                threading.Thread(
                    target=self._handle_client,
                    args=(client_socket, address),
                    daemon=True
                ).start()
                self.clients.append(client_socket)
            except socket.timeout:
                continue
            except Exception as e:
                if self.is_running:
                    self.logger.log_event(f"Accept error: {e}", "ERROR")
                    if self.debug:
                        print(f"[DEBUG] Accept error: {e}")

    def _handle_client(self, client_socket: socket.socket, address: tuple):
        """Handle individual client connection with ASTM handshake"""
        buffer = []
        try:
            while self.is_running:
                data = client_socket.recv(4096)
                if not data:
                    break

                # Handle ASTM handshake
                data_str = data.decode('ascii', errors='ignore')

                if self.debug:
                    print(f"[DEBUG] Received {len(data)} bytes from {address}")

                # Check for ENQ (request to send)
                if self.ENQ in data_str:
                    self.logger.log_event(f"Received ENQ from {address}, sending ACK", "DEBUG")
                    client_socket.send(self.ACK.encode())
                    if self.debug:
                        print(f"[DEBUG] Sent ACK in response to ENQ")
                    continue

                # Check for EOT (end of transmission)
                if self.EOT in data_str:
                    self.logger.log_event(f"Received EOT from {address}", "DEBUG")
                    client_socket.send(self.ACK.encode())
                    if self.debug:
                        print(f"[DEBUG] Sent ACK in response to EOT")
                    break

                buffer.append(data)

                # Check for message termination (L| record or EOT)
                if b'L|' in data or b'\x04' in data:
                    full_message = b''.join(buffer).decode(errors='ignore')
                    if self.debug:
                        print(f"[DEBUG] Complete message received, length: {len(full_message)} chars")
                    self._process_message(full_message, client_socket)
                    buffer = []

        except Exception as e:
            self.logger.log_event(f"Client error: {e}", "ERROR")
            if self.debug:
                print(f"[DEBUG] Client error: {e}")
        finally:
            client_socket.close()
            if client_socket in self.clients:
                self.clients.remove(client_socket)
            self.logger.log_event(f"Connection closed from {address}", "INFO")
            if self.debug:
                print(f"[DEBUG] Connection closed from {address}")

    def _process_message(self, full_message: str, client_socket=None):
        """Process received ASTM message"""
        if self.debug:
            print(f"[DEBUG] Processing message, length: {len(full_message)} chars")
            print(f"[DEBUG] First 200 chars: {full_message[:200]}")

        lines = self.parser.clean_message_robust(full_message)

        if not lines:
            self.logger.log_event("No valid ASTM lines found", "WARNING")
            if client_socket:
                client_socket.send(self.NAK.encode())
                if self.debug:
                    print("[DEBUG] Sent NAK - no valid lines")
            return

        if self.debug:
            print(f"[DEBUG] Found {len(lines)} ASTM lines")

        orders, results, errors = self.parser.parse_message_robust(lines)

        if errors:
            for err in errors[:3]:
                self.logger.log_event(f"Parse warning: {err}", "WARNING")
                if self.debug:
                    print(f"[DEBUG] Parse warning: {err}")

        print("\n" + "="*60)
        print("📡 RAW ASTM MESSAGE RECEIVED")
        print("="*60)
        for line in lines:
            print(f"  {line}")
        print("="*60 + "\n")

        if results:
            machine_config = self.config_manager.get_machine_config()
            instrument = f"{machine_config['name']}_{machine_config['serial_number']}"

            if self.debug:
                print(f"[DEBUG] Inserting results for instrument: {instrument}")

            # FIX: Unpack tuple properly
            success, message, count = self.database_manager.insert_results(orders, results, instrument)

            # FIX: Check success boolean, not tuple truthiness
            if success and count > 0:
                self.logger.log_event(f"Database update successful: {count} results inserted", "SUCCESS")
                if self.debug:
                    print(f"[DEBUG] Database insert successful: {count} records")
                print_results(results, format_type='table')
                if client_socket:
                    client_socket.send(self.ACK.encode())
                    if self.debug:
                        print("[DEBUG] Sent ACK - insert successful")
            elif success and count == 0:
                self.logger.log_event(f"No results inserted: {message}", "WARNING")
                print(f"\n⚠️  {message}")
                print("   (This may be due to missing specimen mappings)")
                if client_socket:
                    client_socket.send(self.ACK.encode())  # Still ACK because parsing was successful
                    if self.debug:
                        print("[DEBUG] Sent ACK - parsing successful but no insert")
            else:
                self.logger.log_event(f"Database update failed: {message}", "ERROR")
                print(f"\n❌ {message}")
                if client_socket:
                    client_socket.send(self.NAK.encode())
                    if self.debug:
                        print("[DEBUG] Sent NAK - insert failed")
        else:
            self.logger.log_event("No results found in ASTM message", "WARNING")
            print("\n⚠️ No results found in ASTM message")
            print("   Check that the ASTM message contains 'R|' records")
            if client_socket:
                client_socket.send(self.NAK.encode())
                if self.debug:
                    print("[DEBUG] Sent NAK - no results found")

    def get_status(self) -> Dict[str, Any]:
        """Get server status"""
        return {
            'is_running': self.is_running,
            'active_connections': len(self.clients),
            'address': self.config_manager.get_machine_config()['ip'],
            'port': self.config_manager.get_machine_config()['port']
        }


def start_server(machine_config, db_config, stop_check, debug=False):
    """Legacy function for backward compatibility"""
    from models.config_manager import ConfigManager
    from models.database_manager import DatabaseManager
    from models.astm_parser import ASTMParser

    config_manager = ConfigManager()
    config_manager.config = {'machine': machine_config, 'database': db_config}

    db_manager = DatabaseManager(config_manager)
    parser = ASTMParser()
    server = ServerManager(config_manager, db_manager, parser)

    if debug:
        server.set_debug(True)

    return server.start(stop_check)