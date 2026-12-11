"""Create data/geo.db and load the brand and question lists.

Code to run: python src/init_db.py
"""
import csv, sqlite3, pathlib
root = pathlib.Path(__file__).resolve().parents[1]
con = sqlite3.connect(root / "data" / "geo.db")
con.executescript((root / "src" / "schema.sql").read_text(encoding="utf-8"))
for table in ["brands", "queries"]:
    with open(root / "data" / f"{table}.csv", encoding="utf-8") as f:
        rows = list(csv.DictReader(f))
    cols = list(rows[0].keys())
    con.executemany(f"INSERT OR REPLACE INTO {table} ({','.join(cols)}) VALUES ({','.join('?'*len(cols))})",
                    [tuple(r[c] for c in cols) for r in rows])
con.commit()
print({t: con.execute(f"SELECT COUNT(*) FROM {t}").fetchone()[0] for t in ["brands", "queries"]})
