# registry.py: load the system list and find systems mentioned in any text
from pathlib import Path
import pandas as pd


def load_registry(path: str = "system_list.csv") -> pd.DataFrame:
    if not Path(path).exists():  # no system list yet: the colleague still works, without warnings
        return pd.DataFrame(columns=["system", "status", "retired_on", "replaced_by", "name"])
    reg = pd.read_csv(path, dtype=str).fillna("")
    reg["name"] = reg.system.str.lower()
    return reg

def systems_mentioned(text: str, reg: pd.DataFrame) -> pd.DataFrame:
    return reg[reg.name.apply(lambda name: name in text.lower()).astype(bool)]


def retirement_warnings(text: str, reg: pd.DataFrame) -> list[str]:
    retired = systems_mentioned(text, reg)
    retired = retired[retired.status == "retired"]
    return [
        f"{r.system} was retired on {r.retired_on}; use {r.replaced_by} instead."
        for r in retired.itertuples()
    ]
