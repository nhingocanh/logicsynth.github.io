from pathlib import Path
import json, sys
file=Path(sys.argv[1] if len(sys.argv)>1 else "coverage.json")
totals=json.loads(file.read_text())["totals"]
covered,total=totals["covered_branches"],totals["num_branches"]
if not total: raise SystemExit("No branches measured")
percentage=100*covered/total
print(f"Core branch coverage: {covered}/{total} = {percentage:.2f}%")
raise SystemExit(0 if percentage>=85 else 1)
