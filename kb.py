# kb.py: load one GraphRAG index and search it, returning the answer plus labelled sources
import json
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
import pandas as pd
import graphrag.api as api
from graphrag.config.load_config import load_config


@dataclass
class Result:
    answer: str
    sources: list[dict] = field(default_factory=list)  # [{"title", "status", "confidence"}]


class GraphRAGIndex:
    def __init__(self, root: str, community_level: int = 2):
        self.root = Path(root)
        self.level = community_level
        self.reload()

    def reload(self):
        """(Re)load config, index tables and document statuses."""
        self.config = load_config(self.root)
        out = self.root / "output"
        read = lambda name: pd.read_parquet(out / f"{name}.parquet")
        self.entities, self.communities = read("entities"), read("communities")
        self.reports, self.relationships = read("community_reports"), read("relationships")
        self.text_units, self.documents = read("text_units"), read("documents")
        # text unit id (as shown in search results) -> document title
        titles = dict(zip(self.documents.id, self.documents.title))
        self.unit_to_doc = {
            str(u.human_readable_id): titles.get(u.document_id)
            for u in self.text_units.itertuples()
        }
        status_file = self.root / "doc_status.csv"
        self.status = (
            pd.read_csv(status_file).set_index("title").to_dict("index")
            if status_file.exists() else {}
        )

    async def ask(self, question: str, scope: str = "specific") -> Result:
        if scope == "overview":
            answer, _ = await api.global_search(
                config=self.config, entities=self.entities,
                communities=self.communities, community_reports=self.reports,
                community_level=self.level, dynamic_community_selection=True,
                response_type="Multiple Paragraphs", query=question,
            )
            result = Result(str(answer))  # built from summaries, not single documents
        else:
            answer, context = await api.local_search(
                config=self.config, entities=self.entities,
                communities=self.communities, community_reports=self.reports,
                text_units=self.text_units, relationships=self.relationships,
                covariates=None, community_level=self.level,
                response_type="Multiple Paragraphs", query=question,
            )
            result = Result(str(answer), self._label_sources(context))
        self._log(question, result)
        return result

    def _label_sources(self, context) -> list[dict]:
        sources = context.get("sources") if isinstance(context, dict) else None
        if sources is None or sources.empty:
            return []
        titles = dict.fromkeys(self.unit_to_doc.get(str(i)) for i in sources["id"])
        return [
            {
                "title": t,
                "status": self.status.get(t, {}).get("status", "unknown"),
                "confidence": self.status.get(t, {}).get("confidence", 0.0),
            }
            for t in titles if t
        ]

    def _log(self, question: str, result: Result):
        line = {
            "time": datetime.now(timezone.utc).isoformat(),
            "question": question,
            "sources": [s["title"] for s in result.sources],
        }
        with open(self.root / "query_log.jsonl", "a", encoding="utf-8") as f:
            f.write(json.dumps(line) + "\n")
