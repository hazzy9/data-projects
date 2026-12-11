"""Collect answers and cited sources from ChatGPT and Gemini and store them in data/geo.db.

Each question is sent to each platform --runs times. Answers already stored with status 'ok' are skipped, 
so an interrupted collection can be resumed by running the same command again.

Code to run:
python src/collect.py --platforms chatgpt --runs 1 --limit 3 # (step 1) pilot run: 3 questions, 1 run
python src/collect.py --platforms chatgpt gemini --runs 3 # (step 2) full collection : rest of the questions, 3 runs
"""
import argparse, json, os, sqlite3, time
from datetime import datetime, timezone
from urllib.parse import urlparse
from dotenv import load_dotenv

load_dotenv()
DB = "data/geo.db"
OPENAI_MODEL = os.getenv("OPENAI_MODEL", "gpt-6-luna")
GEMINI_MODEL = os.getenv("GEMINI_MODEL", "gemini-3.5-flash-lite")

# Each platform function returns the same fields, so the collection loop treats platforms alike.
def ask_chatgpt(question):
    from openai import OpenAI
    r = OpenAI().responses.create(
        model=OPENAI_MODEL,
        tools=[{"type": "web_search",
                "user_location": {"type": "approximate", "country": "KR", "city": "Seoul"}}],  # localise search to a user in Seoul
        input=question)
    searches = sum(1 for it in r.output if it.type == "web_search_call")
    cites = []
    for it in r.output: # ChatGPT attaches citations as annotations on the final message
        if it.type != "message":
            continue
        for c in it.content:
            for a in (getattr(c, "annotations", None) or []):
                if getattr(a, "type", "") == "url_citation":
                    cites.append((a.url, getattr(a, "title", "") or ""))
    u = getattr(r, "usage", None)
    return dict(text=r.output_text, searches=searches, cites=cites,
                in_tok=getattr(u, "input_tokens", None), out_tok=getattr(u, "output_tokens", None),
                raw=r.model_dump_json(), model=OPENAI_MODEL)

def _gemini_client():
    from google import genai
    if os.getenv("GEMINI_BACKEND") == "vertex": 
        return genai.Client(vertexai=True, project=os.environ["GOOGLE_CLOUD_PROJECT"],
                            location=os.getenv("GOOGLE_CLOUD_LOCATION", "global"))
    return genai.Client()                       

def ask_gemini(question):
    from google.genai import types
    client = _gemini_client()              
    r = client.models.generate_content(
        model=GEMINI_MODEL, contents=question,
        config=types.GenerateContentConfig(tools=[types.Tool(google_search=types.GoogleSearch())]))
    gm = r.candidates[0].grounding_metadata     
    searches = len(gm.web_search_queries or []) if gm else 0
    cites = [(ch.web.uri, ch.web.title or "") for ch in (gm.grounding_chunks or []) if ch.web] if gm else []
    u = getattr(r, "usage_metadata", None)
    return dict(text=r.text or "", searches=searches, cites=cites,
                in_tok=getattr(u, "prompt_token_count", None), out_tok=getattr(u, "candidates_token_count", None),
                raw=r.model_dump_json(), model=GEMINI_MODEL)

PLATFORMS = {"chatgpt": ask_chatgpt, "gemini": ask_gemini}

def domain_of(url, title):
    d = urlparse(url).netloc.lower().removeprefix("www.")
    if "vertexaisearch" in d or "googleapis" in d:
        d = (title or "").lower().removeprefix("www.")
    return d

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--platforms", nargs="+", default=["chatgpt"])
    ap.add_argument("--runs", type=int, default=3)
    ap.add_argument("--limit", type=int, default=None, help="only the first N questions (pilot)")
    ap.add_argument("--sleep", type=float, default=1.0)
    a = ap.parse_args()

    con = sqlite3.connect(DB)
    con.executescript(open("src/schema.sql", encoding="utf-8").read())
    qs = con.execute("SELECT query_id, text FROM queries ORDER BY query_id").fetchall()[: a.limit]
    done = {r[0] for r in con.execute("SELECT run_id FROM runs WHERE status='ok'")}
    total = len(qs) * len(a.platforms) * a.runs
    n = ok = err = searches = 0
    for run_index in range(1, a.runs + 1):   
        for qid, text in qs:
            for p in a.platforms:
                n += 1
                run_id = f"{p}_{qid}_r{run_index}"
                if run_id in done:
                    continue
                for attempt in range(3):           
                    try:
                        res = PLATFORMS[p](text)
                        break
                    except Exception as e:
                        res, last = None, str(e)[:500]
                        time.sleep(5 * (attempt + 1))
                now = datetime.now(timezone.utc).isoformat(timespec="seconds")
                con.execute("DELETE FROM runs WHERE run_id=?", (run_id,))
                con.execute("DELETE FROM citations WHERE run_id=?", (run_id,))
                if res is None:
                    err += 1
                    con.execute("INSERT INTO runs (run_id,query_id,platform,model,run_index,collected_at,status,error) VALUES (?,?,?,?,?,?,?,?)",
                                (run_id, qid, p, OPENAI_MODEL if p == "chatgpt" else GEMINI_MODEL, run_index, now, "error", last))
                    print(f"[{n}/{total}] {run_id}  ERROR  {last[:120]}")
                else:
                    ok += 1; searches += res["searches"]
                    con.execute("INSERT INTO runs VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?)",
                                (run_id, qid, p, res["model"], run_index, now, "ok", res["text"], res["searches"],
                                 res["in_tok"], res["out_tok"], res["raw"], None))
                    for pos, (url, title) in enumerate(res["cites"], 1):
                        con.execute("INSERT INTO citations VALUES (?,?,?,?,?)", (run_id, pos, url, domain_of(url, title), title))
                    print(f"[{n}/{total}] {run_id}  ok  {len(res['text'])} chars | {res['searches']} searches | {len(res['cites'])} citations")
                con.commit()
                time.sleep(a.sleep)
    print(f"\nDone. ok={ok} error={err} new searches={searches} "
          f"(ChatGPT search fee ≈ ${searches*0.01:.2f} if all ChatGPT; check the provider dashboards for the real bill)")

if __name__ == "__main__":
    main()
