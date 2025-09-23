import pyodbc, sys

conn_str = "server=192.168.45.6,49821;Database=CVData_2021;UID=ExcelBackend;PWD=iD1bmxOEIStSl;Trusted_Connection=No;TrustServerCertificate=Yes;Driver={ODBC Driver 18 for SQL Server}"
try:
    conn = pyodbc.connect(conn_str, timeout=5)
    cur = conn.cursor()
    cur.execute("SELECT @@VERSION")
    print(cur.fetchone())
    conn.close()
    print("Connection OK")
except Exception as e:
    print("Connection failed:", e)
    sys.exit(1)