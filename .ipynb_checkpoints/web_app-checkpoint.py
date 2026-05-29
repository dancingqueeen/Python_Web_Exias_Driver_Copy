"""
Flask Web Application for SBSI Gateway Monitor
Production-ready with all features properly implemented
"""

import sys
import os
import csv
import json
import re
from io import StringIO
from datetime import datetime, timedelta
from typing import Dict, Any, List

# Add root directory to path
root_dir = os.path.dirname(__file__)
if root_dir not in sys.path:
    sys.path.insert(0, root_dir)

from flask import (
    Flask, render_template, request, redirect, url_for,
    flash, jsonify, make_response
)

from models.config_manager import ConfigManager
from models.database_manager import DatabaseManager
from models.astm_parser import ASTMParser
from models.server_manager import ServerManager
from models.logger import SystemLogger


class SBSIWebApp:
    """Main web application class"""

    def __init__(self, debug=False):
        self.app = Flask(__name__)
        self.app.secret_key = os.environ.get('SECRET_KEY', os.urandom(24).hex())
        self.debug = debug

        # Initialize models
        self.config_manager = ConfigManager()
        self.logger = SystemLogger()
        self.database_manager = DatabaseManager(self.config_manager, self.logger)
        self.parser = ASTMParser(self.logger)
        self.server_manager = ServerManager(
            self.config_manager,
            self.database_manager,
            self.parser,
            self.logger
        )

        # Server state
        self.is_listening = False
        self.server_thread = None

        # Setup routes
        self._setup_routes()

        # Setup template filters
        self._setup_template_filters()

        self.logger.success("SBSI Gateway Web Application initialized")

    def _setup_routes(self):
        """Setup all application routes"""

        # ========== MAIN PAGES ==========

        @self.app.route('/')
        def index():
            """Live Monitor Dashboard"""
            logs = self.logger.get_recent_logs(100)
            return render_template(
                'index.html',
                logs=logs,
                active=self.is_listening,
                config=self.config_manager.config
            )

        @self.app.route('/diagnostics')
        def diagnostics():
            """Diagnostic Audit Center"""
            logs_by_category = self.logger.get_logs_by_category()
            stats = self.logger.get_statistics()

            raw_logs = [{'time': l['time'], 'msg': l['message']} for l in logs_by_category.get('RAW', [])]
            error_logs = [{'time': l['time'], 'msg': l['message']} for l in logs_by_category.get('ERROR', [])]
            system_logs = []
            for cat in ['SUCCESS', 'INFO', 'WARNING']:
                system_logs.extend([{'time': l['time'], 'msg': l['message']} for l in logs_by_category.get(cat, [])])

            return render_template(
                'diagnostics.html',
                raw=raw_logs,
                errors=error_logs,
                system=system_logs,
                stats=stats
            )

        @self.app.route('/config', methods=['GET', 'POST'])
        def config():
            """System Configuration"""
            if request.method == 'POST':
                return self._handle_config_post()
            return render_template('config.html', config=self.config_manager.config)

        @self.app.route('/archive')
        def archive():
            """Redirect to recent results"""
            return redirect(url_for('recent_results'))

        @self.app.route('/recent-results')
        def recent_results():
            """Display recent results from database"""
            search = request.args.get('search', '')
            days = request.args.get('days', 30, type=int)
            results = self.database_manager.get_recent_results(100, search=search, days=days)
            return render_template('recent_results.html', results=results)

        # ========== SERVICE CONTROL ==========

        @self.app.route('/service/start', methods=['POST'])
        def start_service():
            """Start the ASTM listener service"""
            if not self.is_listening:
                started = self.server_manager.start(lambda: not self.is_listening)

                if started:
                    self.is_listening = True
                    machine_config = self.config_manager.get_machine_config()
                    self.logger.success(f"Service started on {machine_config['ip']}:{machine_config['port']}")
                    flash("Service started successfully", "success")
                else:
                    self.is_listening = False
                    self.logger.error("Failed to start service")
                    flash("Failed to start service. Check the configured IP/port.", "error")

            return redirect(url_for('index'))

        @self.app.route('/service/stop', methods=['POST'])
        def stop_service():
            """Stop the ASTM listener service"""
            if self.is_listening:
                self.is_listening = False
                self.server_manager.stop()
                self.logger.info("Service stopped by user")
                flash("Service stopped", "info")
            return redirect(url_for('index'))

        # ========== DATA INGESTION ==========

        @self.app.route('/ingest/manual', methods=['POST'])
        def manual_ingest():
            """Manually ingest ASTM message with robust parsing"""
            raw_data = request.form.get('raw_data', '')

            if not raw_data.strip():
                flash("Please enter ASTM data", "warning")
                return redirect(url_for('index'))

            # Log raw data (truncate if too long)
            preview = raw_data[:500] + ("..." if len(raw_data) > 500 else "")
            self.logger.raw(preview)

            # Clean and parse message with robust handling
            lines = self.parser.clean_message_robust(raw_data)

            if not lines:
                self.logger.error("No valid ASTM lines found in input")
                flash("No valid ASTM data found in input", "error")
                return redirect(url_for('index'))

            # Try to parse even if validation fails
            orders, results, errors = self.parser.parse_message_robust(lines)

            if errors:
                for error in errors[:3]:
                    flash(f"Parse warning: {error}", "warning")
                self.logger.warning(f"Parse completed with {len(errors)} warnings")

            # Insert into database
            if results:
                machine_config = self.config_manager.get_machine_config()
                instrument = f"{machine_config['name']}_{machine_config['serial_number']}"
                success, message, count = self.database_manager.insert_results(orders, results, instrument)

                if success and count > 0:
                    self.logger.success(f"Ingested {count} results")
                    flash(message, "success")
                elif success and count == 0:
                    # Show warning when nothing was inserted
                    self.logger.warning(f"No results inserted. {message}")
                    flash(f"⚠️ {message} - No data was saved to database", "warning")
                else:
                    self.logger.error(f"Database insertion failed: {message}")
                    flash(message, "error")
            else:
                self.logger.warning("No results found in ASTM message")
                flash("No results found in ASTM message", "warning")

            return redirect(url_for('index'))

        # ========== API ENDPOINTS ==========

        @self.app.route('/api/status')
        def api_status():
            """API endpoint for system status"""
            db_status = False
            db_details = {}

            try:
                health = self.database_manager.health_check()
                db_status = health.get('connected', False)
                db_details = {
                    'tables': health.get('tables', {}),
                    'today': health.get('today_results', 0)
                }
            except Exception as e:
                self.logger.error(f"Health check failed: {e}")

            machine_config = self.config_manager.get_machine_config()

            return jsonify({
                'listener_active': self.is_listening,
                'database_connected': db_status,
                'database_details': db_details,
                'machine_endpoint': f"{machine_config['ip']}:{machine_config['port']}",
                'active_connections': len(self.server_manager.clients) if self.is_listening else 0,
                'version': '2.0.0',
                'timestamp': datetime.now().isoformat()
            })

        @self.app.route('/api/health')
        def api_health():
            """Detailed health check endpoint"""
            db_health = self.database_manager.health_check()
            log_stats = self.logger.get_statistics()

            return jsonify({
                'status': 'healthy' if db_health.get('connected') else 'degraded',
                'timestamp': datetime.now().isoformat(),
                'database': db_health,
                'logs': log_stats,
                'server': {
                    'listening': self.is_listening,
                    'connections': len(self.server_manager.clients) if self.is_listening else 0
                }
            })

        @self.app.route('/api/test/<config_type>', methods=['POST'])
        def test_connection(config_type):
            """Test connection using submitted form values"""
            try:
                data = request.get_json()

                # Extract nested config
                if 'machine' in data and config_type == 'machine':
                    machine_data = data['machine']
                    config = {
                        'ip': machine_data.get('ip'),
                        'port': int(machine_data.get('port'))
                    }
                elif 'database' in data and config_type == 'database':
                    db_data = data['database']
                    config = {
                        'ip': db_data.get('ip'),
                        'port': int(db_data.get('port')),
                        'user': db_data.get('user'),
                        'password': db_data.get('password'),
                        'name': db_data.get('name')
                    }
                else:
                    return jsonify({'success': False, 'error': 'Invalid config format'})

                success, message = self.config_manager.test_connection_direct(config_type, config)
                return jsonify({'success': success, 'message': message})

            except Exception as e:
                return jsonify({'success': False, 'error': str(e)})

        # ========== CONFIG BACKUP & RESTORE ==========
        @self.app.route('/api/config/backup', methods=['GET'])
        def config_backup():
            """Backup configuration"""
            try:
                config_data = self.config_manager.export_config()

                response = make_response(json.dumps(config_data, indent=2))
                response.headers["Content-Disposition"] = (
                    f"attachment; filename=sbsi_config_backup_{datetime.now().strftime('%Y%m%d_%H%M%S')}.json"
                )
                response.headers["Content-type"] = "application/json"
                return response

            except Exception as e:
                self.logger.error(f"Config backup failed: {e}")
                return jsonify({'success': False, 'error': str(e)}), 500

        @self.app.route('/api/config/restore', methods=['POST'])
        def config_restore():
            """Restore configuration from backup"""
            try:
                if 'file' not in request.files:
                    return jsonify({'success': False, 'error': 'No file provided'}), 400

                file = request.files['file']
                config_data = json.loads(file.read())

                if self.config_manager.import_config(config_data):
                    self.logger.success("Configuration restored from backup")
                    return jsonify({'success': True})
                else:
                    return jsonify({'success': False, 'error': 'Invalid config format'}), 400

            except Exception as e:
                self.logger.error(f"Config restore failed: {e}")
                return jsonify({'success': False, 'error': str(e)}), 500

        # ========== LOGS ENDPOINTS ==========
        @self.app.route('/api/logs/recent')
        def get_recent_logs():
            """Get recent logs for auto-refresh"""
            limit = request.args.get('limit', 50, type=int)
            category = request.args.get('category', None)
            logs = self.logger.get_logs(category, limit)
            return jsonify({'logs': logs})

        @self.app.route('/api/logs/download')
        @self.app.route('/api/logs/download/<category>')
        def download_logs(category=None):
            """Download logs by category (or all if no category)"""
            content = self.logger.export_logs(category)
            filename = f"sbsi_logs"
            if category:
                filename += f"_{category}"
            filename += f"_{datetime.now().strftime('%Y%m%d_%H%M%S')}.txt"

            response = make_response(content)
            response.headers["Content-Disposition"] = f"attachment; filename={filename}"
            response.headers["Content-type"] = "text/plain"
            return response

        @self.app.route('/api/logs/clear', methods=['POST'])
        @self.app.route('/api/logs/clear/<category>', methods=['POST'])
        def clear_logs(category=None):
            """Clear logs (all or by category)"""
            cleared = self.logger.clear_logs(category)
            return jsonify({'success': True, 'cleared': cleared})

        # ========== RESULTS ENDPOINTS ==========
        @self.app.route('/api/results/delete', methods=['POST'])
        def delete_results():
            """Delete selected results with audit"""
            data = request.get_json()
            sample_ids = data.get('ids', [])

            if not sample_ids:
                return jsonify({'success': False, 'error': 'No IDs provided'})

            sample_ids = [str(sid).strip() for sid in sample_ids if sid]

            if not sample_ids:
                return jsonify({'success': False, 'error': 'Invalid IDs'})

            success, message, count = self.database_manager.delete_results(sample_ids)

            if success:
                self.logger.info(f"Deleted {count} results via web interface")
                return jsonify({'success': True, 'message': message, 'count': count})
            else:
                return jsonify({'success': False, 'error': message})

        @self.app.route('/api/results/trends/<test_code>')
        def result_trends(test_code):
            """Get trend data for sparklines"""
            sample_id = request.args.get('sample_id')
            days = request.args.get('days', 30, type=int)
            trends = self.database_manager.get_result_trends(test_code, sample_id, days)
            return jsonify(trends)

        # ========== EXPORT ENDPOINTS ==========
        @self.app.route('/export-csv')
        def export_csv():
            """Export results as CSV"""
            sample_ids = request.args.getlist('ids')
            search = request.args.get('search', '')
            days = request.args.get('days', 30, type=int)

            if sample_ids:
                results = self.database_manager.get_recent_results(1000, sample_ids=sample_ids)
            else:
                results = self.database_manager.get_recent_results(1000, search=search, days=days)

            si = StringIO()
            cw = csv.writer(si)
            cw.writerow(['Sample ID', 'Patient Name', 'Test Code', 'Result', 'Units', 'Date'])

            for row in results:
                cw.writerow([
                    row.get('sample_id', ''),
                    row.get('patient_name', ''),
                    row.get('test_code', ''),
                    row.get('measurement', ''),
                    row.get('units', ''),
                    row.get('date', '')
                ])

            filename = f"sbsi_export_{len(results)}_results_{datetime.now().strftime('%Y%m%d_%H%M%S')}.csv"

            output = make_response(si.getvalue())
            output.headers["Content-Disposition"] = f"attachment; filename={filename}"
            output.headers["Content-type"] = "text/csv"
            return output



        @self.app.route('/export-print')
        def export_print():
            """Print-friendly HTML view"""
            sample_ids = request.args.getlist('ids')
            if sample_ids:
                results = self.database_manager.get_recent_results(100, sample_ids=sample_ids)
            else:
                results = self.database_manager.get_recent_results(100)

            rows_html = []
            for r in results:
                rows_html.append(
                    f"""
                        <tr>
                            <td>{r.get('sample_id', '')}</td>
                            <td>{r.get('patient_name', '')}</td>
                            <td>{r.get('test_code', '')}</td>
                            <td>{r.get('measurement', '')}</td>
                            <td>{r.get('units', '')}</td>
                            <td>{r.get('date', '')}</td>
                        </tr>
                    """
                )

            html = f"""
            <!DOCTYPE html>
            <html>
            <head>
                <title>SBSI Results - Print View</title>
                <style>
                    body {{ font-family: Arial, sans-serif; margin: 20px; }}
                    h1 {{ color: #00007A; }}
                    table {{ border-collapse: collapse; width: 100%; }}
                    th {{ background: #f0f0f0; text-align: left; padding: 8px; }}
                    td {{ border: 1px solid #ddd; padding: 8px; }}
                    @media print {{ .no-print {{ display: none; }} }}
                </style>
            </head>
            <body>
                <h1>SBSI Gateway Results</h1>
                <p>Generated: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}</p>
                <p>Total Results: {len(results)}</p>
                <table>
                    <thead>
                        <tr>
                            <th>Sample ID</th>
                            <th>Patient Name</th>
                            <th>Test Code</th>
                            <th>Result</th>
                            <th>Units</th>
                            <th>Date</th>
                        </tr>
                    </thead>
                    <tbody>
                        {''.join(rows_html)}
                    </tbody>
                </table>
                <div class="no-print" style="margin-top: 20px;">
                    <button onclick="window.print()">Print</button>
                    <button onclick="window.close()">Close</button>
                </div>
            </body>
            </html>
            """

            response = make_response(html)
            response.headers["Content-Type"] = "text/html"
            return response

        @self.app.route('/export-pdf')
        def export_pdf():
            """Export results as PDF - redirect to print view"""
            flash("Use Print View for export", "info")
            return redirect(url_for('export_print'))

    def _handle_config_post(self):
        """Handle configuration form submission"""
        try:
            new_config = {
                "machine": {
                    "ip": request.form.get('m_ip'),
                    "port": int(request.form.get('m_port')),
                    "name": request.form.get('m_name'),
                    "serial_number": request.form.get('m_sn')
                },
                "database": {
                    "ip": request.form.get('d_ip'),
                    "port": int(request.form.get('d_port')),
                    "name": request.form.get('d_name'),
                    "user": request.form.get('d_user'),
                    "password": request.form.get('d_pass')
                },
                "log_file": "middleware.log"
            }

            is_valid, error = self.config_manager.validate_config_dict(new_config)
            if not is_valid:
                flash(f"Invalid configuration: {error}", "error")
                return redirect(url_for('config'))

            if self.config_manager.save_config(new_config):
                self.logger.success("Configuration updated")
                flash("Configuration saved successfully", "success")
            else:
                flash("Failed to save configuration", "error")

        except ValueError as e:
            flash(f"Invalid number format: {str(e)}", "error")
        except Exception as e:
            flash(f"Configuration error: {str(e)}", "error")

        return redirect(url_for('config'))

    def _setup_template_filters(self):
        """Setup custom template filters"""

        @self.app.template_filter('datetime')
        def format_datetime(value, format='%Y-%m-%d %H:%M:%S'):
            if value is None:
                return ""
            if isinstance(value, str):
                try:
                    value = datetime.fromisoformat(value)
                except:
                    return value
            return value.strftime(format)

    def run(self, host='0.0.0.0', port=5000):
        """Run the Flask application"""
        self.logger.info(f"Starting SBSI Gateway on {host}:{port}")
        print(f"\n{'='*60}")
        print(f"  🏥 SBSI GATEWAY MONITOR")
        print(f"{'='*60}")
        print(f"  📍 Local:   http://localhost:{port}")

        try:
            import socket
            s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
            s.connect(("8.8.8.8", 80))
            ip = s.getsockname()[0]
            s.close()
            print(f"  🌍 Network: http://{ip}:{port}")
        except:
            pass

        print(f"  🛑 Press CTRL+C to stop")
        print(f"{'='*60}\n")

        self.app.run(host=host, port=port, debug=self.debug)


# Create application instance based on environment
debug_mode = os.environ.get('SBSI_DEBUG', 'False').lower() == 'true'
app_instance = SBSIWebApp(debug=debug_mode)
app = app_instance.app

if __name__ == '__main__':
    try:
        app_instance.run()
    except KeyboardInterrupt:
        print(f"\n{'='*60}")
        print(f"  👋 SBSI Gateway stopped")
        print(f"{'='*60}\n")
        sys.exit(0)
