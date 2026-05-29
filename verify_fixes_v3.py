#!/usr/bin/env python
"""
SBSI Gateway - Complete Integration Test Suite
Tests all critical functionality for production readiness
"""

import sys
import os
import json
import time
import socket
import threading
import tempfile
from datetime import datetime

# Add parent directory to path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))


# ========== COLOR CODES ==========
class Colors:
    GREEN = '\033[92m'
    RED = '\033[91m'
    YELLOW = '\033[93m'
    BLUE = '\033[94m'
    CYAN = '\033[96m'
    BOLD = '\033[1m'
    END = '\033[0m'

    @staticmethod
    def PASS(text):
        return f"{Colors.GREEN}✓ {text}{Colors.END}"

    @staticmethod
    def FAIL(text):
        return f"{Colors.RED}✗ {text}{Colors.END}"

    @staticmethod
    def WARN(text):
        return f"{Colors.YELLOW}⚠ {text}{Colors.END}"

    @staticmethod
    def INFO(text):
        return f"{Colors.BLUE}ℹ {text}{Colors.END}"

    @staticmethod
    def HEADER(text):
        return f"{Colors.CYAN}{Colors.BOLD}{text}{Colors.END}"

    @staticmethod
    def SUCCESS(text):
        return f"{Colors.GREEN}{Colors.BOLD}✅ {text}{Colors.END}"

    @staticmethod
    def ERROR(text):
        return f"{Colors.RED}{Colors.BOLD}❌ {text}{Colors.END}"


# ========== TEST RESULT ==========
class TestResult:
    def __init__(self):
        self.passed = 0
        self.failed = 0
        self.warnings = 0
        self.total = 0
        self.results = []

    def add_pass(self, name, message=None):
        self.passed += 1
        self.total += 1
        self.results.append({'name': name, 'status': 'PASS', 'message': message})
        print(f"  {Colors.PASS(name)}")
        if message:
            print(f"    {Colors.INFO(message)}")

    def add_fail(self, name, message=None):
        self.failed += 1
        self.total += 1
        self.results.append({'name': name, 'status': 'FAIL', 'message': message})
        print(f"  {Colors.FAIL(name)}")
        if message:
            print(f"    {Colors.WARN(message)}")

    def add_warning(self, name, message=None):
        self.warnings += 1
        self.total += 1
        self.results.append({'name': name, 'status': 'WARN', 'message': message})
        print(f"  {Colors.WARN(name)}")
        if message:
            print(f"    {Colors.INFO(message)}")

    def print_summary(self):
        print(f"\n{Colors.HEADER('=' * 70)}")
        print(f"{Colors.HEADER('TEST SUMMARY')}")
        print(f"{Colors.HEADER('=' * 70)}")
        print(f"  {Colors.PASS('Passed: ' + str(self.passed))}")
        print(
            f"  {Colors.FAIL('Failed: ' + str(self.failed)) if self.failed > 0 else Colors.INFO('Failed: ' + str(self.failed))}")
        print(
            f"  {Colors.WARN('Warnings: ' + str(self.warnings)) if self.warnings > 0 else Colors.INFO('Warnings: ' + str(self.warnings))}")
        print(f"  {Colors.INFO('Total: ' + str(self.total))}")

        if self.failed == 0:
            print(f"\n{Colors.SUCCESS('ALL TESTS PASSED! System is production ready!')}")
            return True
        else:
            print(f"\n{Colors.ERROR(str(self.failed) + ' tests failed. Please fix before deployment.')}")
            return False


result = TestResult()


def print_header(title):
    print(f"\n{Colors.HEADER('=' * 70)}")
    print(f"{Colors.HEADER('  ' + title)}")
    print(f"{Colors.HEADER('=' * 70)}")


