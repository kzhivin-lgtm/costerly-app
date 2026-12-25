"""Run the staging profile in a clean process without affecting the production-profile suite."""
import json
import os
from pathlib import Path
import subprocess
import sys
from copy import deepcopy

from tools import check_detection_gate as gate


def test_detection_gate_rejects_stale_code_changes_and_missing_connections():
    baseline = json.loads(gate.source(gate.MAP))
    assert gate.verify(baseline)==[]
    for key in ("1.4","2.2","2.4","2.9"):
        edited = deepcopy(baseline)
        edited['blocks'][key]['consumers'] = ['missing']
        assert gate.verify(edited, baseline)
    def changed_prompt(spec):
        value = gate.component(spec)
        return value + ' changed' if 'ocr_contract.py' in spec else value
    assert any('2.2' in s for s in gate.verify(baseline,read=changed_prompt))
    edited = deepcopy(baseline)
    del edited['blocks']['2.3']
    edited['count'] -= 1
    assert any('unapproved deletion' in s for s in gate.verify(edited,baseline))


def test_detection_13_offline():
    subprocess.run([sys.executable,'-m','pytest','-q','--tb=short','tests/detection13_offline.py'],
                   env={**os.environ,"COSTERLY_DETECTION_VERSION":"13.1"},check=True,
                   cwd=Path(__file__).resolve().parents[1],timeout=120)
