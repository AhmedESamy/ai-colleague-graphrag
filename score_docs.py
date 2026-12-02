# score_docs.py: estimate each document's status from the graph and the system list
# usage: python score_docs.py kb/output        -> writes kb/doc_status.csv
import sys
from pathlib import Path
import pandas as pd
from registry import load_registry

out = Path(sys.argv[1] if len(sys.argv) > 1 else "kb/output")
reg = load_registry()
docs = pd.read_parquet(out / "documents.parquet")
units = pd.read_parquet(out / "text_units.parquet")
entities = pd.read_parquet(out / "entities.parquet")
rels = pd.read_parquet(out / "relationships.parquet")


old_names = list(reg[reg.status == "retired"].name)
new_names = list(reg[reg.status == "active"].name)

# 1. seed entities that are the systems themselves
names = entities.title.str.lower()
old_seed = set(entities.title[names.apply(lambda n: any(p in n for p in old_names))])
new_seed = set(entities.title[names.apply(lambda n: any(p in n for p in new_names))])


# 2. neighbours tied to only one side join that side; shared ones are ignored
def neighbours(seed: set) -> set:
    return set(rels[rels.source.isin(seed)].target) | set(rels[rels.target.isin(seed)].source)


old_side = old_seed | (neighbours(old_seed) - neighbours(new_seed) - new_seed)
new_side = new_seed | (neighbours(new_seed) - neighbours(old_seed) - old_seed)
side = {e: "old" for e in old_side} | {e: "new" for e in new_side}
entity_name = dict(zip(entities.id, entities.title))

# 3. score every document
rows = []
for doc in docs.itertuples():
    ents = [
        entity_name.get(eid)
        for ids in units[units.document_id == doc.id].entity_ids
        if ids is not None
        for eid in ids
    ]
    text = doc.text.lower()
    old_ev = sum(side.get(e) == "old" for e in ents) + sum(text.count(p) for p in old_names)
    new_ev = sum(side.get(e) == "new" for e in ents) + sum(text.count(p) for p in new_names)
    total = old_ev + new_ev

    # 4. label
    if total == 0:
        status, confidence = "general", 1.0
    else:
        share_old = old_ev / total
        confidence = round(abs(share_old - 0.5) * 2, 2)  # 0 = evenly split, 1 = one-sided
        if share_old >= 0.8:
            status = "obsolete"
        elif share_old <= 0.2:
            status = "current"
        elif min(old_ev, new_ev) >= 3:
            status = "mixed"
        else:
            status = "unknown"
    rows.append(dict(title=doc.title, status=status, confidence=confidence,
                     old_evidence=old_ev, new_evidence=new_ev))

result = pd.DataFrame(rows)

# 5. human decisions always win
if Path("doc_overrides.csv").exists():  # title,status,decided_by
    overrides = pd.read_csv("doc_overrides.csv").set_index("title")
    for i, title in result.title.items():
        if title in overrides.index:
            result.loc[i, ["status", "confidence"]] = [overrides.loc[title, "status"], 1.0]

result.to_csv(out.parent / "doc_status.csv", index=False)
print(result.status.value_counts().to_string())
