"""A table-only check for Darc et al., arXiv:2511.08784v1, Table 1.

Run with Python 3.11+. No data download, fitted coefficients or model code.
"""
from fractions import Fraction


def implied_variance(mse: str, r2: str) -> tuple[Fraction, Fraction]:
    """Enclose MSE/(1-R²) for two scores printed to six decimal places."""
    m, r = Fraction(mse), Fraction(r2)
    half = Fraction(1, 2_000_000)
    if m < half or r + half >= 1:
        raise ValueError("Need positive MSE and R² below 1 throughout the rounding boxes")
    return ((m - half) / (1 - r + half), (m + half) / (1 - r - half))


def main() -> None:
    bands = []
    for model, mse, r2 in (
        ("PySR_Free_Core", "0.003340", "0.520834"),
        ("PyOperon", "0.002697", "0.611964"),
    ):
        low, high = implied_variance(mse, r2)
        bands.append((low, high))
        print(f"{model}  [{low}, {high}]  ~  [{float(low):.12f}, {float(high):.12f}]")
    lower = max(lo for lo, _ in bands)
    upper = min(hi for _, hi in bands)
    if lower > upper:
        print(f"Disjoint by {lower - upper} solar masses squared.")
        print("No common target variance with equal weights and standard MSE and R^2.")
    else:
        print("This test cannot exclude a common target variance.")


if __name__ == "__main__":
    main()
