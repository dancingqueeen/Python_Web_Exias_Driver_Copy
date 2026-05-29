"""
Database Manager for SBSI Gateway Monitor
Aligned with your EXACT database schema - NO CHANGES to tables
"""

import mysql.connector
from mysql.connector import Error
from typing import Dict, Any, List, Optional, Tuple
from datetime import datetime
from models.base_model import BaseModel


class DatabaseManager(BaseModel):
    """Manages database connections with your exact schema"""

    def __init__(self, config_manager, logger=None):
        super().__init__()
        self.config_manager = config_manager
        if logger:
            self.logger = logger
        self.connection = None
        self.transaction_active = False
        self.log_info("DatabaseManager initialized")

    def connect(self) -> bool:
        """Establish database connection"""
        try:
            db_config = self.config_manager.get_database_config()

            self.connection = mysql.connector.connect(
                host=db_config['ip'],
                port=db_config['port'],
                user=db_config['user'],
                password=db_config['password'],
                database=db_config['name'],
                auth_plugin='mysql_native_password',
                connect_timeout=30,
                pool_name="sbsi_pool",
                pool_size=5,
                pool_reset_session=True,
                autocommit=False,
                use_pure=True,
                charset='utf8mb4'
            )

            self.log_info("Database connected successfully")
            return True

        except Error as e:
            self.log_error(f"Database connection error: {e}")
            return False

    def disconnect(self):
        """Close database connection"""
        if self.connection:
            try:
                if self.transaction_active:
                    self.rollback()
                self.connection.close()
                self.log_info("Database disconnected")
            except Exception as e:
                self.log_error(f"Error disconnecting: {e}")
            finally:
                self.connection = None
                self.transaction_active = False

    def begin_transaction(self) -> bool:
        """Begin a database transaction"""
        if not self.connection or not self.connection.is_connected():
            if not self.connect():
                return False
        self.transaction_active = True
        self.log_debug("Transaction started")
        return True

    def commit(self) -> bool:
        """Commit current transaction"""
        if not self.connection or not self.transaction_active:
            return False

        try:
            self.connection.commit()
            self.transaction_active = False
            self.log_debug("Transaction committed")
            return True
        except Error as e:
            self.log_error(f"Commit failed: {e}")
            return False

    def rollback(self) -> bool:
        """Rollback current transaction"""
        if not self.connection or not self.transaction_active:
            return False

        try:
            self.connection.rollback()
            self.transaction_active = False
            self.log_debug("Transaction rolled back")
            return True
        except Error as e:
            self.log_error(f"Rollback failed: {e}")
            return False

    def execute_query(self, query: str, params: tuple = None, fetch: bool = True) -> Optional[Any]:
        """Execute a single query"""
        cursor = None
        try:
            if not self.connection or not self.connection.is_connected():
                if not self.connect():
                    return None

            cursor = self.connection.cursor(dictionary=True)
            cursor.execute(query, params or ())

            query_type = query.strip().upper()

            if query_type.startswith('SELECT'):
                result = cursor.fetchall()
                self.log_debug(f"SELECT returned {len(result)} rows")
                return result

            elif query_type.startswith('INSERT'):
                self.connection.commit()
                last_id = cursor.lastrowid
                self.log_debug(f"INSERT executed, lastrowid: {last_id}")
                return last_id

            else:
                self.connection.commit()
                rowcount = cursor.rowcount
                self.log_debug(f"Query affected {rowcount} rows")
                return rowcount

        except Error as e:
            self.log_error(f"Query execution error: {e}")
            if self.connection:
                try:
                    self.connection.rollback()
                except:
                    pass
            return None
        finally:
            if cursor:
                cursor.close()

    def insert_results(self, orders: List[Dict], results: List[Dict], instrument: str) -> Tuple[bool, str, int]:
        """
        Insert parsed results using YOUR EXACT SCHEMA
        Only creates orders if results will actually be inserted
        Returns: (success, message, inserted_count)
        """
        cursor = None
        inserted_count = 0
        skipped_count = 0

        try:
            if not self.connection or not self.connection.is_connected():
                if not self.connect():
                    return False, "Database connection failed", 0

            self.begin_transaction()
            cursor = self.connection.cursor(dictionary=True)

            # First, check which results can be inserted (have mappings)
            valid_results = []
            for result in results:
                # Check specimen mapping
                cursor.execute(
                    "SELECT * FROM specimen WHERE channel = %s AND instrument = %s",
                    (result['test_code'], instrument)
                )
                mapping = cursor.fetchone()

                if mapping:
                    valid_results.append((result, mapping))
                else:
                    self.log_warning(f"Skipping {result['test_code']} - no mapping for instrument {instrument}")
                    skipped_count += 1

            # If no valid results, skip order creation entirely
            if not valid_results:
                self.log_warning(
                    f"No valid results for sample {orders[0]['sample_id'] if orders else 'unknown'}, skipping order")
                self.rollback()
                return True, f"No valid results found. {skipped_count} tests skipped due to missing specimen mappings", 0

            # Only proceed with order if we have valid results
            for order in orders:
                # Check if order exists
                cursor.execute(
                    "SELECT id FROM `order` WHERE sample_id = %s",
                    (order['sample_id'],)
                )
                existing = cursor.fetchone()

                if existing:
                    order_no = existing['id']
                    cursor.execute(
                        "UPDATE `order` SET status = 'DONE' WHERE id = %s",
                        (order_no,)
                    )
                    self.log_debug(f"Updated existing order: {order_no}")
                else:
                    # Insert new order only because we have valid results
                    cursor.execute(
                        """INSERT INTO `order` 
                           (status, sample_id, patient_id, patient_name, date, time, instrument, isIntegration) 
                           VALUES (%s, %s, %s, %s, %s, %s, %s, %s)""",
                        ("DONE", order['sample_id'], order['patient_id'],
                         order['patient_name'], order['date'], str(order['time']),
                         instrument, "1")
                    )
                    order_no = cursor.lastrowid
                    self.log_debug(f"Created new order: {order_no}")

                # Insert valid results
                for result, mapping in valid_results:
                    # Check for duplicate
                    cursor.execute(
                        """SELECT id FROM result 
                           WHERE sample_id = %s AND test_code = %s 
                           AND DATE(date) = CURDATE()""",
                        (result['sample_id'], mapping['test_code'])
                    )
                    if cursor.fetchone():
                        self.log_debug(f"Duplicate result for {result['test_code']} today, skipping")
                        continue

                    # Insert result
                    cursor.execute(
                        """INSERT INTO `result` 
                           (measurement, universal_id, units, order_no, test_code, 
                            sample_id, date, instrument, status, print_status,
                            patient_id, test_group, section, sub_section) 
                           VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)""",
                        (str(result['result_value']),
                         mapping['specimen'],
                         mapping['si_unit'],
                         order_no,
                         mapping['test_code'],
                         result['sample_id'],
                         result['date'],
                         instrument,
                         "0",
                         0,
                         order['patient_id'],
                         mapping.get('test_group', ''),
                         mapping.get('section', ''),
                         mapping.get('section', ''))
                    )
                    inserted_count += 1
                    self.log_debug(f"Inserted {result['test_code']} for {result['sample_id']}")

            self.commit()
            self.log_info(f"Transaction committed: {inserted_count} inserted, {skipped_count} skipped")

            if inserted_count > 0:
                return True, f"Success: {inserted_count} results inserted, {skipped_count} skipped", inserted_count
            else:
                return True, f"No valid results inserted. {skipped_count} tests skipped due to missing specimen mappings", inserted_count

        except Error as e:
            self.log_error(f"Database insertion error: {e}")
            self.rollback()
            return False, f"Database error: {str(e)}", inserted_count
        except Exception as e:
            self.log_error(f"Unexpected error: {e}")
            self.rollback()
            return False, f"Unexpected error: {str(e)}", inserted_count
        finally:
            if cursor:
                cursor.close()

    def delete_results(self, sample_ids: List[str]) -> Tuple[bool, str, int]:
        """Delete results by sample IDs"""
        if not sample_ids:
            return False, "No sample IDs provided", 0

        cursor = None
        try:
            if not self.connection or not self.connection.is_connected():
                if not self.connect():
                    return False, "Database connection failed", 0

            self.begin_transaction()
            cursor = self.connection.cursor(dictionary=True)

            placeholders = ','.join(['%s'] * len(sample_ids))

            # Delete results first
            cursor.execute(
                f"DELETE FROM result WHERE sample_id IN ({placeholders})",
                tuple(sample_ids)
            )
            result_count = cursor.rowcount

            # Then delete orders
            cursor.execute(
                f"DELETE FROM `order` WHERE sample_id IN ({placeholders})",
                tuple(sample_ids)
            )
            order_count = cursor.rowcount

            self.commit()
            self.log_info(f"Deleted {result_count} results and {order_count} orders")

            return True, f"Deleted {result_count} results and {order_count} orders", result_count

        except Error as e:
            self.log_error(f"Delete error: {e}")
            self.rollback()
            return False, f"Database error: {str(e)}", 0
        except Exception as e:
            self.log_error(f"Unexpected error: {e}")
            self.rollback()
            return False, f"Unexpected error: {str(e)}", 0
        finally:
            if cursor:
                cursor.close()

    def get_recent_results(self, limit: int = 100, sample_ids: List[str] = None,
                          days: int = None, search: str = None) -> List[Dict]:
        """Get recent results using YOUR EXACT FIELDS"""
        cursor = None
        try:
            if not self.connection or not self.connection.is_connected():
                if not self.connect():
                    return []

            cursor = self.connection.cursor(dictionary=True)

            query = """
                SELECT r.id, r.sample_id, o.patient_name, r.test_code, 
                       r.measurement, r.units, r.date
                FROM result r
                LEFT JOIN `order` o ON r.order_no = o.id
                WHERE 1=1
            """
            params = []

            if sample_ids:
                placeholders = ','.join(['%s'] * len(sample_ids))
                query += f" AND r.sample_id IN ({placeholders})"
                params.extend(sample_ids)

            if days:
                query += " AND r.date >= DATE_SUB(NOW(), INTERVAL %s DAY)"
                params.append(days)

            if search:
                query += """ AND (o.patient_name LIKE %s OR r.sample_id LIKE %s 
                           OR r.test_code LIKE %s)"""
                search_term = f"%{search}%"
                params.extend([search_term, search_term, search_term])

            query += " ORDER BY r.date DESC LIMIT %s"
            params.append(limit)

            cursor.execute(query, tuple(params))
            return cursor.fetchall()

        except Error as e:
            self.log_error(f"Error fetching results: {e}")
            return []
        finally:
            if cursor:
                cursor.close()

    def get_result_trends(self, test_code: str, sample_id: str = None, days: int = 30) -> List[Dict]:
        """Get trend data using YOUR DATE field"""
        cursor = None
        try:
            if not self.connection or not self.connection.is_connected():
                if not self.connect():
                    return []

            cursor = self.connection.cursor(dictionary=True)

            if sample_id:
                cursor.execute("""
                    SELECT measurement, date
                    FROM result 
                    WHERE test_code = %s AND sample_id = %s
                    ORDER BY date DESC
                    LIMIT 20
                """, (test_code, sample_id))
            else:
                cursor.execute("""
                    SELECT measurement, date
                    FROM result 
                    WHERE test_code = %s 
                        AND date >= DATE_SUB(NOW(), INTERVAL %s DAY)
                    ORDER BY date DESC
                    LIMIT 20
                """, (test_code, days))

            results = cursor.fetchall()

            trends = []
            for r in results:
                try:
                    value = float(r['measurement']) if r['measurement'] else 0
                    trends.append({
                        'value': value,
                        'date': r['date'].strftime('%Y-%m-%d') if r['date'] else ''
                    })
                except (ValueError, TypeError):
                    continue

            return trends

        except Error as e:
            self.log_error(f"Error fetching trends: {e}")
            return []
        finally:
            if cursor:
                cursor.close()

    def health_check(self) -> Dict[str, Any]:
        """Simple health check"""
        result = {
            'connected': False,
            'tables': {},
            'today_results': 0,
            'error': None
        }

        try:
            if not self.connection or not self.connection.is_connected():
                if not self.connect():
                    result['error'] = "Could not connect to database"
                    return result

            result['connected'] = True

            cursor = self.connection.cursor(dictionary=True)

            # Check tables
            tables = ['`order`', 'result', 'specimen']
            for table in tables:
                try:
                    cursor.execute(f"SELECT COUNT(*) as count FROM {table}")
                    count = cursor.fetchone()['count']
                    result['tables'][table.strip('`')] = count
                except Error:
                    result['tables'][table.strip('`')] = 0

            # Get today's stats
            cursor.execute("SELECT COUNT(*) as count FROM result WHERE DATE(date) = CURDATE()")
            result['today_results'] = cursor.fetchone()['count']

            cursor.close()

        except Error as e:
            result['error'] = str(e)
            self.log_error(f"Health check failed: {e}")

        return result