# AI colleague: search your documents with GraphRAG and LangGraph

Code for a two-part article series:

1. **[Building an AI colleague that searches your documents with GraphRAG and LangGraph](https://ahmedesamy.hashnode.dev/building-an-ai-colleague-that-searches-your-documents-with-graphrag-and-langgraph)**
2. **[Keeping AI answers trustworthy when your documents describe retired systems](https://ahmedesamy.hashnode.dev/keeping-ai-answers-trustworthy-when-your-documents-describe-retired-systems)**

The colleague answers questions from your company documents, shows its sources, and warns you when a source probably describes a retired system. GraphRAG indexes the documents. A small, fixed LangGraph workflow (classify, search, check, answer) runs around it. The two posts explain the design. This repository holds the code.

## Files

| File | What it does |
| --- | --- |
| `convert_docs.py` | Converts exported Word, Excel, PowerPoint, PDF and other files into text files GraphRAG can index (MarkItDown, Docling for PDFs) |
| `kb.py` | Loads the GraphRAG index, runs local or global search, and labels each source with its status |
| `registry.py` | Loads the system list and writes warnings when an answer names a retired system |
| `colleague.py` | The LangGraph workflow: classify, search, check, answer |
| `server.py` | A small FastAPI server with `/ask`, `/flag` and `/reload` |
| `score_docs.py` | Labels every document as current, obsolete, mixed, unknown or general, using the graph and the system list |
| `review_queue.py` | Lists the documents system owners should decide on, most important first |
| `golden_check.py` | Checks a new index against a fixed set of real questions before it goes live |
| `system_list.example.csv` | Example system list |
| `golden_questions.example.json` | Example golden questions |

## Quick start

Python 3.10 to 3.12.

```bash
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
sudo apt install libreoffice      # only needed for old .doc and .ppt files
docling-tools models download     # once: the layout models Docling uses for PDFs

graphrag init --root kb           # then set GRAPHRAG_API_KEY in kb/.env
python convert_docs.py exported_docs/ kb/input/
graphrag prompt-tune --root kb
graphrag index --root kb

cp system_list.example.csv system_list.csv          # replace with your own systems
cp golden_questions.example.json golden_questions.json   # replace with your own questions
python score_docs.py kb/output
export ANTHROPIC_API_KEY=...                          # or change the model in colleague.py
uvicorn server:app --port 8000
```

Ask a question:

```bash
curl -X POST localhost:8000/ask -H "Content-Type: application/json" \
     -d '{"question": "How do I approve a purchase order?"}'
```

The colleague works without `system_list.csv`. It then answers and cites its sources, but can't warn about outdated ones.

## Routines

| Routine | When | Commands |
| --- | --- | --- |
| Re-score | Daily, and when the system list or owners' decisions change | `python score_docs.py kb/output`, then `POST /reload` |
| Incremental update | Nightly | `convert_docs.py`, `graphrag update --root kb`, `golden_check.py kb/update_output`, swap the index, re-score, `POST /reload` |
| Full rebuild | Monthly or quarterly | `graphrag index` in a staging copy, `golden_check.py`, swap, re-score |
| Review queue | Weekly | `python review_queue.py`, owners record decisions in `doc_overrides.csv` |

Schedule them with whatever your platform team uses, for example Azure Databricks jobs. Keep the previous index so you can switch back at once.

## Project files created at run time

```
exported_docs/          documents exported from your document stores, in original formats
kb/                     GraphRAG project: settings.yaml, input/ (converted text), output/
conversion_report.csv   what was converted, skipped or flagged on the last run
kb/doc_status.csv       estimated status of every document (written by score_docs.py)
kb/query_log.jsonl      which documents answered which questions (written by the colleague)
system_list.csv         live and retired systems (owned by IT)
doc_overrides.csv       owners' decisions about specific documents
feedback.csv            current sources users reported as outdated
```

## Notes

- Indexing sends the text of every document to the LLM configured in `kb/settings.yaml`. Use a model your company has approved, for example Azure OpenAI in your own tenant.
- Written for GraphRAG 3.3.0 and LangChain/LangGraph 1.x. GraphRAG's output layout can change between versions, so check `update_output/` before automating the nightly swap.
