import os
import sys

from hypothesis import HealthCheck, settings
from hypothesis import strategies as st

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

# Hat giong co dinh + so mau vua phai de CI tai lap duoc (yeu cau R4)
settings.register_profile("ci", max_examples=120, derandomize=True, deadline=None,
                          suppress_health_check=[HealthCheck.too_slow])
settings.register_profile("mutation", max_examples=25, derandomize=True, deadline=None,
                          suppress_health_check=[HealthCheck.too_slow])
settings.load_profile(os.environ.get("HYPOTHESIS_PROFILE", "ci"))


@st.composite
def incomplete_functions(draw, min_n=1, max_n=5):
    """Ham Boole khong day du ngau nhien: (n, on, dc) duoi dang mat na."""
    n = draw(st.integers(min_n, max_n))
    size = 1 << n
    vals = draw(st.lists(st.sampled_from("001-"), min_size=size, max_size=size))
    on = sum(1 << m for m, v in enumerate(vals) if v == "1")
    dc = sum(1 << m for m, v in enumerate(vals) if v == "-")
    return n, on, dc
