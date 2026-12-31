"""Run with -B in a separate interpreter so the two pilot modules cannot mix."""

import json
import sys
from pathlib import Path

lab = Path(__file__).resolve().parent.parent / "gw-robotlab-exp-003"
sys.path.insert(0, str(lab))
import evaluate as exp  # noqa: E402

if __name__ == "__main__":
    exp.verify()
    actions = exp.reference("S030")["actions"]
    for sid in exp.STARTS:
        exp.np.testing.assert_array_equal(actions, exp.reference(sid)["actions"])
    # Compare every action against the pinned script trace without calling Scripted.act.
    exp.baseline_commands = lambda config: actions
    result = exp.check(lab / "runs/exp003-v1")
    exp.require(result == exp.read(lab / "evidence/v1/audit.json"), "audit mismatch")
    exp.require(
        not any(r["invalid_count"] for r in result["reports"].values()), "invalid pair"
    )
    print(json.dumps(result))