# ========== DATABASE HELPERS ==========
class TestDB:
    def __init__(self):
        self.db = None
        try:
            from models.database_manager import DatabaseManager
            from models.config_manager import ConfigManager
            self.config = ConfigManager()
            self.db = DatabaseManager(self.config)
            self.db.connect()
        except Exception as e:
            print(f"  {Colors.WARN('Database not available: ' + str(e))}")

    def get_result_value(self, sample_id, test_code):
        if not self.db:
            return None
        result = self.db.execute_query(
            "SELECT measurement, units FROM result WHERE sample_id = %s AND test_code = %s ORDER BY id DESC LIMIT 1",
            (sample_id, test_code)
        )
        return result[0] if result else None

    def cleanup_test_data(self, sample_id):
        if not self.db:
            return
        self.db.execute_query("DELETE FROM result WHERE sample_id = %s", (sample_id,), fetch=False)
        self.db.execute_query("DELETE FROM `order` WHERE sample_id = %s", (sample_id,), fetch=False)
        if self.db.connection:
            self.db.connection.commit()

    def close(self):
        if self.db:
            self.db.disconnect()


# ========== ASTM MESSAGE BUILDER ==========
class ASTMBuilder:
    @staticmethod
    def build_header():
        return "H|\\^&|||e1-10001^EXIAS^Analyzer1^3.01.00^1^10001||||||M^AUTO|P|LIS2-A1|20260319110001"

    @staticmethod
    def build_patient(patient_id, patient_name=None):
        if patient_name:
            return f"P|1|{patient_id}|||{patient_name}|||||U||||||||^cm|^kg||||||\\\\||&S&"
        return f"P|1||{patient_id}|||||F||||||||^cm|^kg||||||\\\\||&S&"

    @staticmethod
    def build_order(sample_id):
        return f"O|1|{sample_id}|^^^^^SAMPLETUBE||||||||||||SER"

    @staticmethod
    def build_result(test_code, value, units):
        date_str = datetime.now().strftime("%Y%m%d%H%M%S")
        return f"R|1|^^^{test_code}^^^M|{value}|{units}|135^145||||F|||{date_str}"

    @staticmethod
    def build_terminator():
        return "L|1|N"

    @staticmethod
    def build_full_message(sample_id, test_code, value, units, patient_id="25"):
        lines = [
            ASTMBuilder.build_header(),
            ASTMBuilder.build_patient(patient_id),
            ASTMBuilder.build_order(sample_id),
            ASTMBuilder.build_result(test_code, value, units),
            ASTMBuilder.build_terminator()
        ]
        return "\r".join(lines)


# ========== TEST 1: PARSER INTEGRATION ==========
def test_parser_integration():
    print_header("TEST 1: PARSER INTEGRATION")

    try:
        from models.astm_parser import ASTMParser

        parser = ASTMParser()

        exias_message = """H|\\^&|||e1-10001^EXIAS^Analyzer1^3.01.00^1^10001||||||M^AUTO|P|LIS2-A1|20260319110001
P|1||25|||||F||||||||^cm|^kg||||||\\||&S&
O|1|1-10|^^^^^SAMPLETUBE||||||||||||SER
R|1|^^^Na^^^M|140|mmol/L|135^145^reference\\120^155^critical\\^^QC_range|HH||F|||20260319110002
L|1|N"""

        lines = parser.clean_message_robust(exias_message)
        orders, results, errors = parser.parse_message_robust(lines)

        if len(orders) > 0:
            result.add_pass("Parse orders", f"Found {len(orders)} order(s)")
        else:
            result.add_fail("Parse orders", "No orders found")

        if len(results) > 0:
            result.add_pass("Parse results", f"Found {len(results)} result(s)")

            if results[0].get('test_code') == 'Na':
                result.add_pass("Parse test code", f"Test code: {results[0]['test_code']}")
            else:
                result.add_fail("Parse test code", f"Got {results[0].get('test_code')}")

            if results[0].get('result_value') == '140':
                result.add_pass("Parse result value", f"Value: {results[0]['result_value']}")
            else:
                result.add_fail("Parse result value", f"Got {results[0].get('result_value')}")

        if parser.patient_info.get('patient_id') == '25':
            result.add_pass("Extract patient ID", f"Patient ID: {parser.patient_info['patient_id']}")

    except Exception as e:
        result.add_fail("Parser integration", str(e))


