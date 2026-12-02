# review_queue.py: which documents should the system owners decide on, most important first?
import json
from pathlib import Path
import pandas as pd

docs = pd.read_csv("kb/doc_status.csv").set_index("title")

# how often each document was used in answers
log = Path("kb/query_log.jsonl")
used = [t for line in log.read_text().splitlines() for t in json.loads(line)["sources"]] if log.exists() else []
docs["times_used"] = pd.Series(used, dtype=str).value_counts().reindex(docs.index).fillna(0).astype(int)

# documents users reported with the "Outdated?" button, and documents owners already decided on
reported = set(pd.read_csv("feedback.csv").title) if Path("feedback.csv").exists() else set()
decided = set(pd.read_csv("doc_overrides.csv").title) if Path("doc_overrides.csv").exists() else set()
docs["reported"] = docs.index.isin(reported)

suspected = docs.status.isin(["obsolete", "mixed", "unknown"]) & (docs.times_used > 0)
queue = docs[(suspected | docs.reported) & ~docs.index.isin(decided)]
queue = queue.sort_values(["reported", "times_used"], ascending=False)
queue.to_csv("review_queue.csv")
print(queue[["status", "times_used", "reported"]].to_string())
