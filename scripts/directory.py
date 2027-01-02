"""Refresh the public symbol directory from SEC data. Pass the downloaded JSON file."""

import json
import re
import sys
from pathlib import Path

source = json.loads(Path(sys.argv[1]).read_text())
symbols = {
    row["ticker"]: [int(row["cik_str"]), row["title"]]
    for row in source.values()
    if re.fullmatch("[A-Z0-9.-]{1,10}", row["ticker"])
}
Path("service/tickers.json").write_text(json.dumps(symbols, separators=(",", ":")) + "\n")
