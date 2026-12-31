from dashboard.criteria import coarse_runs, cycles, phases


def test_cycles_and_phases():
    assert coarse_runs("RRWWC") == [("R", 2), ("W", 2), ("C", 1)]
    assert cycles("RRWCRWWCCW") == 2  # reads between edit and check do not break a cycle
    assert phases("R" * 20 + "W" * 15 + "C" * 15, window=10) == "R W C"
    assert phases("") == ""