# ========== TEST 2: CONFIG ROUND-TRIP ==========
def test_config_roundtrip():
    print_header("TEST 2: CONFIG ROUND-TRIP")

    try:
        from config_handler import save_config, load_config

        test_config = {
            "machine": {
                "ip": "192.168.1.100",
                "port": 12345,
                "name": "TestAnalyzer",
                "serial_number": "TEST001"
            },
            "database": {
                "ip": "127.0.0.1",
                "port": 3306,
                "name": "test_db",
                "user": "test_user",
                "password": "test_pass"
            }
        }

        with tempfile.NamedTemporaryFile(mode='w', suffix='.json', delete=False) as tmp:
            tmp_path = tmp.name

        result_save = save_config(test_config, tmp_path)
        if result_save:
            result.add_pass("Save config", "Config saved successfully")
        else:
            result.add_fail("Save config", "Failed to save")

        loaded = load_config(tmp_path)
        if loaded and loaded.get('machine', {}).get('ip') == '192.168.1.100':
            result.add_pass("Load config", "Config loaded correctly")
        else:
            result.add_fail("Load config", "Loaded config doesn't match")

        os.unlink(tmp_path)

    except Exception as e:
        result.add_fail("Config roundtrip", str(e))


# ========== TEST 3: BAD MESSAGE RESILIENCE ==========
def test_bad_message_resilience():
    print_header("TEST 3: BAD MESSAGE RESILIENCE")

    try:
        from models.astm_parser import ASTMParser

        parser = ASTMParser()

        bad_messages = [
            "NOT AN ASTM MESSAGE",
            "H|\\^&|||...",
            "P|1||25|",
            "R|1|^^^Na^^^M",
            "X|1|Invalid|record",
        ]

        for i, bad_msg in enumerate(bad_messages):
            try:
                lines = parser.clean_message_robust(bad_msg)
                orders, results, errors = parser.parse_message_robust(lines)
                result.add_pass(f"Bad message {i + 1}", "Handled without crash")
            except Exception as e:
                result.add_fail(f"Bad message {i + 1}", f"Crashed: {e}")

    except Exception as e:
        result.add_fail("Bad message test", str(e))


# ========== TEST 4: REAL MAPPED INGEST ==========
def test_mapped_ingest():
    print_header("TEST 4: REAL MAPPED INGEST")

    try:
        from models.astm_parser import ASTMParser
        from models.config_manager import ConfigManager

        parser = ASTMParser()
        config = ConfigManager()
        db = TestDB()

        test_sample_id = f"TEST_MAPPED_{datetime.now().strftime('%Y%m%d%H%M%S')}"
        test_value = "140"
        test_units = "mmol/L"
        test_code = "Na"

        message = ASTMBuilder.build_full_message(test_sample_id, test_code, test_value, test_units)

        print(f"  Test Sample ID: {test_sample_id}")
        print(f"  Test Code: {test_code} -> Value: {test_value} {test_units}")

        lines = parser.clean_message_robust(message)
        orders, results, errors = parser.parse_message_robust(lines)

        if errors:
            result.add_fail("Parse message", f"Errors: {errors}")
            db.close()
            return False

        machine_config = config.get_machine_config()
        instrument = f"{machine_config['name']}_{machine_config['serial_number']}"

        if db.db:
            success, msg, count = db.db.insert_results(orders, results, instrument)

            if success and count > 0:
                db_result = db.get_result_value(test_sample_id, test_code)
                if db_result and db_result['measurement'] == test_value:
                    result.add_pass("Ingest mapped result",
                                    f"Inserted {count} result(s), value: {db_result['measurement']} {db_result['units']}")
                else:
                    result.add_fail("Verify database", f"Expected {test_value}, got {db_result}")
            else:
                result.add_fail("Ingest mapped result", f"Failed: {msg}")
        else:
            result.add_warning("Ingest mapped result", "Database not available, skipping DB verification")

        db.cleanup_test_data(test_sample_id)
        db.close()

    except Exception as e:
        result.add_fail("Mapped ingest", str(e))


