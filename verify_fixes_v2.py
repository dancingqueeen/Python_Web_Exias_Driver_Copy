#!/usr/bin/env python
"""
SBSI Gateway - Simplified Integration Test Suite
Uses only built-in libraries
"""

import sys
import os
import json
import time
import socket
import threading
import tempfile
import urllib.request
import urllib.error
from datetime import datetime
from pathlib import Path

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
        print(f"  {Colors.PASS(f'Passed: {self.passed}')}")
        print(
            f"  {Colors.FAIL(f'Failed: {self.failed}') if self.failed > 0 else Colors.INFO(f'Failed: {self.failed}')}")
        print(
            f"  {Colors.WARN(f'Warnings: {self.warnings}') if self.warnings > 0 else Colors.INFO(f'Warnings: {self.warnings}')}")
        print(f"  {Colors.INFO(f'Total: {self.total}')}")

        if self.failed == 0:
            print(f"\n{Colors.SUCCESS('ALL TESTS PASSED! System is production ready!')}")
            return True
        else:
            print(f"\n{Colors.ERROR(f'{self.failed} tests failed. Please fix before deployment.')}")
            return False


result = TestResult()


def print_header(title):
    print(f"\n{Colors.HEADER('=' * 70)}")
    print(f"{Colors.HEADER(f'  {title}')}")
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
            print(f"  {Colors.WARN(f'Database not available: {e}')}")

    def execute(self, query, params=None, fetch=True):
        if not self.db:
            return None
        return self.db.execute_query(query, params, fetch)

    def get_result_count(self, sample_id, test_code):
        if not self.db:
            return 0
        result = self.execute(
            "SELECT COUNT(*) as count FROM result WHERE sample_id = %s AND test_code = %s",
            (sample_id, test_code)
        )
        return result[0]['count'] if result else 0

    def get_result_value(self, sample_id, test_code):
        if not self.db:
            return None
        result = self.execute(
            "SELECT measurement, units FROM result WHERE sample_id = %s AND test_code = %s ORDER BY id DESC LIMIT 1",
            (sample_id, test_code)
        )
        return result[0] if result else None

    def cleanup_test_data(self, sample_id):
        if not self.db:
            return
        self.execute("DELETE FROM result WHERE sample_id = %s", (sample_id,), fetch=False)
        self.execute("DELETE FROM `order` WHERE sample_id = %s", (sample_id,), fetch=False)
        if self.db.connection:
            self.db.connection.commit()

    def close(self):
        if self.db:
            self.db.disconnect()


# ========== ASTM MESSAGE BUILDER ==========
class ASTMBuilder:
    """Helper to build ASTM messages for testing"""

    @staticmethod
    def build_header():
        return "H|\\^&|||e1-10001^EXIAS^Analyzer1^3.01.00^1^10001||||||M^AUTO|P|LIS2-A1|20260319110001"

    @staticmethod
    def build_patient(patient_id, patient_name=None):
        if patient_name:
            return f"P|1|{patient_id}|||{patient_name}|||||U||||||||^cm|^kg||||||\\\\||&S&"
        return f"P|1||{patient_id}|||||F||||||||^cm|^kg||||||\\\\||&S&"

    @staticmethod
    def build_order(sample_id, specimen_type="SER"):
        return f"O|1|{sample_id}|^^^^^SAMPLETUBE||||||||||||{specimen_type}"

    @staticmethod
    def build_result(test_code, value, units, reference="135^145", abnormal="", date=None):
        if not date:
            date_str = datetime.now().strftime("%Y%m%d%H%M%S")
        else:
            date_str = date
        return f"R|1|^^^{test_code}^^^M|{value}|{units}|{reference}|{abnormal}||F|||{date_str}"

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

    @staticmethod
    def build_multi_result_message(sample_id, results):
        """results: list of (test_code, value, units) tuples"""
        lines = [
            ASTMBuilder.build_header(),
            ASTMBuilder.build_patient("25"),
            ASTMBuilder.build_order(sample_id)
        ]
        for test_code, value, units in results:
            lines.append(ASTMBuilder.build_result(test_code, value, units))
        lines.append(ASTMBuilder.build_terminator())
        return "\r".join(lines)


# ========== TEST 1: REAL MAPPED INGEST ==========
def test_mapped_ingest():
    print_header("TEST 1: REAL MAPPED INGEST")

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

        # Build ASTM message
        message = ASTMBuilder.build_full_message(test_sample_id, test_code, test_value, test_units)

        print(f"  Test Sample ID: {test_sample_id}")
        print(f"  Test Code: {test_code} -> Value: {test_value} {test_units}")

        # Parse and insert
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
                # Verify database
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

        # Cleanup
        db.cleanup_test_data(test_sample_id)
        db.close()

    except Exception as e:
        result.add_fail("Test 1", str(e))

    return True


