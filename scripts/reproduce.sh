#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
mkdir -p evidence docs
exec > >(tee evidence/run.log) 2>&1
: "${ESPRESSO:?Set ESPRESSO to the absolute path of the Espresso executable}"
export PYTHONHASHSEED=0
python -m mypy logicsynth
python -m coverage run --branch --source=backend,logicsynth,logicsynth_api -m pytest tests -v
python -m coverage json -o evidence/backend.json
python -m coverage json --include='backend/engine/*' -o evidence/core.json
python scripts/check_branch_coverage.py evidence/core.json
python -m coverage json --include='backend/engine/*,logicsynth/*' -o evidence/merged.json
python scripts/check_branch_coverage.py evidence/merged.json
python scripts/mutation_engine.py
python scripts/exhaustive.py
python scripts/n1.py
(cd frontend && npm ci --no-audit && npm test && npm run typecheck && npm run build)
python scripts/browser_qa.py
(cd lean && lake build && lean -DwarningAsError=true LogicSynth.lean)
python scripts/performance.py | tee evidence/performance.json
python scripts/profile_qmc.py
python scripts/profile_verification.py
python -m benchmarks.profile_verify
python -m benchmarks.runner --espresso "$ESPRESSO" --repeats 5
python -c 'import json; assert json.load(open("benchmarks/results.json"))["status"]=="pass"'
echo REPRODUCTION_OK
