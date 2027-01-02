"""Exercise the public JS reader against the Python pipeline's output."""

import json
import shutil
import subprocess
from pathlib import Path

import pytest

from signalbrief import run_briefing
from signalbrief.models import SourceDocument
from signalbrief.replay import read_inputs

ROOT = Path(__file__).resolve().parents[1]
ASSETS = ROOT / "docs" / "assets"


def test_shared_data():
    for name in ["rules.json", "archives.json"]:
        assert (ASSETS / name).read_bytes() == (ROOT / "src" / "signalbrief" / name).read_bytes()


@pytest.mark.skipif(not shutil.which("node"), reason="Node 20+ needed for browser parity")
def test_browser_engine():
    cases = []
    for name, questions in {
        "NVIDIA": [
            "data centre revenue",
            "growth",
            "gross margin",
            "export restrictions",
            "H20",
            "total revenue",
            "payroll",
        ],
        "Microsoft": [
            "Cloud revenue",
            "Azure growth",
            "operating income",
            "revenue",
            "total revenue",
        ],
    }.items():
        cases.extend(run_briefing(q, archive=name) for q in questions)
    cases.append(
        run_briefing(
            "costs",
            sources=[
                SourceDocument(
                    title="Your text",
                    url="https://local.invalid/notes",
                    content="📈 Notes. Costs rose 2.25%. Costs were €23.50.",
                )
            ],
        )
    )
    engine = """
    import {brief} from './engine.mjs';
    import {readFileSync} from 'node:fs';
    const rules=JSON.parse(readFileSync('rules.json'));
    const cases=JSON.parse(readFileSync(0,'utf8'));
    console.log(JSON.stringify(cases.map(b=>brief(b.topic,b.sources,rules,b.mode==='archive'))));
    """
    rows = json.loads(
        subprocess.check_output(
            ["node", "--input-type=module", "-e", engine],
            cwd=ASSETS,
            input=json.dumps([b.model_dump(mode="json") for b in cases]).encode(),
        )
    )
    for py, js in zip(cases, rows, strict=True):
        assert [v for e in js["evidence"] for v in e["figures"]] == [m.value for m in py.metrics]
        assert [(e["quote"], e["start"], e["end"]) for e in js["evidence"]] == [
            (f.fact, f.evidence.start, f.evidence.end) for f in py.key_facts
        ]
        if js["trend"]:
            assert js["trend"]["delta"] in py.executive_summary
        topic, opts = read_inputs(json.dumps(js).encode())
        assert run_briefing(topic, **opts).key_facts == py.key_facts
