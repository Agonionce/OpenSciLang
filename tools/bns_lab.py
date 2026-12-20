"""Build the offline table for the binary neutron star disk-mass experiment.

Nedora et al. (2021), summary_table.csv, https://doi.org/10.5281/zenodo.4283517
CC BY 4.0, https://creativecommons.org/licenses/by/4.0/
Adapted from the 119-row excerpt in tools/bns_disk_benchmark.py. Keep its
order and lighter-star convention, drop tidal deformability and group labels.
Columns are C1 (dimensionless), M1, M2 and Mdisk (all three in solar masses).
"""

import ast
import json
from decimal import Decimal
from pathlib import Path


def _rows(source: str) -> list[list[str]]:
    # Read the numeric tokens before Python can round the decimals to floats.
    # AST column offsets are byte offsets in the UTF-8 source.
    lines = source.encode("utf-8").splitlines()
    tables = [
        node.value for node in ast.parse(source).body
        if isinstance(node, ast.Assign) and any(
            isinstance(t, ast.Name) and t.id == "NEDORA_119" for t in node.targets
        )
    ]
    if len(tables) != 1 or not isinstance(tables[0], ast.Tuple) or len(tables[0].elts) != 119:
        raise ValueError("Expected the 119-row Nedora table")

    def decimal(node: ast.expr) -> Decimal:
        if not isinstance(node, ast.Constant) or type(node.value) not in (int, float):
            raise ValueError("Expected a numeric literal")
        token = lines[node.lineno - 1][node.col_offset:node.end_col_offset]
        return Decimal(token.decode("ascii"))

    rows = []
    for row in tables[0].elts:
        if not isinstance(row, ast.Tuple) or len(row.elts) != 6:
            raise ValueError("Expected six fields per benchmark row")
        c, m1, m2, y = (decimal(row.elts[i]) for i in (0, 1, 2, 4))
        if not (c > 0 and 0 < m1 <= m2 and y >= 0):
            raise ValueError("Invalid compactness, star ordering or disk mass")
        rows.append([format(value, "f") for value in (c, m1, m2, y)])
    return rows


def payload() -> str:
    """Return one script element containing only arrays of decimal strings."""
    source = Path(__file__).with_name("bns_disk_benchmark.py").read_text(encoding="utf-8")
    data = json.dumps(_rows(source), separators=(",", ":"))
    return f'<script id="bns-rows" type="application/json">{data}</script>'


if __name__ == "__main__":
    print(payload())
