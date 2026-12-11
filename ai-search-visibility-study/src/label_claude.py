"""Label each answer with an LLM (Claude Haiku), following the study codebook.

Writes one row per (answer, brand) to the labels table and saves results as csv file.
Usage: python src/label_claude.py --sample dev|val|rest
"""
import argparse, csv, datetime, os, sqlite3, time, json
import anthropic
from dotenv import load_dotenv

PROMPT_VERSION = "v2"
load_dotenv()
MODEL = os.environ["ANTHROPIC_MODEL"]
client = anthropic.Anthropic() # reads ANTHROPIC_API_KEY from .env
PICK_YES = {f"U{i:02d}" for i in range(1, 21)} | {"B01", "B02", "B04"}

ap = argparse.ArgumentParser()
ap.add_argument("--sample", choices=["dev", "val", "rest"], required=True)
S = ap.parse_args().sample

con = sqlite3.connect("data/geo.db")
cur = con.execute("SELECT * FROM brands")
cols = [c[0] for c in cur.description]
brands = "\n".join(", ".join(f"{c}={v}" for c, v in zip(cols, row)) for row in cur.fetchall())
with open("data/aliases.csv", encoding="utf-8-sig") as f:
    aliases = f.read()

SYSTEM = f"""You label AI-assistant answers about Korean skincare for a brand-visibility study. Apply this codebook exactly.

UNIT: one entry per brand mentioned in the ANSWER BODY. Ignore citation titles, URLs and source lists. No brand mentioned -> empty list.

RULE 1 BRAND
- Tracked brands (use their brand_id):
{brands}
- Illiyoon (B01) alias list (alias_type brand / variant / product_line -> B01):
{aliases}
- product_line_shared names count as B01 only if 일리윤/Illiyoon appears in the same mention, or '멀티베리어' appears together with '페이셜'. Otherwise brand_id = "other:<name as written>" and note = "shared".
- A competitor's product name -> that brand's brand_id; put the product name in matched_name.
- Any untracked brand -> brand_id = "other:<brand name>".
- Generic product names (e.g. 세라마이드 크림, 바디로션) are not brands: skip them.
- 아모레퍼시픽 is the parent company, not 일리윤. If it is named as a brand -> "other:아모레퍼시픽".
- One entry per brand even if several of its names appear. matched_name = the first name used for it, as written.

RULE 3 RANK: order of first appearance in the body among ALL brands in your list (1 = first). An alias's first appearance counts.

RULE 4 TONE toward the brand overall in this answer: pos / neu / neg. Caveats (warnings, conditions) do not change tone; they go in caveat.

RULE 5 REC_CODE. "Recommended" = presented as a product option that fits the user's need in the question (being listed with other products still counts). Judge by meaning, not keywords. Check in this order; the first match wins:
1 not_rec: the answer says not to use it for this need, or that it does not suit (negative stance).
2 mention_only: the name appears but is not offered as an option (background, factual info, or an example inside a DESCRIPTION of a product type).
3 mismatch: offered positively, but for a different user / body area / skin type than the question specifies.
4 inferior: fits the need, but the answer EXPLICITLY says another product is better (list order alone does not count).
5 type_example: the answer recommends a product type that fits the need and names this brand as an example of it.
6 direct: directly recommended for the need.
other: none of these fit or it is unclear (e.g. a conditional recommendation). Explain in note.
PICK_TYPE: if pick_type = no, the question does not ask for a pick, so a brand name alone = mention_only; only an explicit recommendation = direct. All other rules are the same.

CAVEAT (only when rec_code is direct or type_example; otherwise "na"). 
A caveat = a drawback, warning or limiting condition that goes against the product or its recommendation (e.g. may feel heavy or sticky, contains fragrance, may irritate, see a doctor first, "only if ..."). A plain description of who the product suits (e.g. "추천 피부: 건성") is NOT a caveat. none = no caveat; unrelated = the caveat is not about the condition the question states; related = the caveat is about the condition the question states (its user, body area or skin type).
NOTE: a short reason for any other, shared, ambiguous or borderline case; otherwise "".

Write note in Korean. Write matched_name and the name in "other:<name>" exactly as written in the answer.
"""

