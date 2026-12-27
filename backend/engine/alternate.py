"""Adapters for the bit-mask solver and single-input static-1 analysis."""
from logicsynth import BoolFunction, Cube, static1_hazards
from logicsynth.cover import CoverProblem, solve


def auto_cover(columns, patterns, covers, objective, seconds):
    index = {c: i for i, c in enumerate(sorted(columns))}
    masks = [sum(1 << index[c] for c in row) for row in covers]
    lengths = [len(p) - p.count('-') for p in patterns]
    # One primary unit outweighs every secondary unit in the entire chart.
    radix = 1 + sum(lengths) + len(patterns)
    costs = [radix + n if objective == 'terms' else
             (n + int(objective == 'combined')) * radix + 1 for n in lengths]
    problem = CoverProblem(masks, costs, len(index))
    result = solve(problem, 'auto', seconds)
    if not problem.is_cover(result.rows):
        raise ValueError('Nghiệm không phủ đủ bảng.')
    return dict(selected=set(result.rows), complete=result.optimal,
                lower_bound=int(result.lower_bound // radix),
                trace=[dict(type='optimal' if result.optimal else 'limit',
                            method=result.method, nodes=result.nodes, selected=result.rows)])


def consensus(spec, solution):
    """Add one legal edge cube for each uncovered adjacent ON pair."""
    from .minimize import format_expression
    variables = spec['variables']
    n = len(variables)
    if n > 6 or solution['form'] != 'SOP':
        return None
    outputs, risks = [], []
    for col, out in zip(spec['outputs'], solution['outputs']):
        on = sum(1 << i for i, bit in enumerate(col['values']) if bit == 1)
        f = BoolFunction(n, on)
        patterns = list(out['patterns'])
        cubes = [Cube.from_str(p) for p in patterns]
        for edge in static1_hazards(f, cubes):
            bits = list(format(edge.a, f'0{n}b'))
            bits[edge.var] = '-'
            patterns.append(''.join(bits))
            risks.append(dict(output=out['name'], variable=variables[edge.var],
                              pair=[edge.a, edge.b]))
        outputs.append(dict(name=out['name'], patterns=patterns,
                            expression=format_expression(patterns, variables, 'SOP')))
    if risks:
        return dict(form='SOP', outputs=outputs, risks=risks)
    return None
