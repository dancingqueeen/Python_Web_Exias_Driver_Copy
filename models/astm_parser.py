"""
ASTM Protocol Parser for SBSI Gateway Monitor
PRESERVES ALL DATA - NO DESTRUCTION
Specifically handles EXIAS format
"""

import re
from datetime import datetime
from typing import List, Dict, Tuple, Optional, Any
from models.base_model import BaseModel


class ASTMParser(BaseModel):
    """
    Parses ASTM protocol messages - preserves all valid data.
    Handles EXIAS specific format.
    """

    # ASTM control characters
    STX = '\x02'  # Start of text
    ETX = '\x03'  # End of text
    EOT = '\x04'  # End of transmission
    ENQ = '\x05'  # Enquiry
    ACK = '\x06'  # Acknowledge
    NAK = '\x15'  # Negative acknowledge
    CR = '\x0d'  # Carriage return
    LF = '\x0a'  # Line feed

    def __init__(self, logger=None):
        super().__init__()
        if logger:
            self.logger = logger
        self.patient_info = {}
        self.current_sample_id = None
        self.debug = False
        self.log_info("ASTMParser initialized")

    def set_debug(self, enabled: bool = True):
        """Enable debug output"""
        self.debug = enabled

    def clean_message_robust(self, raw_message: str) -> List[str]:
        """
        Clean ASTM message - removes ONLY control characters.
        Preserves ALL alphanumeric content including trailing numbers.
        """
        if self.debug:
            print(f"[DEBUG] Cleaning message, length: {len(raw_message)} chars")

        lines = []

        # Remove ONLY control characters (ASCII 0-31, except CR/LF)
        control_chars_pattern = r'[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]'
        cleaned_message = re.sub(control_chars_pattern, '', raw_message)

        if self.debug:
            print(f"[DEBUG] After control char removal: {len(cleaned_message)} chars")

        # Split by ASTM record separators
        if self.CR in cleaned_message:
            raw_lines = cleaned_message.split(self.CR)
            if self.debug:
                print(f"[DEBUG] Split by CR, got {len(raw_lines)} lines")
        elif self.LF in cleaned_message:
            raw_lines = cleaned_message.split(self.LF)
            if self.debug:
                print(f"[DEBUG] Split by LF, got {len(raw_lines)} lines")
        else:
            raw_lines = [cleaned_message]
            if self.debug:
                print("[DEBUG] No CR/LF found, treating as single line")

        # Process each line
        for raw_line in raw_lines:
            line = raw_line.strip()
            if not line:
                continue

            # Remove any remaining control chars
            line = re.sub(control_chars_pattern, '', line)

            # ASTM lines start with record type letter followed by pipe
            if re.match(r'^[HPORLC]\|', line):
                lines.append(line)
                if self.debug:
                    print(f"[DEBUG] Found ASTM line: {line[:50]}...")
            elif '|' in line:
                match = re.search(r'([HPORLC]\|[^|]*(?:\|[^|]*)*)', line)
                if match:
                    extracted = match.group(1)
                    extracted = re.sub(control_chars_pattern, '', extracted)
                    lines.append(extracted)
                    if self.debug:
                        print(f"[DEBUG] Extracted ASTM segment: {extracted[:50]}...")

        if self.debug:
            print(f"[DEBUG] Cleaned message: {len(lines)} lines")
        return lines

    def _format_name_safe(self, name_field: str) -> str:
        """
        Format name safely - preserves all data, formats nicely.
        Handles formats: "DOE^JOHN" -> "John Doe"
        Also handles "DOE^JOHN^MIDDLE" -> "John M. Doe"
        """
        if not name_field or name_field == 'N/A':
            return 'N/A'

        try:
            if '^' in name_field:
                parts = name_field.split('^')
                non_empty = [p.strip() for p in parts if p.strip()]

                if len(non_empty) >= 2:
                    last = non_empty[0]
                    first = non_empty[1]

                    # Capitalize properly
                    last = last.capitalize() if last else ''
                    first = first.capitalize() if first else ''

                    if len(non_empty) >= 3 and non_empty[2]:
                        middle = non_empty[2].strip()
                        middle = middle[0].upper() if middle else ''
                        return f"{first} {middle}. {last}"
                    return f"{first} {last}"
                elif non_empty:
                    return non_empty[0].capitalize()
            return name_field.capitalize()
        except Exception as e:
            if self.debug:
                print(f"[DEBUG] Name formatting error: {e}")
            return name_field
    def parse_message_robust(self, lines: List[str]) -> Tuple[List[Dict], List[Dict], List[str]]:
        """Parse ASTM message into orders and results"""
        if self.debug:
            print(f"[DEBUG] Parsing {len(lines)} lines")

        orders = []
        results = []
        errors = []

        # Reset state
        self.patient_info = {
            'patient_id': 'N/A',
            'patient_name': 'N/A',
            'dob': '',
            'sex': '',
            'physician': ''
        }
        self.current_sample_id = None

        for line_num, line in enumerate(lines, 1):
            try:
                if not line or '|' not in line:
                    continue

                fields = line.split('|')
                if not fields:
                    continue

                record_type = fields[0][0] if fields[0] else ''

                if self.debug:
                    print(f"[DEBUG] Line {line_num}: Record type '{record_type}'")

                if record_type == 'H':
                    self._parse_header(fields)
                elif record_type == 'P':
                    self._parse_patient_exias(fields)  # Use EXIAS-specific parser
                elif record_type == 'O':
                    self._parse_order_exias(fields)  # Use EXIAS-specific parser
                elif record_type == 'R':
                    self._parse_result_exias(fields, results)  # Use EXIAS-specific parser
                elif record_type == 'C':
                    self._parse_comment(fields)
                elif record_type == 'L':
                    self._parse_terminator(fields)

            except Exception as e:
                error_msg = f"Line {line_num}: {str(e)}"
                errors.append(error_msg)
                self.log_warning(f"Parse error on line {line_num}: {e}")
                if self.debug:
                    print(f"[DEBUG] Error: {error_msg}")

        # Create orders from unique sample IDs in results
        sample_ids = set(r['sample_id'] for r in results if r['sample_id'] != 'N/A')
        for sample_id in sample_ids:
            orders.append({
                'sample_id': sample_id,
                'patient_id': self.patient_info.get('patient_id', 'N/A'),
                'patient_name': self.patient_info.get('patient_name', 'N/A'),
                'date': datetime.now().date(),
                'time': datetime.now().strftime("%H:%M:%S")
            })

        if self.debug:
            print(f"[DEBUG] Parsed {len(orders)} orders and {len(results)} results with {len(errors)} warnings")

        return orders, results, errors

    def _parse_header(self, fields: List[str]):
        """Parse header record - EXIAS specific"""
        if len(fields) > 3 and fields[3]:
            # EXIAS format: H|\^&|||e1-10001^EXIAS^Analyzer1^3.01.00^1^10001|...
            instrument_info = fields[3].split('^') if '^' in fields[3] else [fields[3]]
            if len(instrument_info) > 1:
                instrument_name = instrument_info[1]
                self.log_info(f"Instrument: {instrument_name}")
                if self.debug:
                    print(f"[DEBUG] Instrument: {instrument_name}")

    def _parse_patient_exias(self, fields: List[str]):
        """
        Parse patient record for EXIAS format.
        Handles both:
            - P|1||25|||||F... (ID at position 3)
            - P|1|25|||DOE^JOHN... (ID at position 2, name at position 5)
        """
        try:
            # Try to find patient ID in different positions, ignoring name-like values.
            patient_id = 'N/A'
            candidates = []
            if len(fields) > 2 and fields[2]:
                candidates.append(fields[2])
            if len(fields) > 3 and fields[3]:
                candidates.append(fields[3])

            for candidate in candidates:
                clean_candidate = re.sub(r'[\x00-\x1f\x7f]', '', candidate).strip()
                if clean_candidate and '^' not in clean_candidate:
                    patient_id = clean_candidate
                    break

            # Try to find patient name
            patient_name = 'N/A'
            if len(fields) > 5 and fields[5]:
                # Name in position 5 (DOE^JOHN format)
                raw_name = re.sub(r'[\x00-\x1f\x7f]', '', fields[5])
                if raw_name:
                    patient_name = self._format_name_safe(raw_name)
            elif len(fields) > 3 and fields[3]:
                # Name might be in position 3
                raw_name = re.sub(r'[\x00-\x1f\x7f]', '', fields[3])
                if raw_name and '^' in raw_name:
                    patient_name = self._format_name_safe(raw_name)

            # If we have an ID but no name, create a placeholder
            if patient_name == 'N/A' and patient_id != 'N/A':
                patient_name = f"Patient_{patient_id}"

            # Get sex if available
            sex = ''
            if len(fields) > 8 and fields[8]:
                sex = fields[8]

            self.patient_info = {
                'patient_id': patient_id,
                'patient_name': patient_name,
                'dob': '',
                'sex': sex,
                'physician': ''
            }

            if self.debug:
                print(f"[DEBUG] Patient: {patient_name} (ID: {patient_id})")

        except Exception as e:
            self.log_warning(f"Error parsing EXIAS patient: {e}")
            if self.debug:
                print(f"[DEBUG] Patient parse error: {e}")

    def _format_name_safe(self, name_field: str) -> str:
        """Format ASTM names without dropping valid content."""
        if not name_field:
            return 'N/A'

        raw_name = re.sub(r'[\x00-\x1f\x7f]', '', name_field).strip()
        if not raw_name:
            return 'N/A'

        if '^' not in raw_name:
            return raw_name

        parts = [part.strip() for part in raw_name.split('^') if part.strip()]
        if not parts:
            return 'N/A'
        if len(parts) == 1:
            return parts[0]
        if len(parts) == 2:
            return f"{parts[1]} {parts[0]}"
        return f"{parts[1]} {parts[2][0]}. {parts[0]}"


    def _parse_order_exias(self, fields: List[str]):
        """
        Parse order record for EXIAS format.
        EXIAS format: O|1|1-10|^^^^^SAMPLETUBE||||||||||||SER
        Sample ID is at position 2 (fields[2])
        """
        try:
            if len(fields) > 2:
                sample_id = fields[2]
                # Only remove control chars
                sample_id = re.sub(r'[\x00-\x1f\x7f]', '', sample_id)
                if sample_id:
                    self.current_sample_id = sample_id
                    if self.debug:
                        print(f"[DEBUG] EXIAS order detected: {sample_id}")

                    # Check if there's a specimen type
                    if len(fields) > 13 and fields[13]:
                        specimen_type = fields[13]
                        if self.debug:
                            print(f"[DEBUG] Specimen type: {specimen_type}")
        except Exception as e:
            self.log_warning(f"Error parsing EXIAS order: {e}")
            if self.debug:
                print(f"[DEBUG] Order parse error: {e}")

    def _parse_result_exias(self, fields: List[str], results: List):
        """
        Parse result record for EXIAS format.
        EXIAS format: R|1|^^^Na^^^M|140|mmol/L|135^145^reference\120^155^critical\^^QC_range|HH||F|||20260319110002|20260319110003
        """
        try:
            if len(fields) < 4:
                if self.debug:
                    print("[DEBUG] Result line has insufficient fields")
                return

            # Parse test code from field 2 (^^^Na^^^M)
            test_raw = fields[2]
            test_parts = test_raw.split('^')

            test_code = 'UNKNOWN'
            # EXIAS puts test code at position 3 (index 3)
            if len(test_parts) >= 4 and test_parts[3]:
                test_code = test_parts[3].strip()
            elif len(test_parts) >= 2 and test_parts[1]:
                test_code = test_parts[1].strip()
            elif test_parts[0]:
                test_code = test_parts[0].strip()

            if self.debug:
                print(f"[DEBUG] EXIAS test code: {test_code} (from: {test_raw})")

            # Result value - preserve exactly as received
            result_value = fields[3].strip()

            # Skip empty results
            if not result_value:
                if self.debug:
                    print(f"[DEBUG] Skipping empty result for {test_code}")
                return

            # Units - from field 4
            units = fields[4] if len(fields) > 4 else ''
            units = re.sub(r'[\x00-\x1f\x7f]', '', units)

            if self.debug:
                print(f"[DEBUG] EXIAS units: {units}")

            # Reference range - from field 5
            reference_range = fields[5] if len(fields) > 5 else ''

            # Abnormal flags - from field 6
            abnormal_flags = fields[6] if len(fields) > 6 else ''

            # Parse date from field 12 (index 12) if available
            result_date = datetime.now()
            if len(fields) > 12 and fields[12]:
                try:
                    date_str = fields[12]
                    if len(date_str) >= 14:
                        result_date = datetime(
                            int(date_str[0:4]), int(date_str[4:6]), int(date_str[6:8]),
                            int(date_str[8:10]), int(date_str[10:12]), int(date_str[12:14])
                        )
                        if self.debug:
                            print(f"[DEBUG] EXIAS date: {result_date}")
                except Exception as e:
                    if self.debug:
                        print(f"[DEBUG] Date parse error: {e}")

            results.append({
                'test_code': test_code,
                'result_value': result_value,
                'units': units,
                'reference_range': reference_range,
                'abnormal_flags': abnormal_flags,
                'sample_id': self.current_sample_id or 'N/A',
                'patient_id': self.patient_info.get('patient_id', 'N/A'),
                'date': result_date.strftime("%Y-%m-%d %H:%M:%S"),
                'status': fields[10] if len(fields) > 10 else ''
            })

            if self.debug:
                print(f"[DEBUG] EXIAS Result: {test_code} = {result_value} {units}")

        except Exception as e:
            self.log_warning(f"Error parsing EXIAS result: {e}")
            if self.debug:
                print(f"[DEBUG] Result parse error: {e}")

    def _parse_comment(self, fields: List[str]):
        """Parse comment record"""
        if len(fields) > 2:
            comment = re.sub(r'[\x00-\x1f\x7f]', '', fields[2])
            if self.debug:
                print(f"[DEBUG] Comment: {comment}")

    def _parse_terminator(self, fields: List[str]):
        """Parse terminator record"""
        if self.debug:
            print("[DEBUG] Message terminator received")

    def validate_message(self, lines: List[str]) -> Tuple[bool, Optional[str]]:
        """Validate ASTM message structure"""
        if not lines:
            return False, "Empty message"

        has_pipe = any('|' in line for line in lines)
        if not has_pipe:
            return False, "No pipe characters found"

        return True, None

    def send_ack(self, socket_obj) -> bool:
        """Send ACK response to analyzer"""
        try:
            socket_obj.send(self.ACK.encode())
            if self.debug:
                print("[DEBUG] Sent ACK")
            return True
        except Exception as e:
            self.log_warning(f"Failed to send ACK: {e}")
            return False

    def send_nak(self, socket_obj) -> bool:
        """Send NAK response to analyzer"""
        try:
            socket_obj.send(self.NAK.encode())
            if self.debug:
                print("[DEBUG] Sent NAK")
            return True
        except Exception as e:
            self.log_warning(f"Failed to send NAK: {e}")
            return False

    def extract_sample_info(self, lines: List[str]) -> Dict:
        """Extract sample information"""
        info = {
            'sample_id': None,
            'patient_name': None,
            'test_count': 0,
            'results': []
        }

        for line in lines:
            if '|' not in line:
                continue

            fields = line.split('|')
            if not fields:
                continue

            record_type = fields[0][0] if fields[0] else ''

            try:
                if record_type == 'P' and len(fields) > 5:
                    raw_name = re.sub(r'[\x00-\x1f\x7f]', '', fields[5])
                    info['patient_name'] = self._format_name_safe(raw_name)
                elif record_type == 'O' and len(fields) > 2:
                    sample_id = re.sub(r'[\x00-\x1f\x7f]', '', fields[2])
                    if sample_id:
                        info['sample_id'] = sample_id
                elif record_type == 'R' and len(fields) > 3:
                    info['test_count'] += 1
                    test_parts = fields[2].split('^')
                    test_code = test_parts[3] if len(test_parts) > 3 else (
                        test_parts[1] if len(test_parts) > 1 else 'UNKNOWN')
                    info['results'].append({
                        'code': test_code,
                        'value': fields[3]
                    })
            except:
                continue

        return info
