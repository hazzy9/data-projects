"""Agreement between the hand labels and the LLM labels on the 30-answer validation sample.

Reports percent agreement and Cohen's kappa per field and a confusion table for rec_code, and writes every disagreement to data/kappa_disagreements.csv for review.

Code to run: python src/kappa.py
"""
import csv, sqlite3
from collections import Counter

con = sqlite3.connect("data/geo.db")
VAL = [str(r[0]) for r in con.execute("SELECT run_id FROM samples WHERE sample='val'")]

TRACKED = [f"B{i:02d}" for i in range(1, 11)]
YES = {"direct", "type_example"}
PASS = 0.70   # Lombard et al. 2002: ~.70 acceptable for exploratory work, .80 in most situations

def key(b):   # untracked brands: compare names ignoring spaces and case
    b = b.strip()
    return "other:" + b[6:].replace(" ", "").lower() if b.lower().startswith("other:") else b
def rk(x):
    try: return str(int(float(str(x).strip())))
    except ValueError: return str(x).strip()
def load(rows):
    return {(str(a).strip(), key(b)): {"rec": rec.strip(), "cav": (cav or "").strip(), "rank": rk(rank), "tone": tone.strip()}
            for a, b, rec, cav, rank, tone in rows}

with open("data/hand_labels.csv", encoding="utf-8-sig") as f:
    H = load((r["answer_id"], r["brand_id"], r["rec_code"], r["caveat"], r["rank"], r["tone"])
             for r in csv.DictReader(f) if r["answer_id"].strip())
stray = {k[0] for k in H} - set(VAL)
if stray: print("WARNING: answer_ids in hand_labels not in val (typo?):", stray)
H = {k: v for k, v in H.items() if k[0] in VAL}
C = load(con.execute("SELECT run_id, brand_id, rec_code, caveat, rank, tone FROM labels "
                     "WHERE run_id IN (SELECT run_id FROM samples WHERE sample='val')"))

# Cohen's kappa: observed agreement corrected for the agreement expected by chance
def kappa(a, b):
    n = len(a); po = sum(x == y for x, y in zip(a, b)) / n
    pe = sum(a.count(l) / n * b.count(l) / n for l in set(a) | set(b))
    return po, (None if pe == 1 else (po - pe) / (1 - pe))

dis = []
def report(name, units, f, use_kappa=True):
    pairs = [f(u) for u in units]
    if not pairs: print(f"{name:<12} no units"); return
    po, k = kappa([p[0] for p in pairs], [p[1] for p in pairs])
    ks = "" if not use_kappa else ("kappa=n/a (no variation)" if k is None else f"kappa={k:.2f} {'PASS' if k >= PASS else 'BELOW ' + str(PASS)}")
    print(f"{name:<12} n={len(pairs):<4} agree={po:.0%}  {ks}")
    dis.extend((u[0], u[1], name, x, y) for u, (x, y) in zip(units, pairs) if x != y)

# Mention agreement covers every tracked brand in every answer, so absences count too
grid = [(a, b) for a in VAL for b in TRACKED]
report("mentioned", grid, lambda u: (int(u in H), int(u in C)))
both = sorted(set(H) & set(C))
report("rec_yes", both, lambda u: (H[u]["rec"] in YES, C[u]["rec"] in YES))
report("rec_code", both, lambda u: (H[u]["rec"], C[u]["rec"]))
report("caveat", [u for u in both if H[u]["rec"] in YES and C[u]["rec"] in YES], lambda u: (H[u]["cav"], C[u]["cav"]))
report("tone", both, lambda u: (H[u]["tone"], C[u]["tone"]))
report("rank", both, lambda u: (H[u]["rank"], C[u]["rank"]), use_kappa=False)

only_h, only_c = sorted(set(H) - set(C)), sorted(set(C) - set(H))
print(f"\nBrands found only by hand: {len(only_h)} | only by the LLM: {len(only_c)}")
dis += [(a, b, "presence", "hand", "-") for a, b in only_h] + [(a, b, "presence", "-", "llm") for a, b in only_c]

print("\nrec_code confusion (rows = hand, columns = LLM):")
codes = sorted({H[u]["rec"] for u in both} | {C[u]["rec"] for u in both})
cm = Counter((H[u]["rec"], C[u]["rec"]) for u in both)
print(" " * 13 + "".join(f"{c[:11]:>12}" for c in codes))
for r in codes: print(f"{r[:12]:<13}" + "".join(f"{cm[(r, c)]:>12}" for c in codes))

with open("data/kappa_disagreements.csv", "w", newline="", encoding="utf-8-sig") as f:
    w = csv.writer(f); w.writerow(["answer_id", "brand", "field", "hand", "llm"]); w.writerows(dis)
print(f"\n{len(dis)} disagreements -> data/kappa_disagreements.csv")
