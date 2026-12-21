"""Check arXiv:2511.08784v1, Table 1 (p. 4), using only printed scores."""
from decimal import Decimal, localcontext
import sys

from tools.common_scale import common_scale, largest_common_scales


# Model, MSE, R² in source order. Trailing zeros set the rounding intervals.
TABLE = (
    ("PyOperon", "0.002697", "0.611964"),
    ("PySR_Free_Ext", "0.002751", "0.604268"),
    ("PySR_Free_M12", "0.002789", "0.598510"),
    ("PySR_Template_Ext", "0.002827", "0.593230"),
    ("Lund25", "0.002910", "0.581383"),
    ("PySR_Free_All", "0.003029", "0.564164"),
    ("PySR_Template_LLM", "0.003156", "0.545986"),
    ("PySR_Template_All", "0.003322", "0.522114"),
    ("PySR_Free_Core", "0.003340", "0.520834"),
    ("Krüger20", "0.003665", "0.472704"),
    ("PySR_Template_Core", "0.005263", "0.242850"),
    ("Radice18", "0.006179", "0.111014"),
)


def scale_rows():
    """For centered R² on the same targets, MSE = (SST/n) × (1 − R²)."""
    with localcontext() as ctx:
        ctx.prec = 7
        return tuple((name, mse, format(1 - Decimal(r2), ".6f")) for name, mse, r2 in TABLE)


def main():
    rows = scale_rows()
    print("Table 1: shared B = SST/n for the same equally weighted targets and centered R^2")
    print("All rows compatible:", common_scale(rows).compatible)
    for group in largest_common_scales(rows):
        excluded = [name for name, _, _ in rows if name not in group.members]
        print(f"Largest compatible group ({len(group.members)}/{len(rows)}):",
              ", ".join(group.members))
        print(f"  Lower: {group.lower} (~{float(group.lower):.10f}) by {group.lower_row}")
        print(f"  Upper: {group.upper} (~{float(group.upper):.10f}) by {group.upper_row}")
        print("  Excluded:", ", ".join(excluded) or "none")
    print("Half-place rounding intervals alone cannot identify the cause of a mismatch.")


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    main()