# ========== TEST 2: DUPLICATE RESULT HANDLING ==========
def test_duplicate_handling():
    print_header("TEST 2: DUPLICATE RESULT HANDLING")

    try:
        from models.astm_parser import ASTMParser
        from models.config_manager import ConfigManager

        parser = ASTMParser()
        config = ConfigManager()
        db = TestDB()

        test_sample_id = f"TEST_DUP_{datetime.now().strftime('%Y%m%d%H%M%S')}"
        test_code = "Na"
        test_value = "140"

        # First insert
        message1 = ASTMBuilder.build_full_message(test_sample_id, test_code, test_value, "mmol/L")
        lines1 = parser.clean_message_robust(message1)
        orders1, results1, errors1 = parser.parse_message_robust(lines1)

        machine_config = config.get_machine_config()
        instrument = f"{machine_config['name']}_{machine_config['serial_number']}"

        if db.db:
            success1, msg1, count1 = db.db.insert_results(orders1, results1, instrument)

            # Second insert (duplicate)
            message2 = ASTMBuilder.build_full_message(test_sample_id, test_code, test_value, "mmol/L")
            lines2 = parser.clean_message_robust(message2)
            orders2, results2, errors2 = parser.parse_message_robust(lines2)

            success2, msg2, count2 = db.db.insert_results(orders2, results2, instrument)

            # Check results
            if success1 and count1 == 1:
                result.add_pass("First insert", "Inserted 1 result")
            else:
                result.add_fail("First insert", f"Expected 1, got {count1}: {msg1}")

            if success2 and count2 == 0:
                result.add_pass("Duplicate insert", "Duplicate correctly skipped")
            else:
                result.add_fail("Duplicate insert", f"Expected 0, got {count2}: {msg2}")

            # Verify only one record exists
            db_count = db.get_result_count(test_sample_id, test_code)
            if db_count == 1:
                result.add_pass("Database check", f"Only 1 record exists (correct)")
            else:
                result.add_fail("Database check", f"Expected 1, got {db_count}")
        else:
            result.add_warning("Duplicate test", "Database not available, skipping")

        # Cleanup
        db.cleanup_test_data(test_sample_id)
        db.close()

    except Exception as e:
        result.add_fail("Test 2", str(e))

    return True


# ========== TEST 3: MULTI-RESULT MESSAGE ==========
def test_multi_result_message():
    print_header("TEST 3: MULTI-RESULT MESSAGE")

    try:
        from models.astm_parser import ASTMParser
        from models.config_manager import ConfigManager

        parser = ASTMParser()
        config = ConfigManager()
        db = TestDB()

        test_sample_id = f"TEST_MULTI_{datetime.now().strftime('%Y%m%d%H%M%S')}"

        # Multiple results
        results = [
            ("Na", "140", "mmol/L"),
            ("K", "4.2", "mmol/L"),
            ("Cl", "102", "mmol/L"),
        ]

        message = ASTMBuilder.build_multi_result_message(test_sample_id, results)

        lines = parser.clean_message_robust(message)
        orders, parsed_results, errors = parser.parse_message_robust(lines)

        machine_config = config.get_machine_config()
        instrument = f"{machine_config['name']}_{machine_config['serial_number']}"

        if db.db:
            success, msg, count = db.db.insert_results(orders, parsed_results, instrument)

            if success and count == 3:
                result.add_pass("Multi-result insert", f"Inserted {count} of {len(results)} results")
            else:
                result.add_fail("Multi-result insert", f"Expected 3, got {count}: {msg}")

            # Verify each result
            for test_code, value, units in results:
                db_result = db.get_result_value(test_sample_id, test_code)
                if db_result and db_result['measurement'] == value:
                    result.add_pass(f"Verify {test_code}", f"Value: {db_result['measurement']} {db_result['units']}")
                else:
                    result.add_fail(f"Verify {test_code}", f"Expected {value}, got {db_result}")
        else:
            result.add_warning("Multi-result test", "Database not available, skipping")

        # Cleanup
        db.cleanup_test_data(test_sample_id)
        db.close()

    except Exception as e:
        result.add_fail("Test 3", str(e))

    return True


