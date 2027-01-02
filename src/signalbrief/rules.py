import json
import re
from pathlib import Path

RULES = json.loads(Path(__file__).with_name("rules.json").read_text(encoding="utf8"))
IGNORE = set(RULES["ignore"].split())
SENTENCE = re.compile(r"\S[\s\S]*?(?:[.!?](?=\s|$)|(?=\n|$))")


def tokens(text: str) -> set[str]:
    return {
        RULES["aliases"].get(w, w)
        for w in re.findall(r"[a-z0-9]+", text.lower())
        if w not in IGNORE
    }


NUMBER = re.compile(RULES["number"], re.I)
