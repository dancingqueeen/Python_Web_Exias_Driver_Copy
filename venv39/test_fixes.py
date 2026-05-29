#!/usr/bin/env python
"""
SBSI Gateway - Complete Database Diagnostic Tool
Tests every possible database issue
"""

import mysql.connector
from mysql.connector import Error
import sys
import os
import time
import socket
from datetime import datetime
import json


class DatabaseDiagnostic:
    """Complete database diagnostic tool"""

    def __init__(self):
        self.results = {
            'timestamp': datetime.now().strftime('%Y-%m-%d %H:%M:%S'),
            'tests': [],
            'errors': [],
            'warnings': [],
            'passed': 0,
            'failed': 0
        }
        self.config = self.load_config()

    def print_header(self, text):
        """Print formatted header"""
        print(f"\n{'=' * 60}")
        print(f" 🔍 {text}")
        print(f"{'=' * 60}")

    def print_test(self, name, status, message="", time_ms=None):
        """Print test result"""
        if status == "PASS":
            icon = "✅"
            color = '\033[92m'
            self.results['passed'] += 1
        elif status == "FAIL":
            icon = "❌"
            color = '\033[91m'
            self.results['failed'] += 1
            if message:
                self.results['errors'].append(f"{name}: {message}")
        elif status == "WARN":
            icon = "⚠️ "
            color = '\033[93m'
            self.results['warnings'].append(f"{name}: {message}")
        else:
            icon = "ℹ️ "
            color = '\033[94m'

        reset = '\033[0m'
        time_str = f" [{time_ms:.0f}ms]" if time_ms else ""
        print(f"  {color}{icon} {name:<40}{reset}{time_str}")
        if message and status not in ["PASS", "INFO"]:
            print(f"     → {message}")

        self.results['tests'].append({
            'name': name,
            'status': status,
            'message': message,
            'time_ms': time_ms
        })

    def load_config(self):
        """Load database configuration"""
        config_path = os.path.join(os.path.dirname(__file__), 'configurations', 'config.txt')
        try:
            with open(config_path, 'r') as f:
                config = json.load(f)
                return config.get('database', {})
        except:
            return {
                'ip': '127.0.0.1',
                'port': 3307,
                'user': 'root',
                'password': 'SBS!.Wisdom',
                'name': 'machine_data'
            }

    def test_basic_connectivity(self):
        """Test 1: Basic network connectivity"""
        self.print_header("TEST 1: BASIC NETWORK CONNECTIVITY")

        # Test 1.1: Ping the host
        start = time.time()
        try:
            response = os.system(f"ping -n 1 {self.config['ip']} > nul")
            elapsed = (time.time() - start) * 1000
            if response == 0:
                self.print_test("Ping to database host", "PASS", time_ms=elapsed)
            else:
                self.print_test("Ping to database host", "FAIL", "Host unreachable", elapsed)
        except Exception as e:
            self.print_test("Ping to database host", "WARN", str(e))

        # Test 1.2: Test port connectivity
        start = time.time()
        try:
            sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            sock.settimeout(3)
            result = sock.connect_ex((self.config['ip'], self.config['port']))
            sock.close()
            elapsed = (time.time() - start) * 1000
            if result == 0:
                self.print_test(f"Port {self.config['port']} connectivity", "PASS", time_ms=elapsed)
            else:
                self.print_test(f"Port {self.config['port']} connectivity", "FAIL",
                                f"Port not reachable (error: {result})", elapsed)
        except Exception as e:
            self.print_test(f"Port {self.config['port']} connectivity", "FAIL", str(e))

    def test_mysql_connection(self):
        """Test 2: MySQL connection with various methods"""
        self.print_header("TEST 2: MYSQL CONNECTION TESTS")

        # Test 2.1: Basic connection
        start = time.time()
        try:
            conn = mysql.connector.connect(
                host=self.config['ip'],
                port=self.config['port'],
                user=self.config['user'],
                password=self.config['password'],
                connection_timeout=5
            )
            elapsed = (time.time() - start) * 1000
            conn.close()
            self.print_test("Basic MySQL connection", "PASS", time_ms=elapsed)
        except Error as e:
            elapsed = (time.time() - start) * 1000
            self.print_test("Basic MySQL connection", "FAIL", str(e), elapsed)

        # Test 2.2: Connection with database
        start = time.time()
        try:
            conn = mysql.connector.connect(
                host=self.config['ip'],
                port=self.config['port'],
                user=self.config['user'],
                password=self.config['password'],
                database=self.config['name'],
                connection_timeout=5
            )
            elapsed = (time.time() - start) * 1000
            conn.close()
            self.print_test(f"Connect to database '{self.config['name']}'", "PASS", time_ms=elapsed)
        except Error as e:
            elapsed = (time.time() - start) * 1000
            self.print_test(f"Connect to database '{self.config['name']}'", "FAIL", str(e), elapsed)

        # Test 2.3: Alternative connection methods
        hosts = ['127.0.0.1', 'localhost', '::1']
        for host in hosts:
            if host == self.config['ip']:
                continue
            start = time.time()
            try:
                conn = mysql.connector.connect(
                    host=host,
                    port=self.config['port'],
                    user=self.config['user'],
                    password=self.config['password'],
                    connection_timeout=3
                )
                elapsed = (time.time() - start) * 1000
                conn.close()
                self.print_test(f"Connect via {host}", "PASS", time_ms=elapsed)
            except:
                pass

    def test_database_structure(self):
        """Test 3: Database structure and tables"""
        self.print_header("TEST 3: DATABASE STRUCTURE")

        try:
            conn = mysql.connector.connect(
                host=self.config['ip'],
                port=self.config['port'],
                user=self.config['user'],
                password=self.config['password'],
                database=self.config['name']
            )
            cursor = conn.cursor()

            # Test 3.1: List all tables
            cursor.execute("SHOW TABLES")
            tables = cursor.fetchall()
            table_list = [t[0] for t in tables]
            self.print_test(f"Tables found", "INFO", f"Found {len(tables)} tables: {', '.join(table_list)}")

            # Test 3.2: Check required tables
            required_tables = ['order', 'result', 'specimen']
            for table in required_tables:
                if table in table_list:
                    # Get row count
                    cursor.execute(f"SELECT COUNT(*) FROM `{table}`")
                    count = cursor.fetchone()[0]
                    self.print_test(f"Table '{table}'", "PASS", f"{count} records")
                else:
                    self.print_test(f"Table '{table}'", "FAIL", "MISSING")

            # Test 3.3: Check order table structure
            if 'order' in table_list:
                cursor.execute("DESCRIBE `order`")
                columns = cursor.fetchall()
                col_names = [c[0] for c in columns]
                self.print_test("Order table columns", "INFO", f"{len(columns)} columns")

                # Check critical columns
                critical = ['id', 'sample_id', 'patient_name', 'status']
                missing = [c for c in critical if c not in col_names]
                if not missing:
                    self.print_test("Critical columns in order", "PASS")
                else:
                    self.print_test("Critical columns in order", "WARN", f"Missing: {missing}")

            # Test 3.4: Check result table structure
            if 'result' in table_list:
                cursor.execute("DESCRIBE result")
                columns = cursor.fetchall()
                col_names = [c[0] for c in columns]
                self.print_test("Result table columns", "INFO", f"{len(columns)} columns")

                critical = ['id', 'sample_id', 'test_code', 'measurement', 'order_no']
                missing = [c for c in critical if c not in col_names]
                if not missing:
                    self.print_test("Critical columns in result", "PASS")
                else:
                    self.print_test("Critical columns in result", "WARN", f"Missing: {missing}")

            # Test 3.5: Check specimen table
            if 'specimen' in table_list:
                cursor.execute("SELECT COUNT(*) FROM specimen")
                count = cursor.fetchone()[0]
                self.print_test("Specimen table", "PASS", f"{count} mappings")

                # Show sample mappings
                if count > 0:
                    cursor.execute("SELECT channel, test_code, instrument FROM specimen LIMIT 5")
                    samples = cursor.fetchall()
                    self.print_test("Sample mappings", "INFO",
                                    f"e.g. {', '.join([f'{s[0]}→{s[1]}' for s in samples])}")
            else:
                self.print_test("Specimen table", "FAIL", "MISSING - This will cause errors!")

            cursor.close()
            conn.close()

        except Error as e:
            self.print_test("Database structure test", "FAIL", str(e))

    def test_permissions(self):
        """Test 4: User permissions"""
        self.print_header("TEST 4: USER PERMISSIONS")

        try:
            conn = mysql.connector.connect(
                host=self.config['ip'],
                port=self.config['port'],
                user=self.config['user'],
                password=self.config['password'],
                database=self.config['name']
            )
            cursor = conn.cursor()

            # Test 4.1: SELECT permission
            try:
                start = time.time()
                cursor.execute("SELECT 1")
                elapsed = (time.time() - start) * 1000
                self.print_test("SELECT permission", "PASS", time_ms=elapsed)
            except Error as e:
                self.print_test("SELECT permission", "FAIL", str(e))

            # Test 4.2: INSERT permission
            if 'specimen' in [t[0] for t in cursor.execute("SHOW TABLES") or []]:
                try:
                    start = time.time()
                    cursor.execute("INSERT INTO specimen (id) VALUES (999999) ON DUPLICATE KEY UPDATE id=id")
                    elapsed = (time.time() - start) * 1000
                    self.print_test("INSERT permission", "PASS", time_ms=elapsed)
                except Error as e:
                    self.print_test("INSERT permission", "FAIL", str(e))

            # Test 4.3: UPDATE permission
            try:
                start = time.time()
                cursor.execute("UPDATE `order` SET status=status WHERE 1=0")
                elapsed = (time.time() - start) * 1000
                self.print_test("UPDATE permission", "PASS", time_ms=elapsed)
            except Error as e:
                self.print_test("UPDATE permission", "FAIL", str(e))

            # Test 4.4: DELETE permission
            try:
                start = time.time()
                cursor.execute("DELETE FROM `order` WHERE 1=0")
                elapsed = (time.time() - start) * 1000
                self.print_test("DELETE permission", "PASS", time_ms=elapsed)
            except Error as e:
                self.print_test("DELETE permission", "FAIL", str(e))

            cursor.close()
            conn.close()

        except Error as e:
            self.print_test("Permission tests", "FAIL", str(e))

    def test_data_integrity(self):
        """Test 5: Data integrity"""
        self.print_header("TEST 5: DATA INTEGRITY")

        try:
            conn = mysql.connector.connect(
                host=self.config['ip'],
                port=self.config['port'],
                user=self.config['user'],
                password=self.config['password'],
                database=self.config['name']
            )
            cursor = conn.cursor(dictionary=True)

            # Test 5.1: Check for orphaned results
            cursor.execute("""
                SELECT COUNT(*) as count FROM result r 
                LEFT JOIN `order` o ON r.order_no = o.id 
                WHERE o.id IS NULL
            """)
            orphaned = cursor.fetchone()['count']
            if orphaned == 0:
                self.print_test("Orphaned results", "PASS")
            else:
                self.print_test("Orphaned results", "WARN", f"Found {orphaned} results with no parent order")

            # Test 5.2: Check for duplicate sample_ids
            cursor.execute("""
                SELECT sample_id, COUNT(*) as count 
                FROM `order` 
                GROUP BY sample_id 
                HAVING count > 1
            """)
            duplicates = cursor.fetchall()
            if not duplicates:
                self.print_test("Duplicate sample_ids", "PASS")
            else:
                self.print_test("Duplicate sample_ids", "WARN", f"Found {len(duplicates)} duplicates")

            # Test 5.3: Check recent data
            cursor.execute("""
                SELECT COUNT(*) as count FROM result 
                WHERE date >= DATE_SUB(NOW(), INTERVAL 7 DAY)
            """)
            recent = cursor.fetchone()['count']
            self.print_test("Recent results (7 days)", "INFO", f"{recent} records")

            cursor.close()
            conn.close()

        except Error as e:
            self.print_test("Data integrity tests", "FAIL", str(e))

    def test_performance(self):
        """Test 6: Performance benchmarks"""
        self.print_header("TEST 6: PERFORMANCE BENCHMARKS")

        try:
            conn = mysql.connector.connect(
                host=self.config['ip'],
                port=self.config['port'],
                user=self.config['user'],
                password=self.config['password'],
                database=self.config['name']
            )
            cursor = conn.cursor()

            # Test 6.1: Simple query speed
            times = []
            for i in range(5):
                start = time.time()
                cursor.execute("SELECT 1")
                cursor.fetchall()
                times.append((time.time() - start) * 1000)
            avg_time = sum(times) / len(times)
            status = "PASS" if avg_time < 10 else "WARN" if avg_time < 50 else "FAIL"
            self.print_test(f"Average query time", status, f"{avg_time:.1f}ms")

            # Test 6.2: Connection speed
            start = time.time()
            test_conn = mysql.connector.connect(
                host=self.config['ip'],
                port=self.config['port'],
                user=self.config['user'],
                password=self.config['password'],
                database=self.config['name'],
                connection_timeout=3
            )
            conn_time = (time.time() - start) * 1000
            test_conn.close()
            status = "PASS" if conn_time < 100 else "WARN" if conn_time < 500 else "FAIL"
            self.print_test(f"Connection time", status, f"{conn_time:.1f}ms")

            cursor.close()
            conn.close()

        except Error as e:
            self.print_test("Performance tests", "FAIL", str(e))

    def test_connection_pool(self):
        """Test 7: Connection pool stress test"""
        self.print_header("TEST 7: CONNECTION POOL TEST")

        connections = []
        try:
            # Try to open multiple connections
            start = time.time()
            for i in range(10):
                conn = mysql.connector.connect(
                    host=self.config['ip'],
                    port=self.config['port'],
                    user=self.config['user'],
                    password=self.config['password'],
                    database=self.config['name'],
                    connection_timeout=3
                )
                connections.append(conn)
                self.print_test(f"Connection {i + 1}/10", "PASS", f"Opened")

            elapsed = (time.time() - start) * 1000
            self.print_test(f"Opened {len(connections)} connections", "PASS", f"{elapsed:.0f}ms")

        except Error as e:
            self.print_test("Multiple connections", "FAIL", f"Failed after {len(connections)} connections: {e}")
        finally:
            for conn in connections:
                try:
                    conn.close()
                except:
                    pass

    def run_all_tests(self):
        """Run all diagnostic tests"""
        print(f"\n{'=' * 60}")
        print(f"🏥 SBSI GATEWAY - COMPLETE DATABASE DIAGNOSTIC")
        print(f"{'=' * 60}")
        print(f"Timestamp: {self.results['timestamp']}")
        print(f"Database: {self.config['name']} @ {self.config['ip']}:{self.config['port']}")
        print(f"User: {self.config['user']}")
        print(f"{'=' * 60}")

        # Run all tests
        self.test_basic_connectivity()
        self.test_mysql_connection()
        self.test_database_structure()
        self.test_permissions()
        self.test_data_integrity()
        self.test_performance()
        self.test_connection_pool()

        # Print summary
        print(f"\n{'=' * 60}")
        print(f"📊 DIAGNOSTIC SUMMARY")
        print(f"{'=' * 60}")
        print(f"  ✅ Passed: {self.results['passed']}")
        print(f"  ❌ Failed: {self.results['failed']}")
        print(f"  ⚠️  Warnings: {len(self.results['warnings'])}")

        if self.results['errors']:
            print(f"\n❌ ERRORS FOUND:")
            for error in self.results['errors']:
                print(f"  • {error}")

        if self.results['warnings']:
            print(f"\n⚠️  WARNINGS:")
            for warning in self.results['warnings']:
                print(f"  • {warning}")

        if self.results['failed'] == 0 and not self.results['errors']:
            print(f"\n✅ DATABASE IS HEALTHY! No errors found.")
        else:
            print(f"\n🔧 Fix the errors above before running the application.")

        print(f"\n{'=' * 60}")

        # Save report
        report_file = f"db_diagnostic_{datetime.now().strftime('%Y%m%d_%H%M%S')}.json"
        with open(report_file, 'w') as f:
            json.dump(self.results, f, indent=2)
        print(f"📄 Full report saved to: {report_file}")

        return self.results['failed'] == 0


if __name__ == "__main__":
    # Fix Windows console encoding
    if sys.platform == 'win32':
        import codecs

        sys.stdout = codecs.getwriter('utf-8')(sys.stdout.buffer, 'strict')

    diagnostic = DatabaseDiagnostic()
    success = diagnostic.run_all_tests()

    print(f"\nPress Enter to exit...")
    input()