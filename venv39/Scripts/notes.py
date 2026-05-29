import re
from datetime import datetime
import pymysql

# -----------------------------
# 1️⃣ Sample ASTM message
# -----------------------------
raw_message = """\x021H|\^&|||cobas-e411^1|||||host|RSUPL^BATCH|P|1\x038D
\x022P|1\x033F
\x023O|1|0000123|53^3^2^^S1^SC|^^^182^1\\^^^221^1\\^^^245^1|R||20251121094009||||N||||1|||||||20251121100634|||F\x03F2
\x024R|1|^^^182/1/not|2.64|uIU/ml||N||F||bmserv|||E1\x0326
\x025R|2|^^^221/1/not|14.76|pmol/l||2N||F||bmserv|||E1\x03C2
\x026R|3|^^^245/1/not|4.31|pmol/l||N||F||bmserv|||E1\x035E
\x027L|1|N\x030A"""

# -----------------------------
# 2️⃣ Clean message
# -----------------------------
cleaned = re.sub(r'\x02|\x03[0-9A-F]{2}', '', raw_message)
lines = cleaned.strip().split("\n")

# -----------------------------
# 3️⃣ Initialize placeholders
# -----------------------------
patient_Name = "Unknown"
date_Received = None
time_Received = None
test_Type = "Chemistry"
results_for_db = []

test_code_map = {"182": "TSH", "221": "FT4", "245": "FT3"}

# -----------------------------
# 4️⃣ Parse lines
# -----------------------------
for line in lines:
    record_type = line[1]
    fields = line.split("|")

    if record_type == "O":
        datetime_str = next((f for f in fields if f.isdigit() and len(f) == 14), None)
        if datetime_str:
            dt = datetime.strptime(datetime_str, "%Y%m%d%H%M%S")
            date_Received = dt.date()
            time_Received = dt.time()

    elif record_type == "R":
        raw_test_code = fields[2]
        result_value = fields[3]

        code = raw_test_code.split("^")[3].split("/")[0]
        result_name = test_code_map.get(code, code)

        try:
            result_value = float(result_value)
        except ValueError:
            pass

        results_for_db.append({
            "patient_Name": patient_Name,
            "date_Received": date_Received,
            "time_Received": time_Received,
            "test_Type": test_Type,
            "result_Name": result_name,
            "result_Value": result_value
        })

# -----------------------------
# 5️⃣ Connect to MySQL using correct host/port
# -----------------------------
conn = None
cursor = None

try:
    conn = pymysql.connect(
        host="127.0.0.1",       # match Workbench
        port=3307,              # Corrected to 3307
        user="root",            # root user
        password="SBS!.Wisdom", # your root password
        database="machine_data",  # your existing database
        charset='utf8mb4',
        autocommit=True
    )
    cursor = conn.cursor()

    # Insert parsed results into the existing table
    for row in results_for_db:
        cursor.execute("""
            INSERT INTO test_results
            (patient_Name, date_Received, time_Received, test_Type, result_Name, result_Value)
            VALUES (%s, %s, %s, %s, %s, %s)
        """, (
            row["patient_Name"],
            row["date_Received"],
            row["time_Received"],
            row["test_Type"],
            row["result_Name"],
            row["result_Value"]
        ))

    print("✅ Data inserted successfully!")

except pymysql.MySQLError as e:
    print("❌ MySQL error:", e)

finally:
    if cursor:
        cursor.close()
    if conn:
        conn.close()

# -----------------------------
# 6️⃣ Print parsed data
# -----------------------------
print(f"{'Patient Name':<15} {'Date':<12} {'Time':<10} {'Test Type':<10} {'Result Name':<10} {'Result Value':<12}")
print("-" * 70)
for row in results_for_db:
    print(f"{row['patient_Name']:<15} {row['date_Received']:<12} {row['time_Received']:<10} {row['test_Type']:<10} {row['result_Name']:<10} {row['result_Value']:<12}")
