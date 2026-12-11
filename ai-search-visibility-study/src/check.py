"""Basic data-quality checks on the collected answers.
Code to run: python src/check.py
"""
import sqlite3
con = sqlite3.connect("data/geo.db")
def show(title, sql):
    print(f"\n-- {title}")
    for row in con.execute(sql): print("  ", row)
show("answers per platform and status", "SELECT platform, status, COUNT(*) FROM runs GROUP BY 1,2")
show("avg searches / citations / answer length per platform",
     """SELECT r.platform, ROUND(AVG(r.n_searches),2), ROUND(AVG(c.n),2), ROUND(AVG(LENGTH(r.answer_text)))
        FROM runs r LEFT JOIN (SELECT run_id, COUNT(*) n FROM citations GROUP BY 1) c USING(run_id)
        WHERE r.status='ok' GROUP BY 1""")
show("answers with zero citations (grounding may have failed)",
     "SELECT platform, COUNT(*) FROM runs r WHERE status='ok' AND run_id NOT IN (SELECT run_id FROM citations) GROUP BY 1")
show("top 10 cited domains", "SELECT domain, COUNT(*) FROM citations GROUP BY 1 ORDER BY 2 DESC LIMIT 10")
show("errors", "SELECT run_id, substr(error,1,120) FROM runs WHERE status='error' LIMIT 10")
