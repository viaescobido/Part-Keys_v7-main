import os

import psycopg2
from dotenv import load_dotenv

load_dotenv()
url = os.environ["DATABASE_URL"]
conn = psycopg2.connect(url)
with conn, conn.cursor() as cur:
    cur.execute("SELECT current_database()")
    print("Connected to database:", cur.fetchone()[0])
    cur.execute(open("sql/schema.sql", encoding="utf8").read())
    cur.execute("SELECT table_name FROM information_schema.tables WHERE table_schema = 'public' ORDER BY 1")
    print("Tables now in this database:", [r[0] for r in cur.fetchall()])
conn.close()