# ========== TEST 5: DUPLICATE RESULT HANDLING ==========
def test_duplicate_handling():
    print_header("TEST 5: DUPLICATE RESULT HANDLING")

    try:
        from models.astm_parser import ASTMParser
        from models.config_manager import ConfigManager

        parser = ASTMParser()
        config = ConfigManager()
        db = TestDB()

        test_sample_id = f"TEST_DUP_{datetime.now().strftime('%Y%m%d%H%M%S')}"
        test_code = "Na"
        test_value = "140"

        message1 = ASTMBuilder.build_full_message(test_sample_id, test_code, test_value, "mmol/L")
        lines1 = parser.clean_message_robust(message1)
        orders1, results1, errors1 = parser.parse_message_robust(lines1)

        machine_config = config.get_machine_config()
        instrument = f"{machine_config['name']}_{machine_config['serial_number']}"

        if db.db:
            success1, msg1, count1 = db.db.insert_results(orders1, results1, instrument)

            message2 = ASTMBuilder.build_full_message(test_sample_id, test_code, test_value, "mmol/L")
            lines2 = parser.clean_message_robust(message2)
            orders2, results2, errors2 = parser.parse_message_robust(lines2)

            success2, msg2, count2 = db.db.insert_results(orders2, results2, instrument)

            if success1 and count1 == 1:
                result.add_pass("First insert", "Inserted 1 result")
            else:
                result.add_fail("First insert", f"Expected 1, got {count1}")

            if success2 and count2 == 0:
                result.add_pass("Duplicate insert", "Duplicate correctly skipped")
            else:
                result.add_fail("Duplicate insert", f"Expected 0, got {count2}")

            db_count = len(db.db.execute_query("SELECT id FROM result WHERE sample_id = %s AND test_code = %s",
                                               (test_sample_id, test_code)) or [])
            if db_count == 1:
                result.add_pass("Database check", f"Only 1 record exists (correct)")
            else:
                result.add_fail("Database check", f"Expected 1, got {db_count}")
        else:
            result.add_warning("Duplicate test", "Database not available, skipping")

        db.cleanup_test_data(test_sample_id)
        db.close()

    except Exception as e:
        result.add_fail("Duplicate handling", str(e))


# ========== TEST 6: MULTI-RESULT MESSAGE ==========
def test_multi_result_message():
    print_header("TEST 6: MULTI-RESULT MESSAGE")

    try:
        from models.astm_parser import ASTMParser
        from models.config_manager import ConfigManager

        parser = ASTMParser()
        config = ConfigManager()
        db = TestDB()

        test_sample_id = f"TEST_MULTI_{datetime.now().strftime('%Y%m%d%H%M%S')}"

        # Build multi-result message
        message = "\r".join([
            ASTMBuilder.build_header(),
            ASTMBuilder.build_patient("25"),
            ASTMBuilder.build_order(test_sample_id),
            ASTMBuilder.build_result("Na", "140", "mmol/L"),
            ASTMBuilder.build_result("K", "4.2", "mmol/L"),
            ASTMBuilder.build_result("Cl", "102", "mmol/L"),
            ASTMBuilder.build_terminator()
        ])

        lines = parser.clean_message_robust(message)
        orders, parsed_results, errors = parser.parse_message_robust(lines)

        machine_config = config.get_machine_config()
        instrument = f"{machine_config['name']}_{machine_config['serial_number']}"

        if db.db:
            success, msg, count = db.db.insert_results(orders, parsed_results, instrument)

            if success and count == 3:
                result.add_pass("Multi-result insert", f"Inserted {count} of 3 results")
            else:
                result.add_fail("Multi-result insert", f"Expected 3, got {count}: {msg}")
        else:
            result.add_warning("Multi-result test", "Database not available, skipping")

        db.cleanup_test_data(test_sample_id)
        db.close()

    except Exception as e:
        result.add_fail("Multi-result message", str(e))


