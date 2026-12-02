# server.py: run with: uvicorn server:app --port 8000
import csv
from pathlib import Path
from fastapi import FastAPI
from pydantic import BaseModel
import colleague as c

app = FastAPI()


class Question(BaseModel):
    question: str


class Flag(BaseModel):
    title: str          # the source document the user says is outdated
    comment: str = ""


@app.post("/ask")
async def ask(q: Question):
    result = await c.colleague.ainvoke({"question": q.question})
    return {"answer": result["answer"], "sources": result["sources"], "warnings": result["warnings"]}


@app.post("/flag")
def flag(f: Flag):
    new = not Path("feedback.csv").exists()
    with open("feedback.csv", "a", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh)
        if new:
            w.writerow(["title", "comment"])
        w.writerow([f.title, f.comment])
    return {"ok": True}


@app.post("/reload")
def reload():
    c.kb.reload()                    # new index and new doc_status.csv
    c.registry = c.load_registry()   # new system list
    return {"ok": True}
