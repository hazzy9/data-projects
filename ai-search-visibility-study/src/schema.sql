-- SQLite schema for the AI search visibility study.
-- brands: the 10 tracked brands. queries: the 30 test questions.
CREATE TABLE IF NOT EXISTS brands  (brand_id TEXT PRIMARY KEY, name_ko TEXT, aliases TEXT, type TEXT, official_domain TEXT);
CREATE TABLE IF NOT EXISTS queries (query_id TEXT PRIMARY KEY, text TEXT, intent TEXT, branded INTEGER, home_turf INTEGER, topic TEXT, area TEXT);

--runs: one row per answer (question x platform x repetition).
--Failed calls are stored with status = 'error' and excluded from every denominator.
CREATE TABLE IF NOT EXISTS runs (
  run_id TEXT PRIMARY KEY, query_id TEXT, platform TEXT, model TEXT, run_index INTEGER,
  collected_at TEXT, status TEXT,
  answer_text TEXT, n_searches INTEGER, input_tokens INTEGER, output_tokens INTEGER,
  raw_json TEXT, error TEXT);

-- citations:one row per source cited in an answer.
CREATE TABLE IF NOT EXISTS citations (run_id TEXT, position INTEGER, url TEXT, domain TEXT, title TEXT);

--The labels table is created by label_claude.py and the samples table by make_samples.py.
