"""LogicSynth - trinh tong hop mach logic to hop (De tai 35, Toan roi rac VJU).

Thu vien loi: moi thuat toan trong muc "Yeu cau ve thuat toan" deu tu cai dat,
chi dung thu vien chuan Python.
"""
from .boolfunc import BoolFunction, MultiFunction, default_names
from .cover import CoverProblem, CoverResult, branch_and_bound, greedy_cover, petrick, solve
from .cube import Cube, literal_count
from .hazard import hazard_free_sop, static1_hazards
from .kmap import kmap_data, kmap_svg
from .minimize import (MultiResult, SOPResult, format_pos, format_sop, minimize_multi,
                       minimize_pos, minimize_sop, multi_output_primes)
from .netlist import Netlist, map_library, pos_netlist, sop_netlist, to_nand, to_nor
from .parser import ParseError, function_from_expr, multi_from_exprs, parse
from .pla import read_pla, write_pla
from .qm import prime_implicants, prime_implicants_naive, qm_steps
from .schematic import schematic_svg
from .verify import check_cubes, check_netlist
from .verilog import testbench, to_verilog

__version__ = "2.0.0"
__all__ = [
    "BoolFunction", "MultiFunction", "default_names", "CoverProblem", "CoverResult",
    "branch_and_bound", "greedy_cover", "petrick", "solve", "Cube", "literal_count",
    "hazard_free_sop", "static1_hazards", "kmap_data", "kmap_svg", "MultiResult",
    "SOPResult", "format_pos", "format_sop", "minimize_multi", "minimize_pos",
    "minimize_sop", "multi_output_primes", "Netlist", "map_library", "pos_netlist",
    "sop_netlist", "to_nand", "to_nor", "ParseError", "function_from_expr",
    "multi_from_exprs", "parse", "read_pla", "write_pla", "prime_implicants",
    "prime_implicants_naive", "qm_steps", "schematic_svg", "check_cubes",
    "check_netlist", "testbench", "to_verilog",
]
