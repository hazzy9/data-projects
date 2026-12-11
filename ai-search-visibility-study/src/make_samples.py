"""Draw the development and validation samples and export sheets for hand labelling.

The seed is fixed, so the same data always produces the same samples.
Code to run: python src/make_samples.py
"""
import csv, os, random, sqlite3

SEED = 1234567 
PICK_YES = {f"U{i:02d}" for i in range(1, 21)} | {"B01", "B02", "B04"} # questions that ask for a product recommendation 

con = sqlite3.connect("data/geo.db")
rows = con.execute("""SELECT r.run_id, r.query_id, r.platform, q.text, q.intent, r.answer_text
                      FROM runs r JOIN queries q USING(query_id)
                      WHERE r.status='ok' ORDER BY r.run_id""").fetchall()
rng = random.Random(SEED)

# Validation sample: one answer per question (30), 15 per platform, run chosen at random
qids = sorted({r[1] for r in rows})
assert len(qids) == 30, f"expected 30 questions, found {len(qids)}"

u = [q for q in qids if q.startswith("U")]; b = [q for q in qids if q.startswith("B")]
assert len(u) == 20 and len(b) == 10
pu = ["chatgpt"] * 10 + ["gemini"] * 10; rng.shuffle(pu)
pb = ["chatgpt"] * 5 + ["gemini"] * 5; rng.shuffle(pb)
by = {}
for r in rows:
    by.setdefault((r[1], r[2]), []).append(r)
val = [rng.choice(by[pair]) for pair in list(zip(u, pu)) + list(zip(b, pb))]
val_ids = {r[0] for r in val}

#Development sample: 5 further random answers, used only to refine the prompt.
dev = rng.sample([r for r in rows if r[0] not in val_ids], 5)

#Store sample membership so later scripts use exactly these answers
con.execute("CREATE TABLE IF NOT EXISTS samples (run_id TEXT PRIMARY KEY, sample TEXT)")
con.execute("DELETE FROM samples")
con.executemany("INSERT INTO samples VALUES (?,?)", [(r[0], "val") for r in val] + [(r[0], "dev") for r in dev])
con.commit()

def export(path, items):
    with open(path, "w", newline="", encoding="utf-8-sig") as f:
        w = csv.writer(f)
        w.writerow(["answer_id", "query_id", "question", "intent", "pick_type", "platform", "answer_text"])
        for run_id, qid, plat, text, intent, ans in sorted(items):
            w.writerow([run_id, qid, text, intent, "yes" if qid in PICK_YES else "no", plat, ans])

export("data/label_val.csv", val)
export("data/label_dev.csv", dev)

# Blank sheet for hand labels: one row per brand mentioned in an answer (absent = not mentioned). Note: never overwritten, so existing hand labels are preserved.
if not os.path.exists("data/hand_labels.csv"):
    with open("data/hand_labels.csv", "w", newline="", encoding="utf-8-sig") as f:
        csv.writer(f).writerow(["answer_id", "brand_id", "matched_name", "rec_code", "caveat", "rank", "tone", "note"])

print(f"validation={len(val)} (chatgpt={sum(r[2]=='chatgpt' for r in val)}, gemini={sum(r[2]=='gemini' for r in val)}) | dev={len(dev)}")
print("Wrote data/label_val.csv, data/label_dev.csv, data/hand_labels.csv")
