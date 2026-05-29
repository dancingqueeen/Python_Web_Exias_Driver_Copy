"""
Result Printing Utility for SBSI Gateway
Formats and displays ASTM results in a readable table format
"""

import sys
from datetime import datetime


def print_results(results, format_type='table', debug=False):
    """
    Print results in specified format

    Args:
        results: List of result dictionaries
        format_type: 'table', 'summary', or 'detailed'
        debug: Enable debug output
    """
    if debug:
        print(f"\n[DEBUG] print_results called with {len(results)} results, format={format_type}")

    if not results:
        print("\n╔════════════════════════════════════╗")
        print("║     No results to display          ║")
        print("╚════════════════════════════════════╝")
        return

    if format_type == 'summary':
        print_summary(results, debug)
    elif format_type == 'detailed':
        print_detailed(results, debug)
    else:  # table format (default)
        print_table(results, debug)


def print_table(results, debug=False):
    """Print results as a formatted table"""
    print("\n" + "="*70)
    print("📊 RESULTS TABLE")
    print("="*70)

    # Calculate column widths
    col_widths = {
        'sample_id': max(len(str(r.get('sample_id', 'N/A'))) for r in results) + 2,
        'test_code': max(len(str(r.get('test_code', 'N/A'))) for r in results) + 2,
        'result_value': max(len(str(r.get('result_value', ''))) for r in results) + 2,
        'units': max(len(str(r.get('units', ''))) for r in results) + 2
    }

    # Ensure minimum widths
    col_widths['sample_id'] = max(col_widths['sample_id'], 12)
    col_widths['test_code'] = max(col_widths['test_code'], 12)
    col_widths['result_value'] = max(col_widths['result_value'], 12)
    col_widths['units'] = max(col_widths['units'], 8)

    # Print header
    header = (
        f"│ {'Sample ID':<{col_widths['sample_id']-1}} "
        f"│ {'Test':<{col_widths['test_code']-1}} "
        f"│ {'Result':<{col_widths['result_value']-1}} "
        f"│ {'Units':<{col_widths['units']-1}} │"
    )
    print("┌" + "─" * (len(header)-2) + "┐")
    print(header)
    print("├" + "─" * (col_widths['sample_id']+1) +
          "┼" + "─" * (col_widths['test_code']+1) +
          "┼" + "─" * (col_widths['result_value']+1) +
          "┼" + "─" * (col_widths['units']+1) + "┤")

    # Print rows
    for r in results:
        row = (
            f"│ {str(r.get('sample_id', 'N/A')):<{col_widths['sample_id']-1}} "
            f"│ {str(r.get('test_code', 'N/A')):<{col_widths['test_code']-1}} "
            f"│ {str(r.get('result_value', '')):<{col_widths['result_value']-1}} "
            f"│ {str(r.get('units', '')):<{col_widths['units']-1}} │"
        )
        print(row)

    print("└" + "─" * (col_widths['sample_id']+1) +
          "┴" + "─" * (col_widths['test_code']+1) +
          "┴" + "─" * (col_widths['result_value']+1) +
          "┴" + "─" * (col_widths['units']+1) + "┘")

    if debug:
        print(f"[DEBUG] Printed {len(results)} results in table format")


def print_summary(results, debug=False):
    """Print a summary of results"""
    print("\n" + "="*60)
    print("📊 RESULTS SUMMARY")
    print("="*60)

    for result in results:
        print(f"  • {result.get('test_code', 'N/A'):<10} : "
              f"{result.get('result_value', 'N/A'):<8} "
              f"{result.get('units', '')}")

    print("="*60)


def print_detailed(results, debug=False):
    """Print detailed results with all fields"""
    print("\n" + "█"*60)
    print("█ DETAILED RESULTS")
    print("█"*60)

    for i, result in enumerate(results, 1):
        print(f"\n📋 Result #{i}")
        print(f"   Sample ID: {result.get('sample_id', 'N/A')}")
        print(f"   Patient ID: {result.get('patient_id', 'N/A')}")
        print(f"   Test Code: {result.get('test_code', 'N/A')}")
        print(f"   Result: {result.get('result_value', 'N/A')} {result.get('units', '')}")
        print(f"   Reference Range: {result.get('reference_range', 'N/A')}")
        print(f"   Date/Time: {result.get('date', 'N/A')}")
        print("-"*40)