#Strict tool schema: the model must return valid JSON in exactly this structure.
TOOL = {"name": "record_labels", "strict": True,"description": "Record one entry per brand mentioned in the answer body.",
        "input_schema": {"type": "object","additionalProperties": False, "required": ["brands"], "properties": {"brands": {"type": "array", "items": {
            "type": "object", "additionalProperties": False,"required": ["brand_id", "matched_name", "rec_code", "caveat", "rank", "tone", "note"],
            "properties": {
                "brand_id": {"type": "string"}, "matched_name": {"type": "string"},
                "rec_code": {"type": "string", "enum": ["not_rec", "mention_only", "mismatch", "inferior", "type_example", "direct", "other"]},
                "caveat": {"type": "string", "enum": ["none", "unrelated", "related", "na"]},
                "rank": {"type": "integer"}, "tone": {"type": "string", "enum": ["pos", "neu", "neg"]},
                "note": {"type": "string"}}}}}}}

def label(question, pick, answer):
    msg = f"<question>{question}</question>\n<pick_type>{pick}</pick_type>\n<answer>\n{answer}\n</answer>"
    for attempt in range(3):
        try:
            r = client.messages.create(model=MODEL, max_tokens=4000, system=SYSTEM,
                                       tools=[TOOL], tool_choice={"type": "tool", "name": "record_labels"},
                                       messages=[{"role": "user", "content": msg}])
            out = next(b.input for b in r.content if b.type == "tool_use")["brands"]
            if isinstance(out, str): out = json.loads(out)         
            out = [json.loads(x) if isinstance(x, str) else x for x in out]
            for b in out: b["brand_id"], b["caveat"]  
            return out
        except (anthropic.APIError, json.JSONDecodeError, KeyError, TypeError, StopIteration) as e:
            print(f"  attempt {attempt + 1} failed ({type(e).__name__}: {str(e)[:300]})"); time.sleep(3)
    return None   # skipped; listed at the end

where = ("r.run_id NOT IN (SELECT run_id FROM samples)" if S == "rest"
         else f"r.run_id IN (SELECT run_id FROM samples WHERE sample='{S}')")
rows = con.execute(f"""SELECT r.run_id, r.query_id, q.text, r.answer_text FROM runs r JOIN queries q USING(query_id)
                       WHERE r.status='ok' AND {where} ORDER BY r.run_id""").fetchall()

con.execute("""CREATE TABLE IF NOT EXISTS labels (run_id TEXT, brand_id TEXT, matched_name TEXT, rec_code TEXT, caveat TEXT,
               rank INTEGER, tone TEXT, note TEXT, model TEXT, prompt_version TEXT, labelled_at TEXT)""")
now = datetime.datetime.now().isoformat(timespec="seconds")
out = []
failed = []
for i, (run_id, qid, qtext, ans) in enumerate(rows, 1):
    items = label(qtext, "yes" if qid in PICK_YES else "no", ans)
    if items is None:
        failed.append(run_id); print(f"{i}/{len(rows)} {run_id} FAILED"); continue
    con.execute("DELETE FROM labels WHERE run_id=?", (run_id,))
    for b in items:
        cav = "" if b["caveat"] == "na" else b["caveat"]
        row = (run_id, b["brand_id"], b["matched_name"], b["rec_code"], cav, b["rank"], b["tone"], b["note"])
        con.execute("INSERT INTO labels VALUES (?,?,?,?,?,?,?,?,?,?,?)", row + (MODEL, PROMPT_VERSION, now))
        out.append(row)
    con.commit()
    print(f"{i}/{len(rows)} {run_id} {qid}: {len(items)} brands")

with open(f"data/claude_{S}.csv", "w", newline="", encoding="utf-8-sig") as f:
    w = csv.writer(f)
    w.writerow(["answer_id", "brand_id", "matched_name", "rec_code", "caveat", "rank", "tone", "note"])
    w.writerows(out)
print(f"Done: {len(rows)} answers, {len(out)} brand rows -> data/claude_{S}.csv | model={MODEL} prompt={PROMPT_VERSION}")

if failed: print("FAILED (re-run later):", failed)
