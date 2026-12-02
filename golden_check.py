# golden_check.py: fail the job if a candidate index answers worse
import asyncio, json, shutil, sys, tempfile
from pathlib import Path
from kb import GraphRAGIndex

candidate = Path(sys.argv[1])
cases = json.loads(Path("golden_questions.json").read_text())
# [{"q": "How do I approve a PO?", "must": ["NewERP"], "must_not": ["press F7"]}, ...]


async def main() -> int:
    tmp = Path(tempfile.mkdtemp())          # a throwaway project around the candidate output
    shutil.copy("kb/settings.yaml", tmp / "settings.yaml")
    shutil.copy("kb/.env", tmp / ".env")
    shutil.copytree(candidate, tmp / "output")
    index = GraphRAGIndex(str(tmp))

    failures = 0
    for case in cases:
        answer = (await index.ask(case["q"])).answer.lower()
        ok = all(w.lower() in answer for w in case["must"]) and not any(
            w.lower() in answer for w in case.get("must_not", [])
        )
        failures += not ok
        print("PASS" if ok else "FAIL", case["q"])
    return 0 if failures <= max(1, len(cases) // 10) else 1   # allow up to 10% misses


sys.exit(asyncio.run(main()))