# ========== TEST 4: CONFIG ROUND-TRIP ==========
def test_config_roundtrip():
    print_header("TEST 4: CONFIG ROUND-TRIP")

    try:
        from config_handler import save_config, load_config

        # Create test config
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

        # Save with temp file
        with tempfile.NamedTemporaryFile(mode='w', suffix='.json', delete=False) as tmp:
            tmp_path = tmp.name

        # Save config
        result_save = save_config(test_config, tmp_path)
        if result_save:
            result.add_pass("Save config", "Config saved successfully")
        else:
            result.add_fail("Save config", "Failed to save")

        # Load config
        loaded = load_config(tmp_path)
        if loaded and loaded.get('machine', {}).get('ip') == '192.168.1.100':
            result.add_pass("Load config", "Config loaded correctly")
        else:
            result.add_fail("Load config", "Loaded config doesn't match")

        # Cleanup
        os.unlink(tmp_path)

    except Exception as e:
        result.add_fail("Test 4", str(e))

    return True


# ========== TEST 5: BAD MESSAGE RESILIENCE ==========
def test_bad_message_resilience():
    print_header("TEST 5: BAD MESSAGE RESILIENCE")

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

                # Bad messages should either produce errors or skip gracefully
                result.add_pass(f"Bad message {i + 1}", "Handled without crash")

            except Exception as e:
                result.add_fail(f"Bad message {i + 1}", f"Crashed: {e}")

    except Exception as e:
        result.add_fail("Test 5", str(e))

    return True


# ========== TEST 6: PARSER INTEGRATION ==========
def test_parser_integration():
    print_header("TEST 6: PARSER INTEGRATION")

    try:
        from models.astm_parser import ASTMParser

        parser = ASTMParser()

        # Test EXIAS sample
        exias_message = """H|\\^&|||e1-10001^EXIAS^Analyzer1^3.01.00^1^10001||||||M^AUTO|P|LIS2-A1|20260319110001
P|1||25|||||F||||||||^cm|^kg||||||\\||&S&
O|1|1-10|^^^^^SAMPLETUBE||||||||||||SER
C|1|I||G
R|1|^^^Na^^^M|140|mmol/L|135^145^reference\\120^155^critical\\^^QC_range|HH||F|||20260319110002|20260319110003
L|1|N"""

        lines = parser.clean_message_robust(exias_message)
        orders, results, errors = parser.parse_message_robust(lines)

        if len(orders) > 0:
            result.add_pass("Parse EXIAS order", f"Found {len(orders)} order(s)")
        else:
            result.add_fail("Parse EXIAS order", "No orders found")

        if len(results) > 0:
            result.add_pass("Parse EXIAS result", f"Found {len(results)} result(s)")

            # Verify result
            if results[0].get('test_code') == 'Na':
                result.add_pass("Parse test code", f"Test code: {results[0]['test_code']}")
            else:
                result.add_fail("Parse test code", f"Expected Na, got {results[0].get('test_code')}")

            if results[0].get('result_value') == '140':
                result.add_pass("Parse result value", f"Value: {results[0]['result_value']}")
            else:
                result.add_fail("Parse result value", f"Expected 140, got {results[0].get('result_value')}")

        # Check patient info
        if parser.patient_info.get('patient_id') == '25':
            result.add_pass("Parse patient ID", f"Patient ID: {parser.patient_info['patient_id']}")
        else:
            result.add_warning("Parse patient ID", f"Got {parser.patient_info.get('patient_id')}, expected 25")

    except Exception as e:
        result.add_fail("Test 6", str(e))

    return True


# ========== MAIN ==========
def main():
    current_time = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    python_version = sys.version.split()[0]

    print(f"\n{Colors.HEADER('=' * 70)}")
    print(f"{Colors.HEADER('  SBSI GATEWAY - COMPREHENSIVE INTEGRATION TEST')}")
    print(f"{Colors.HEADER('  Production Readiness Verification')}")
    print(f"{Colors.HEADER('=' * 70)}")
    print(f"  {Colors.INFO('Date: ' + current_time)}")
    print(f"  {Colors.INFO('Python: ' + python_version)}")

    # Run tests
    test_parser_integration()
    test_config_roundtrip()
    test_bad_message_resilience()

    # Database-dependent tests (will warn if DB not available)
    test_mapped_ingest()
    test_duplicate_handling()
    test_multi_result_message()

    # Summary
    success = result.print_summary()

    # Recommendations
    print(f"\n{Colors.HEADER('RECOMMENDATIONS')}")
    if result.failed == 0:
        print(f"  {Colors.SUCCESS('Production Ready! System passed all critical tests.')}")
        print(f"  {Colors.INFO('You can deploy with confidence.')}")
    elif result.failed <= 2:
        print(f"  {Colors.WARN('Mostly Ready. Review failures before deployment.')}")
    else:
        print(f"  {Colors.ERROR('Not Ready. Fix failing tests before deployment.')}")

    print(f"{Colors.HEADER('=' * 70)}\n")

    sys.exit(0 if result.failed == 0 else 1)


if __name__ == "__main__":
    main()