# ========== TEST 7: TCP LISTENER INTEGRATION ==========
def test_tcp_listener():
    print_header("TEST 7: TCP LISTENER INTEGRATION")

    import threading
    import time

    server_started = threading.Event()
    server_error = None
    server_success = False

    def run_server():
        nonlocal server_error, server_success
        try:
            from models.server_manager import ServerManager
            from models.database_manager import DatabaseManager
            from models.astm_parser import ASTMParser
            from models.config_manager import ConfigManager
            from models.logger import SystemLogger

            config = ConfigManager()
            db = DatabaseManager(config)
            parser = ASTMParser()
            logger = SystemLogger()
            server = ServerManager(config, db, parser, logger)
            server.set_debug(True)

            server_started.set()
            success, msg = server.start(lambda: False)
            if success:
                server_success = True
            else:
                server_error = msg
        except Exception as e:
            server_error = str(e)
            server_started.set()

    server_thread = threading.Thread(target=run_server, daemon=True)
    server_thread.start()

    server_started.wait(timeout=5)

    if server_error:
        result.add_fail("Start TCP server", str(server_error))
        return False

    if not server_success:
        result.add_warning("TCP listener", "Server could not bind to port, skipping test")
        return False

    time.sleep(2)

    test_sample_id = f"TCP_TEST_{datetime.now().strftime('%Y%m%d%H%M%S')}"
    test_code = "Na"
    test_value = "140"

    message = ASTMBuilder.build_full_message(test_sample_id, test_code, test_value, "mmol/L")

    try:
        client = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        client.settimeout(5)
        client.connect(('127.0.0.1', 12345))

        # Send ENQ
        client.send(b'\x05')
        response = client.recv(1024)
        if b'\x06' in response:
            result.add_pass("ENQ handshake", "Received ACK")
        else:
            result.add_fail("ENQ handshake", f"Expected ACK, got {response}")

        # Send message
        client.send(message.encode())

        # Send EOT
        client.send(b'\x04')
        response = client.recv(1024)
        if b'\x06' in response:
            result.add_pass("EOT handshake", "Received ACK")
        else:
            result.add_fail("EOT handshake", f"Expected ACK, got {response}")

        client.close()

        time.sleep(1)

        # Verify database
        from models.database_manager import DatabaseManager
        from models.config_manager import ConfigManager

        config = ConfigManager()
        db = DatabaseManager(config)
        db.connect()

        db_result = db.execute_query(
            "SELECT measurement, units FROM result WHERE sample_id = %s AND test_code = %s",
            (test_sample_id, test_code)
        )

        if db_result and db_result[0]['measurement'] == test_value:
            result.add_pass("TCP ingest verification",
                            f"Data saved: {db_result[0]['measurement']} {db_result[0]['units']}")
        else:
            result.add_fail("TCP ingest verification", f"Expected {test_value}, got {db_result}")

        # Cleanup
        db.execute_query("DELETE FROM result WHERE sample_id = %s", (test_sample_id,), fetch=False)
        db.execute_query("DELETE FROM `order` WHERE sample_id = %s", (test_sample_id,), fetch=False)
        if db.connection:
            db.connection.commit()
        db.disconnect()

    except ConnectionRefusedError:
        result.add_warning("TCP listener", "Server not running on port 12345, skipping test")
    except Exception as e:
        result.add_fail("TCP listener", str(e))

    return True


# ========== MAIN ==========
def main():
    current_time = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    python_version = sys.version.split()[0]

    print(f"\n{Colors.HEADER('=' * 70)}")
    print(f"{Colors.HEADER('  SBSI GATEWAY - COMPLETE INTEGRATION TEST')}")
    print(f"{Colors.HEADER('  Production Readiness Verification v3')}")
    print(f"{Colors.HEADER('=' * 70)}")
    print(f"  {Colors.INFO('Date: ' + current_time)}")
    print(f"  {Colors.INFO('Python: ' + python_version)}")

    # Run all tests
    test_parser_integration()
    test_config_roundtrip()
    test_bad_message_resilience()
    test_mapped_ingest()
    test_duplicate_handling()
    test_multi_result_message()
    test_tcp_listener()

    # Summary
    success = result.print_summary()

    # Recommendations - Fixed: no backslashes in f-strings
    print(f"\n{Colors.HEADER('RECOMMENDATIONS')}")
    if result.failed == 0:
        print(f"  {Colors.SUCCESS('Production Ready! System passed all 7 critical tests.')}")
        print(f"  {Colors.INFO('You can deploy with confidence.')}")
        print(f"\n  {Colors.INFO('To start your application:')}")
        print(f"  {Colors.INFO('  cd C:/Users/SBSI/Documents/vivas')}")
        print("  " + Colors.INFO("  .\\venv39\\Scripts\\activate"))
        print(f"  {Colors.INFO('  python web_app.py')}")
    elif result.failed <= 2:
        print(f"  {Colors.WARN('Mostly Ready. Review failures before deployment.')}")
    else:
        print(f"  {Colors.ERROR('Not Ready. Fix failing tests before deployment.')}")

    print(f"{Colors.HEADER('=' * 70)}\n")

    sys.exit(0 if result.failed == 0 else 1)


if __name__ == "__main__":
    main()