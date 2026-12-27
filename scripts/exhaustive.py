from pathlib import Path
import itertools,sys
sys.path[:0]=[str(Path(__file__).resolve().parents[1]/p) for p in ('tests','.')]
from test_academic import Academic
case=Academic()
for i,row in enumerate(itertools.product([0,1,'X'],repeat=8),1):
    case.check_joint(row,2)
print(i,'two-output ternary specs passed for SOP/POS, three solver modes and three libraries')
