"""Unified phase-space benchmark for all 4 PySR dark-matter halo DFs (arXiv:2611.35205v1).

Audits Table 2 candidates (pysr-power, pysr-fitted, pysr-ratio, pysr-cutoff) plus
Table 4 Form 3 on positivity/monotonicity, central cusp vs. core limits, spherical
Poisson mass normalizability with explicit 4-regime classification, outer-slope
diagnostics, and anisotropy/tidal scope boundaries (no PySR re-execution).

Poisson source convention (Eq. 21 & Appendix B Eq. B1):
  Physical dimensionless density is
      rho_hat(Psi_hat) = rho / rho_s = N * rho_tilde(Psi_hat),
  where
      N = 4 * sqrt(2) * pi * C * q^(3/2) * B(nu + 1, 3/2)
  and the rescaled Poisson source integrated in x = k * (r / r_s) with
  k^2 = 4 * pi * N / q = 16 * sqrt(2) * pi^2 * C * q^(1/2) * B(nu + 1, 3/2) is
      rho_tilde(Psi_hat) = Psi_hat^(nu + 3/2) * F(Psi_hat),
  obeying d(Psi_hat)/dt = -m * exp(-t), d(m)/dt = exp(3t) * rho_tilde(Psi_hat)
  for t = ln x and m = -x^2 * d(Psi_hat)/dx. The residual D(t) = Psi_hat - m/x
  satisfies dD/dt = -exp(2t) * rho_tilde(Psi_hat) <= 0 monotonically, so D < 0
  forces finite truncation (x_t <= m/|D|). However, D > 0 at a finite horizon
  alone does NOT prove non-truncation; for general cutoff models (eps0 > 0),
  the Pohozaev functional
      P(x) = x^3 * (0.5 * (p')^2 + H(p)) + 0.5 * x^2 * p * p'
  (with H(p) = int_0^p rho_tilde(u) du) obeys P'(x) <= 0 once the lower bound
  nu + 3/2 + eps0 / p > 5 holds (since n_eff(u) > nu + 3/2 + eps0 / u > 5 on
  (0, p]). On exact solutions P < 0 then implies non-truncation and infinite
  mass; numerically, solve_poisson uses a noise-guarded numerical Pohozaev
  indicator (requiring both relative and absolute negative margins) and
  verifies zero crossings on near-critical polytropes (|nu - 3.5| < 0.1),
  long horizons (t_zero > 10), coarse steps (dt > 0.02), or cutoff models
  (eps0 > 0) against a halved step min(dt / 2, 0.01) (plus higher quadrature
  order max(n_quad + 16, 48) for general models) with < 5% relative crossing-
  radius agreement (|t_ref - t_base| < ln(1.05)), and checks pure-polytrope
  crossings against the exact Pohozaev radius x_poh = (n+1) m_t^2 / ((5-n) I_poly)
  to within 1% (rejecting roundoff-dominated crossings as "unresolved_horizon"
  with numerical_status="roundoff_dominated_truncation"; dt > 0.1 and
  t_max > 200 are rejected upfront).
"""
import argparse
from collections import namedtuple
import json
import math

LN10 = math.log(10.0)
MSLE_CUTOFF = 0.170
HALO02 = {"r_s_kpc": 27.1, "r200m_kpc": 427.0, "q": 11.95, "eps_tidal_vir": 0.14}
OUTER_CHECKPOINTS = (18.0, 30.0, 50.0, 100.0)
HaloModel = namedtuple("HaloModel", "key formula nu mu eps0 c_norm complexity score msle paper_status norm_fitted")

MODELS = (
    HaloModel("pysr-power", "e^(ln 10)", LN10, 0.0, 0.0, 0.391, 2, 0.029, 2.658, "excluded", False),
    HaloModel("pysr-fitted", "e^nu", 5.132, 0.0, 0.0, 0.391, 4, 0.849, 0.483, "excluded", False),
    HaloModel("pysr-ratio", "[e/(1-e)]^(ln 10)", LN10, LN10, 0.0, 1.920e-3, 9, 0.888, 0.0214, "retained", True),
    HaloModel("pysr-cutoff", "[e/(1-e)]^(ln 10)*exp(-e0/e)", LN10, LN10, 0.0290, 2.134e-3, 13, 0.219, 0.0170, "retained", True),
)
TABLE4_FORM3 = HaloModel("form3", "[e/(1-e)]^nu*exp(-e0/e)", 2.276, 2.276, 0.0357, 2.193e-3, 15, None, 0.0168, "retained", True)


def _check_num(val, name, *, allow_zero=False):
    if isinstance(val, bool) or not isinstance(val, (int, float)) or not math.isfinite(val):
        raise ValueError(f"{name} must be finite")
    if val < 0.0 or (not allow_zero and val <= 0.0):
        raise ValueError(f"{name} out of domain")
    return float(val)


def _check_n_quad(n_quad):
    if isinstance(n_quad, bool) or not isinstance(n_quad, int) or n_quad < 16:
        raise ValueError("n_quad must be an integer >= 16")
    return n_quad


def _checkpoint_key(tc):
    tc = 0.0 if tc == 0.0 else tc
    short = f"{tc:g}"
    return f"t{short}" if float(short) == tc else f"t{tc!r}"


def beta_fn(x, y):
    try:
        return math.gamma(x) * math.gamma(y) / math.gamma(x + y)
    except OverflowError:
        return math.exp(math.lgamma(x) + math.lgamma(y) - math.lgamma(x + y))


def _hyp2f1_series(a, b, c, z, tol=1e-15, max_n=2000):
    term = total = 1.0
    for n in range(max_n):
        term *= (a + n) * (b + n) / ((c + n) * (n + 1)) * z
        total += term
        if abs(term) <= tol * abs(total):
            return total
    raise ArithmeticError("hypergeometric series did not converge")


def hyp2f1(a, b, c, z):
    if b == 0.0:
        return 1.0
    # For the density and its derivative c-a = 3/2. When a*(1-z)
    # is large, the two continuation terms can dwarf their sum.
    # Sum the positive series directly outside the near-unity region.
    if z <= 0.5 or (0.5 < z < 1.0 and 0.0 < a < c and b > 0 and a * (1.0 - z) > 1.0):
        # The term ratio approaches z. Near unity, the derivative may
        # need more iterations than the original 2000-term limit.
        budget = min(100000, max(2000, math.ceil(64.0 / (1.0 - z))))
        return _hyp2f1_series(a, b, c, z, max_n=budget)
    u, cab = 1.0 - z, c - a - b
    t1 = math.gamma(c) * math.gamma(cab) / (math.gamma(c - a) * math.gamma(c - b)) * _hyp2f1_series(a, b, 1.0 - cab, u)
    t2 = math.gamma(c) * math.gamma(-cab) / (math.gamma(a) * math.gamma(b)) * (u ** cab) * _hyp2f1_series(c - a, c - b, 1.0 + cab, u)
    return t1 + t2


def _near_hyp2f1_pole(mu):
    return mu > 0.0 and abs((mu - 0.5) - round(mu - 0.5)) < 0.05


def _gauss_legendre_01(n=32):
    pairs = []
    for i in range(1, (n + 1) // 2 + 1):
        z = math.cos(math.pi * (i - 0.25) / (n + 0.5))
        for _ in range(30):
            p1, p2 = 1.0, 0.0
            for j in range(1, n + 1):
                p1, p2 = ((2.0 * j - 1.0) * z * p1 - (j - 1.0) * p2) / j, p1
            pp = n * (z * p1 - p2) / (z * z - 1.0)
            z -= p1 / pp
            if abs(p1 / pp) < 1e-15:
                break
        w = 1.0 / ((1.0 - z * z) * pp * pp)
        pairs.extend(((0.5 * (1.0 - z), w), (0.5 * (1.0 + z), w)) if i != n + 1 - i else ((0.5 * (1.0 - z), w),))
    return tuple(sorted(pairs))


_GL_CACHE = {32: _gauss_legendre_01(32)}
_GL = _GL_CACHE[32]


def _get_gl(n_quad=32):
    n_quad = _check_n_quad(n_quad)
    if n_quad not in _GL_CACHE:
        _GL_CACHE[n_quad] = _gauss_legendre_01(n_quad)
    return _GL_CACHE[n_quad]


def log_df_shape(model, eps):
    eps = _check_num(eps, "eps")
    if eps >= 1.0:
        raise ValueError("eps must satisfy 0 < eps < 1")
    return model.nu * math.log(eps) - model.mu * math.log(1.0 - eps) - (model.eps0 / eps if model.eps0 > 0.0 else 0.0)


def df_shape(model, eps):
    """Evaluate dimensionless DF shape w(eps) = eps^nu * (1 - eps)^(-mu) * exp(-eps0 / eps) on (0, 1).

    Analytically w(eps) > 0 everywhere on (0, 1); float64 evaluation via math.exp()
    preserves representable IEEE-754 subnormals down to 5e-324 and underflows smoothly
    to 0.0 below that floor (returning inf if log w > 709.78).
    """
    lw = log_df_shape(model, eps)
    return float("inf") if lw > 709.78 else math.exp(lw)


def dln_df_deps(model, eps):
    eps = _check_num(eps, "eps")
    if eps >= 1.0:
        raise ValueError("eps must satisfy 0 < eps < 1")
    val = model.nu / eps + model.mu / (1.0 - eps)
    if model.eps0 > 0.0:
        try:
            val += (model.eps0 / eps) / eps
        except OverflowError:
            return float("inf")
    return val


def rho_norm_factor(model, q=11.95):
    """Exact factor N = 4*sqrt(2)*pi*C*q^(3/2)*B(nu+1, 3/2) mapping rho_tilde to rho_hat = rho/rho_s."""
    q = _check_num(q, "q")
    nu = _check_num(model.nu, "nu")
    c_norm = _check_num(model.c_norm, "c_norm")
    return 4.0 * math.sqrt(2.0) * math.pi * c_norm * (q ** 1.5) * beta_fn(nu + 1.0, 1.5)


def density_factor(model, psi, *, n_quad=32):
    """Dimensionless factor F(psi) in rescaled Poisson source rho_tilde(psi) = psi^(nu+3/2) * F(psi).

    Supports all 1.5 < mu < 2.5 (and mu == 0). At n_quad=32, achieves < 1e-6 relative
    accuracy across the tested binary64-representable interval (e.g., psi in
    [1e-4, 1 - 1e-10] for pysr-cutoff, well above its binary64 underflow floor
    psi ~= 4.2e-5 where exp(-eps0 / psi) drops into and below subnormal float64 range).
    """
    n_quad = _check_n_quad(n_quad)
    if psi <= 0.0:
        return 0.0
    if psi >= 1.0:
        raise ValueError("psi must satisfy 0 < psi < 1")
    if model.eps0 == 0.0 and not _near_hyp2f1_pole(model.mu):
        return hyp2f1(model.nu + 1.0, model.mu, model.nu + 2.5, psi)
    gl = _GL if n_quad == 32 else _get_gl(n_quad)
    b_val, lam = beta_fn(model.nu + 1.0, 1.5), model.eps0 / psi
    if psi > 0.8 and model.mu > 1.5:
        d = 1.0 - psi
        ymax = -math.log(d)
        pref = 2.0 * ymax * (psi ** -1.5) * (d ** (1.5 - model.mu)) / b_val
        return pref * sum(
            w * x * (u ** model.nu) * math.sqrt(-math.expm1(-y)) * math.exp((1.5 - model.mu) * y - lam / u)
            for x, w in gl for y in ((x * x) * ymax,) for u in (-math.expm1(y - ymax) / psi,)
            if u > 0.0 and lam / u <= 700.0
        )
    if lam > 10.0:
        if lam > 700.0:
            return 0.0
        umax = min(math.sqrt(lam), 12.0)
        pref = math.exp(-lam) * 2.0 * (lam ** -1.5) * umax / b_val
        return pref * sum(
            w * (t ** model.nu) * (u * u) * ((1.0 - psi * t) ** (-model.mu)) * math.exp(-(u * u) / t)
            for x, w in gl for u in (x * umax,) for t in (1.0 - (u * u) / lam,)
            if t > 0.0 and (u * u) / t <= 700.0
        )
    return sum(
        w * (t ** model.nu) * (2.0 * y * y) * ((1.0 - psi * t) ** (-model.mu)) * math.exp(-lam / t)
        for y, w in gl for t in (1.0 - y * y,) if t > 0.0 and lam / t <= 700.0
    ) / b_val


def rho_tilde(model, psi, *, n_quad=32):
    """Rescaled Poisson source rho_tilde(Psi_hat) = Psi_hat^(nu + 3/2) * F(Psi_hat)."""
    n_quad = _check_n_quad(n_quad)
    return 0.0 if psi <= 0.0 else (psi ** (model.nu + 1.5)) * density_factor(model, psi, n_quad=n_quad)


def rho_antiderivative(model, psi, *, n_quad=32):
    """Antiderivative H(psi) = int_0^psi rho_tilde(u) du via Gauss-Legendre quadrature.

    Accuracy domain: intended for outer-halo Pohozaev evaluations with psi <= 0.99
    (<= ~4e-6 relative error at n_quad=32); untransformed GL on [0, psi] loses
    accuracy in the extreme cusp limit psi -> 1- (e.g., psi = 0.999999).
    """
    n_quad = _check_n_quad(n_quad)
    if psi <= 0.0:
        return 0.0
    if psi >= 1.0:
        raise ValueError("psi must satisfy 0 < psi < 1")
    if model.mu == 0.0 and model.eps0 == 0.0:
        return (psi ** (model.nu + 2.5)) / (model.nu + 2.5)
    gl = _GL if n_quad == 32 else _get_gl(n_quad)
    if model.eps0 > 0.0:
        lam = model.eps0 / psi
        if lam > 700.0:
            return 0.0
        if lam > 10.0:
            smax = min(lam, 40.0)
            return (psi * smax / lam) * sum(
                w * rho_tilde(model, psi * (1.0 - (x * smax) / lam), n_quad=n_quad)
                for x, w in gl if 1.0 - (x * smax) / lam > 0.0
            )
    return psi * sum(w * rho_tilde(model, psi * u, n_quad=n_quad) for u, w in gl)


def _pohozaev_terms(model, t, psi, m, *, n_quad=32):
    """Return (P(x), x^3 * (0.5*(p')^2 + H(p))) without x^4 overflow at large t."""
    n_quad = _check_n_quad(n_quad)
    h_val = rho_antiderivative(model, psi, n_quad=n_quad) if psi > 0.0 else 0.0
    if h_val > 0.0:
        log_x3h = 3.0 * t + math.log(h_val)
        x3_h = 0.0 if log_x3h < -745.0 else math.exp(log_x3h)
    else:
        x3_h = 0.0
    if m > 0.0:
        log_ke = math.log(0.5) + 2.0 * math.log(m) - t
        x3_ke = 0.0 if log_ke < -745.0 else math.exp(log_ke)
    else:
        x3_ke = 0.0
    p_val = x3_h - 0.5 * m * (psi - m * math.exp(-t))
    return p_val, x3_ke + x3_h


def pohozaev_functional(model, t, psi, m, *, n_quad=32):
    """Pohozaev functional P(x) = x^3 * (0.5*(p')^2 + H(p)) + 0.5 * x^2 * p * p' for x=exp(t), p'=-m/x^2.

    Algebraically equals x^3 * H(p) - 0.5 * m * (p - m/x), avoiding x^4 overflow at large t.
    Because dP/dx = x^2 * (3*H(p) - 0.5*p*rho_tilde(p)) and n_eff(u) > nu + 3/2 + eps0/u,
    once eps0 > 0 and the lower bound nu + 3/2 + eps0/p > 5 holds we have n_eff(u) > 5 on (0, p],
    hence P'(x) <= 0 for all larger x; on exact solutions P < 0 then implies non-truncation and
    infinite mass (used with relative/absolute negative margins as a numerical Pohozaev indicator).
    """
    return _pohozaev_terms(model, t, psi, m, n_quad=n_quad)[0]


def rho_hat(model, psi, q=11.95):
    """Physical dimensionless density rho_hat(Psi_hat) = rho / rho_s = N * rho_tilde(Psi_hat)."""
    return rho_norm_factor(model, q=q) * rho_tilde(model, psi)


def dln_rho_dpsi(model, psi, *, n_quad=32):
    """Analytical logarithmic derivative d ln(rho_tilde) / d psi evaluated on a single quadrature branch."""
    n_quad = _check_n_quad(n_quad)
    psi = _check_num(psi, "psi")
    if psi >= 1.0:
        raise ValueError("psi must satisfy 0 < psi < 1")
    if model.eps0 == 0.0 and not _near_hyp2f1_pole(model.mu):
        if model.mu == 0.0:
            return (model.nu + 1.5) / psi
        a, b, c = model.nu + 1.0, model.mu, model.nu + 2.5
        f0 = hyp2f1(a, b, c, psi)
        fp = (a * b / c) * hyp2f1(a + 1.0, b + 1.0, c + 1.0, psi)
        return (model.nu + 1.5) / psi + fp / f0
    gl = _GL if n_quad == 32 else _get_gl(n_quad)
    lam = model.eps0 / psi
    if not math.isfinite(lam):
        return float("inf")
    num = den = 0.0
    if psi > 0.8 and model.mu > 1.5:
        d = 1.0 - psi
        ymax = -math.log(d)
        for x, w in gl:
            y = (x * x) * ymax
            u = -math.expm1(y - ymax) / psi
            if u > 0.0:
                one_m_u = math.exp(y - ymax) * (-math.expm1(-y)) / psi
                arg = lam * one_m_u / u
                if arg <= 700.0:
                    wt = w * x * (u ** model.nu) * math.sqrt(-math.expm1(-y)) * math.exp((1.5 - model.mu) * y - arg)
                    den += wt
                    num += wt * (model.mu * math.expm1(ymax - y) + lam / u)
    elif lam > 10.0:
        umax = min(math.sqrt(lam), 12.0)
        for x, w in gl:
            u = x * umax
            t = 1.0 - (u * u) / lam
            if t > 0.0 and (u * u) / t <= 700.0:
                wt = w * (t ** model.nu) * (u * u) * ((1.0 - psi * t) ** (-model.mu)) * math.exp(-(u * u) / t)
                den += wt
                num += wt * (model.mu * psi * t / (1.0 - psi * t) + lam / t)
    else:
        for y, w in gl:
            t = 1.0 - y * y
            if t > 0.0:
                arg = lam * (1.0 - t) / t
                if arg <= 700.0:
                    wt = w * (t ** model.nu) * (2.0 * y * y) * ((1.0 - psi * t) ** (-model.mu)) * math.exp(-arg)
                    den += wt
                    num += wt * (model.mu * psi * t / (1.0 - psi * t) + lam / t)
    if den <= 0.0:
        return None
    return (model.nu + 1.5 + num / den) / psi


def _local_gamma(model, psi, m, x, *, n_quad=32):
    if psi <= 0.0 or psi >= 1.0 or x <= 0.0:
        return None
    dl = dln_rho_dpsi(model, psi, n_quad=n_quad)
    return None if (dl is None or not math.isfinite(dl)) else dl * (m / x)


def _jeans_deficit_pct(xs, rhos, ms, dt, target_x, i_fn, *, r_max_rs=80.0, truncated=False):
    if not xs:
        return None
    if r_max_rs is not None:
        r_max_rs = _check_num(r_max_rs, "r_max_rs")
        x_max = target_x * r_max_rs
        x_lim = x_max * (1.0 + 1e-12)
        if not truncated and xs[-1] < x_max * math.exp(-dt - 1e-9):
            return None
        n_pts = 0
        while n_pts < len(xs) and xs[n_pts] <= x_lim:
            n_pts += 1
        sub_xs, sub_rhos, sub_ms = list(xs[:n_pts]), list(rhos[:n_pts]), list(ms[:n_pts])
        if n_pts > 0 and sub_xs[-1] < x_max * (1.0 - 1e-12) and n_pts < len(xs):
            frac = (math.log(x_max) - math.log(xs[n_pts - 1])) / (math.log(xs[n_pts]) - math.log(xs[n_pts - 1]))
            sub_xs.append(x_max)
            sub_rhos.append(rhos[n_pts - 1] + frac * (rhos[n_pts] - rhos[n_pts - 1]))
            sub_ms.append(ms[n_pts - 1] + frac * (ms[n_pts] - ms[n_pts - 1]))
            n_pts += 1
    else:
        sub_xs, sub_rhos, sub_ms = xs, rhos, ms
        n_pts = len(xs)
    if n_pts < 4 or target_x < sub_xs[0] or target_x > sub_xs[n_pts - 1]:
        return None
    acc_iso = acc_an = 0.0
    sig2_iso, sig2_an = [0.0] * n_pts, [0.0] * n_pts
    for i in range(n_pts - 2, -1, -1):
        dt_i = math.log(sub_xs[i + 1]) - math.log(sub_xs[i])
        g_hi, g_lo = sub_rhos[i + 1] * sub_ms[i + 1] / sub_xs[i + 1], sub_rhos[i] * sub_ms[i] / sub_xs[i]
        acc_iso += 0.5 * (g_hi + g_lo) * dt_i
        acc_an += 0.5 * (i_fn(sub_xs[i + 1]) * g_hi + i_fn(sub_xs[i]) * g_lo) * dt_i
        if sub_rhos[i] > 0.0:
            sig2_iso[i], sig2_an[i] = acc_iso / sub_rhos[i], acc_an / (i_fn(sub_xs[i]) * sub_rhos[i])
    for i in range(n_pts - 1):
        if sub_xs[i] <= target_x <= sub_xs[i + 1]:
            if abs(target_x - sub_xs[i]) <= 1e-12 * target_x:
                si, sa = sig2_iso[i], sig2_an[i]
                return None if (si <= 0.0 or sa <= 0.0) else 100.0 * (math.sqrt(si / sa) - 1.0)
            if abs(sub_xs[i + 1] - target_x) <= 1e-12 * target_x:
                si, sa = sig2_iso[i + 1], sig2_an[i + 1]
                return None if (si <= 0.0 or sa <= 0.0) else 100.0 * (math.sqrt(si / sa) - 1.0)
            frac = (math.log(target_x) - math.log(sub_xs[i])) / (math.log(sub_xs[i + 1]) - math.log(sub_xs[i]))
            if sig2_iso[i + 1] <= 0.0 or sig2_an[i + 1] <= 0.0:
                if i + 1 != n_pts - 1:
                    return None
                rho_t = sub_rhos[i] + frac * (sub_rhos[i + 1] - sub_rhos[i])
                m_t = sub_ms[i] + frac * (sub_ms[i + 1] - sub_ms[i])
                if rho_t <= 0.0:
                    return None
                dt_t = math.log(sub_xs[i + 1]) - math.log(target_x)
                g_hi = sub_rhos[i + 1] * sub_ms[i + 1] / sub_xs[i + 1]
                g_t = rho_t * m_t / target_x
                si = (0.5 * (g_hi + g_t) * dt_t) / rho_t
                sa = (0.5 * (i_fn(sub_xs[i + 1]) * g_hi + i_fn(target_x) * g_t) * dt_t) / (i_fn(target_x) * rho_t)
                return None if (si <= 0.0 or sa <= 0.0) else 100.0 * (math.sqrt(si / sa) - 1.0)
            if sig2_iso[i] <= 0.0 or sig2_an[i] <= 0.0:
                return None
            si = sig2_iso[i] + frac * (sig2_iso[i + 1] - sig2_iso[i])
            sa = sig2_an[i] + frac * (sig2_an[i + 1] - sig2_an[i])
            return 100.0 * (math.sqrt(si / sa) - 1.0)
    return None


def _plummer_state(t):
    """Exact analytical n=5 Plummer solution Psi(x) = (1 + x^2/3)^(-1/2) at t = ln x.

    Returns (psi, m, residual_D, gamma, dlnm_dt) without overflow or cancellation.
    """
    if t <= 0.0:
        x = math.exp(t)
        q1 = 1.0 + (x * x) / 3.0
        psi = q1 ** -0.5
        m = (x ** 3 / 3.0) * (q1 ** -1.5)
        d = q1 ** -1.5
        gamma = 5.0 * (x * x) / (3.0 + x * x)
        dlnm_dt = 9.0 / (3.0 + x * x)
    else:
        u = 3.0 * math.exp(-2.0 * t)
        q1 = 1.0 + u
        s3 = math.sqrt(3.0)
        psi = s3 * math.exp(-t) * (q1 ** -0.5)
        m = s3 * (q1 ** -1.5)
        log_d = math.log(3.0 * s3) - 3.0 * t - 1.5 * math.log(q1)
        d = 0.0 if log_d < -745.0 else math.exp(log_d)
        gamma = 5.0 / q1
        dlnm_dt = (3.0 * u) / q1
    return psi, m, d, gamma, dlnm_dt


def solve_poisson(
    model,
    *,
    q=11.95,
    r_s_kpc=27.1,
    r200m_kpc=427.0,
    dt=2e-3,
    t_max=100.0,
    checkpoints=OUTER_CHECKPOINTS,
    compute_jeans=True,
    r_max_rs=80.0,
    n_quad=32,
    _verify_truncation=True,
):
    """Integrate spherical Poisson Eq. (B1) in (t=ln x, psi, m=-x^2 dpsi/dx).

    Classifies outer behavior into 4 explicit outcomes without finite-horizon false positives,
    keeping analytical classification (analytic_regime) separate from numerical integration
    status (numerical_status and truthful numerical_t_end):
      - Pure polytropes (mu == 0 and eps0 == 0): exact Lane-Emden index n = nu + 3/2,
        compared directly via nu vs. 3.5 to avoid float64 rounding in nu + 1.5 == 5.0
        (nu < 3.5 -> analytic_regime "finite_truncation" with mass_regime "finite_truncation"
        once a finite truncation radius is reached and confirmed—requiring both the exact
        Pohozaev identity |x_t - x_poh| / x_poh <= 0.01 with x_poh = (n+1) m_t^2 / ((5-n) I_poly),
        else numerical_status="roundoff_dominated_truncation", and step-halving confirmation
        |t_ref - t_base| < ln(1.05) whenever |nu - 3.5| < 0.1, t_zero > 10, or dt > 0.02—else
        "unresolved_horizon"; exact nu == 3.5 -> "finite_mass_infinite_extent" via exact
        Plummer solution Psi(x) = (1 + x^2/3)^(-1/2); nu > 3.5 -> "infinite_mass_tail").
        If RK4 on nu > 3.5 hits a spurious numerical zero before t_max, numerical_status is
        reported as "numerical_breakdown_contradicts_analytic" alongside truthful numerical_t_end.
      - Cusped models (2.0 <= mu <= 2.45, where leading-order power-law cusp
        initialization is accurate at x0 = 1e-6 in IEEE-754 binary64 and gamma_in
        stays bounded away from the mu -> 2.5- singularity; all published cusped
        models have mu = 2.276 or ln(10) ~= 2.3026):
        * "finite_truncation": first zero Psi_hat(x_t) = 0 with finite r_trunc_kpc and
          noise-guarded residual D_end < -1e-9 beyond quadrature noise; for all cutoff
          models (eps0 > 0), long horizons (t_zero > 10), or coarse steps (dt > 0.02),
          also confirmed at finer step min(dt / 2, 0.01) and higher quadrature order
          max(n_quad + 16, 48) with < 5% relative crossing-radius agreement
          (|t_ref - t_base| < ln(1.05)).
        * "infinite_mass_tail": numerical Pohozaev indicator when eps0 > 0, lower bound
          nu + 3/2 + eps0/p > 5 (making P'(x) <= 0), P < -1e-6, and
          P < -1e-4 * max(1.0, abs(x^3 * (0.5 * (p')^2 + H(p)))).
        * "unresolved_horizon": neither confirmed finite truncation nor Pohozaev indicator
          reached by t_max.
    Supported parameter domain: pure polytropes (mu == 0, eps0 == 0) or cusped models
    with 2.0 <= mu <= 2.45. Step size must satisfy 0 < dt <= 0.1 and horizon must
    satisfy 0 < t_max <= 200.0.
    """
    q, r_s_kpc, r200m_kpc = _check_num(q, "q"), _check_num(r_s_kpc, "r_s_kpc"), _check_num(r200m_kpc, "r200m_kpc")
    dt, t_max, r_max_rs = _check_num(dt, "dt"), _check_num(t_max, "t_max"), _check_num(r_max_rs, "r_max_rs")
    if dt > 0.1:
        raise ValueError("dt must be <= 0.1")
    if t_max > 200.0:
        raise ValueError("t_max must be <= 200.0")
    n_quad = _check_n_quad(n_quad)
    nu, mu = _check_num(model.nu, "nu"), _check_num(model.mu, "mu", allow_zero=True)
    eps0, c_norm = _check_num(model.eps0, "eps0", allow_zero=True), _check_num(model.c_norm, "c_norm")
    n = nu + 1.5
    pure_polytrope = (mu == 0.0 and eps0 == 0.0)
    norm_fac = rho_norm_factor(model, q=q)
    k = math.sqrt(4.0 * math.pi * norm_fac / q)
    if mu == 0.0:
        if eps0 > 0.0:
            raise ValueError(
                "central-limit formula restricted to pure polytropes (mu=0, eps0=0) or cusped models with 2.0 <= mu <= 2.45"
            )
        x0 = 1e-4
        psi, m = 1.0 - (x0 ** 2) / 6.0 + n * (x0 ** 4) / 120.0, (x0 ** 3) / 3.0 - n * (x0 ** 5) / 30.0
        gamma_in, central_regime, sigma2_center = 0.0, "warm_core", 1.0 / (nu + 2.5)
    elif 2.0 <= mu <= 2.45:
        try:
            a_amp = math.gamma(nu + 2.5) * math.gamma(mu - 1.5) / (math.gamma(nu + 1.0) * math.gamma(mu)) * math.exp(-eps0)
            s = 2.0 / (mu - 0.5)
            c_coeff = (a_amp / (s * (s + 1.0))) ** (1.0 / (mu - 0.5))
            x0 = 1e-6
            delta0 = c_coeff * (x0 ** s)
            if not math.isfinite(delta0) or delta0 > 1e-6:
                if not math.isfinite(c_coeff) or c_coeff <= 0.0:
                    raise ValueError("invalid cusp asymptotic amplitude")
                x0 = (1e-6 / c_coeff) ** (1.0 / s)
                delta0 = c_coeff * (x0 ** s)
            psi, m = 1.0 - delta0, c_coeff * s * (x0 ** (s + 1.0))
        except OverflowError as exc:
            raise ValueError("cusp initial state overflowed representable float64 range") from exc
        if (
            not (math.isfinite(x0) and x0 >= 1e-100)
            or not (math.isfinite(psi) and 0.5 < psi < 1.0)
            or not (math.isfinite(m) and m > 0.0)
        ):
            raise ValueError(f"invalid cusp initial state (x0={x0!r}, psi0={psi!r}, m0={m!r})")
        gamma_in, central_regime, sigma2_center = 2.0 * (mu - 1.5) / (mu - 0.5), "cold_cusp", 0.0
    else:
        raise ValueError(
            f"cusped Poisson solver requires 2.0 <= mu <= 2.45 where leading-order cusp initialization is accurate at x0=1e-6; got mu={model.mu!r}"
        )

    def rho_fn(p):
        if p <= 0.0:
            return 0.0
        val = (p ** n) * density_factor(model, p, n_quad=n_quad)
        if not math.isfinite(val) or val < 0.0:
            raise ValueError(f"non-physical density {val!r} at psi={p!r}")
        return val

    if not (math.isfinite(x0) and x0 > 0.0 and math.isfinite(psi) and 0.0 < psi < 1.0 and math.isfinite(m) and m > 0.0):
        raise ValueError(f"invalid initial state (x0={x0!r}, psi0={psi!r}, m0={m!r})")
    rho0 = rho_fn(psi)
    if not (math.isfinite(rho0) and rho0 > 0.0):
        raise ValueError(f"invalid initial density {rho0!r} at psi0={psi!r}")
    rhs = lambda tt, p, mm: (-mm * math.exp(-tt), 0.0 if p <= 0.0 else math.exp(3.0 * tt) * rho_fn(p))
    t, x_vir, t_rs, t_jeans_max = math.log(x0), k * (r200m_kpc / r_s_kpc), math.log(k), math.log(k * r_max_rs)
    t_scale = max(abs(t), abs(t_max))
    if t_scale + dt == t_scale:
        raise ValueError("dt is too small to advance t in float64 precision")
    t_vir, gamma_vir, psi_vir, mhat_vir, r_trunc_kpc, t_trunc, mhat_tot = math.log(x_vir), None, None, None, None, None, None
    truncated = False
    numerical_zero_hit = False
    numerical_status = "ok"
    xs, rhos, ms = [], [], []
    cps = sorted(float(c) for c in checkpoints if c <= t_max + 1e-12)
    cp_idx, outer_diag = 0, {}

    if pure_polytrope and nu == 3.5:
        if t_vir <= t_max:
            psi_vir, mv, _, gamma_vir, _ = _plummer_state(t_vir)
            mhat_vir = mv / k
        for tc in cps:
            pc, mc, dc, gc, dlnm_c = _plummer_state(tc)
            outer_diag[_checkpoint_key(tc)] = {
                "t": tc,
                "psi": pc,
                "m": mc,
                "residual_D": dc,
                "D_over_psi": dc / pc if pc > 0.0 else None,
                "gamma": gc,
                "dlnm_dt": dlnm_c,
            }
        if compute_jeans:
            tg = math.log(x0)
            t_lim = min(t_max, t_jeans_max)
            while tg <= t_lim:
                pg, mg, _, _, _ = _plummer_state(tg)
                if pg > 0.0:
                    x_val = math.exp(tg)
                    if not xs or x_val > xs[-1] * (1.0 + 1e-14):
                        xs.append(x_val)
                        rhos.append(pg ** 5.0)
                        ms.append(mg)
                if tg == t_lim:
                    break
                next_tg = t_lim if t_lim - tg <= dt else tg + dt
                if next_tg <= tg:
                    raise ValueError("dt is too small to advance t in float64 precision")
                if tg < t_rs < next_tg and t_rs <= t_lim:
                    prs, mrs, _, _, _ = _plummer_state(t_rs)
                    if prs > 0.0 and (not xs or k > xs[-1] * (1.0 + 1e-14)):
                        xs.append(k)
                        rhos.append(prs ** 5.0)
                        ms.append(mrs)
                tg = next_tg
        t = t_max
        psi, m, residual_d_end, gamma_end, dlnm_dt_end = _plummer_state(t)
        pohozaev_p_end, pohozaev_indicator = 0.0, False
        analytic_regime = "finite_mass_infinite_extent"
        mass_regime, finite_mass = "finite_mass_infinite_extent", True
        mhat_tot = math.sqrt(3.0) / k
    else:
        track_poly_i = pure_polytrope and nu < 3.5
        poly_pohozaev_i = ((x0 ** 3) / 3.0 - (n + 1.0) * (x0 ** 5) / 30.0) if track_poly_i else 0.0

        def _rk4_step(t0, p0, m0, step_h, *, with_i=False):
            k1p, k1m = rhs(t0, p0, m0)
            p2 = p0 + 0.5 * step_h * k1p
            k2p, k2m = rhs(t0 + 0.5 * step_h, p2, m0 + 0.5 * step_h * k1m)
            p3 = p0 + 0.5 * step_h * k2p
            k3p, k3m = rhs(t0 + 0.5 * step_h, p3, m0 + 0.5 * step_h * k2m)
            p4 = p0 + step_h * k3p
            k4p, k4m = rhs(t0 + step_h, p4, m0 + step_h * k3m)
            p_next = p0 + (step_h / 6.0) * (k1p + 2.0 * k2p + 2.0 * k3p + k4p)
            m_next = m0 + (step_h / 6.0) * (k1m + 2.0 * k2m + 2.0 * k3m + k4m)
            if not with_i:
                return p_next, m_next
            di = (step_h / 6.0) * (
                (k1m * p0 if p0 > 0.0 else 0.0)
                + 2.0 * (k2m * p2 if p2 > 0.0 else 0.0)
                + 2.0 * (k3m * p3 if p3 > 0.0 else 0.0)
                + (k4m * p4 if p4 > 0.0 else 0.0)
            )
            return p_next, m_next, di

        def _append_jeans(x_val, rho_val, m_val):
            if not xs or x_val > xs[-1] * (1.0 + 1e-14):
                xs.append(x_val)
                rhos.append(rho_val)
                ms.append(m_val)

        def _record_checkpoint(tc, pc, mc):
            xc = math.exp(tc)
            rc = rho_fn(pc)
            dc = pc - mc / xc
            outer_diag[_checkpoint_key(tc)] = {
                "t": tc,
                "psi": pc,
                "m": mc,
                "residual_D": dc,
                "D_over_psi": dc / pc if pc > 0.0 else None,
                "gamma": _local_gamma(model, pc, mc, xc, n_quad=n_quad),
                "dlnm_dt": (xc ** 3 * rc / mc) if mc > 0.0 else 0.0,
            }

        while t < t_max:
            if compute_jeans and t <= t_jeans_max and psi > 0.0:
                _append_jeans(math.exp(t), rho_fn(psi), m)
            if t_max - t <= dt:
                h = t_max - t
                nt = t_max
            else:
                h = dt
                nt = t + h
            if nt <= t:
                raise ValueError("dt is too small to advance t in float64 precision")
            if track_poly_i:
                npsi, nm, step_di = _rk4_step(t, psi, m, h, with_i=True)
            else:
                npsi, nm = _rk4_step(t, psi, m, h)
                step_di = 0.0
            if not (math.isfinite(npsi) and math.isfinite(nm)) or nm < 0.0 or npsi >= 1.0:
                raise ValueError(f"non-physical RK4 state at t={nt!r} (psi={npsi!r}, m={nm!r})")
            if npsi <= 0.0:
                h_lo, h_hi = 0.0, h
                for _ in range(44):
                    h_mid = 0.5 * (h_lo + h_hi)
                    p_mid, _ = _rk4_step(t, psi, m, h_mid)
                    if p_mid > 0.0:
                        h_lo = h_mid
                    else:
                        h_hi = h_mid
                h_zero = 0.5 * (h_lo + h_hi)
                t_zero = t + h_zero
                if track_poly_i:
                    _, m_zero, di_zero = _rk4_step(t, psi, m, h_zero, with_i=True)
                    poly_pohozaev_i += di_zero
                else:
                    _, m_zero = _rk4_step(t, psi, m, h_zero)
                if gamma_vir is None and t <= t_vir < t_zero:
                    pv, mv = (psi, m) if t_vir == t else _rk4_step(t, psi, m, t_vir - t)
                    if pv > 0.0:
                        psi_vir, mhat_vir = pv, mv / k
                        gamma_vir = _local_gamma(model, pv, mv, x_vir, n_quad=n_quad)
                while cp_idx < len(cps) and cps[cp_idx] < t_zero:
                    tc = cps[cp_idx]
                    if tc >= t:
                        pc, mc = (psi, m) if tc == t else _rk4_step(t, psi, m, tc - t)
                        if pc > 0.0:
                            _record_checkpoint(tc, pc, mc)
                    cp_idx += 1
                if compute_jeans:
                    if t < t_rs < t_zero and t_rs <= t_jeans_max:
                        prs, mrs = _rk4_step(t, psi, m, t_rs - t)
                        if prs > 0.0:
                            _append_jeans(k, rho_fn(prs), mrs)
                    if t < t_jeans_max < t_zero:
                        pb, mb = _rk4_step(t, psi, m, t_jeans_max - t)
                        if pb > 0.0:
                            _append_jeans(k * r_max_rs, rho_fn(pb), mb)
                    elif t_zero <= t_jeans_max:
                        _append_jeans(math.exp(t_zero), 0.0, m_zero)
                t, psi, m = t_zero, 0.0, m_zero
                numerical_zero_hit = True
                break
            if gamma_vir is None and nt >= t_vir:
                if t_vir >= t:
                    pv, mv = (psi, m) if t_vir == t else ((npsi, nm) if t_vir == nt else _rk4_step(t, psi, m, t_vir - t))
                    if pv > 0.0:
                        psi_vir, mhat_vir = pv, mv / k
                        gamma_vir = _local_gamma(model, pv, mv, x_vir, n_quad=n_quad)
            while cp_idx < len(cps) and nt >= cps[cp_idx]:
                tc = cps[cp_idx]
                if tc >= t:
                    pc, mc = (psi, m) if tc == t else ((npsi, nm) if tc == nt else _rk4_step(t, psi, m, tc - t))
                    if pc > 0.0:
                        _record_checkpoint(tc, pc, mc)
                cp_idx += 1
            if compute_jeans:
                if t < t_rs < nt and t_rs <= t_jeans_max:
                    prs, mrs = _rk4_step(t, psi, m, t_rs - t)
                    if prs > 0.0:
                        _append_jeans(k, rho_fn(prs), mrs)
                if t < t_jeans_max < nt:
                    pb, mb = _rk4_step(t, psi, m, t_jeans_max - t)
                    if pb > 0.0:
                        _append_jeans(k * r_max_rs, rho_fn(pb), mb)
            t, psi, m = nt, npsi, nm
            if track_poly_i:
                poly_pohozaev_i += step_di
        if compute_jeans and (not numerical_zero_hit) and psi > 0.0 and t <= t_jeans_max + 1e-12:
            _append_jeans(math.exp(t), rho_fn(psi), m)

        x_end = math.exp(t)
        residual_d_end = psi - m / x_end
        r_end = rho_fn(psi) if psi > 0.0 else 0.0
        dlnm_dt_end = (x_end ** 3 * r_end / m) if (psi > 0.0 and m > 0.0) else 0.0
        gamma_end = _local_gamma(model, psi, m, x_end, n_quad=n_quad)
        pohozaev_p_end, pohozaev_pos_scale = _pohozaev_terms(model, t, psi, m, n_quad=n_quad)
        pohozaev_indicator = bool(
            (not numerical_zero_hit)
            and eps0 > 0.0
            and psi > 0.0
            and (n + eps0 / psi > 5.0)
            and pohozaev_p_end < -1e-6
            and pohozaev_p_end < -1e-4 * max(1.0, abs(pohozaev_pos_scale))
        )

        if pure_polytrope:
            if nu < 3.5:
                analytic_regime = "finite_truncation"
                if numerical_zero_hit:
                    try:
                        r_base = (math.exp(t) / k) * r_s_kpc
                    except OverflowError:
                        r_base = float("inf")
                    trunc_confirmed = math.isfinite(r_base) and residual_d_end < 0.0
                    pohozaev_consistent = False
                    if trunc_confirmed and poly_pohozaev_i > 0.0:
                        x_poh = ((n + 1.0) * (m * m)) / ((3.5 - nu) * poly_pohozaev_i)
                        pohozaev_consistent = (
                            math.isfinite(x_poh)
                            and x_poh > 0.0
                            and abs(x_end - x_poh) / x_poh <= 0.01
                        )
                    if trunc_confirmed and not pohozaev_consistent:
                        trunc_confirmed = False
                        numerical_status = "roundoff_dominated_truncation"
                    if trunc_confirmed and _verify_truncation and (dt > 0.02 or abs(nu - 3.5) < 0.1 or t > 10.0):
                        ref_dt = min(dt / 2.0, 0.01)
                        ref = solve_poisson(
                            model,
                            q=q,
                            r_s_kpc=r_s_kpc,
                            r200m_kpc=r200m_kpc,
                            dt=ref_dt,
                            t_max=t_max,
                            checkpoints=(),
                            compute_jeans=False,
                            r_max_rs=r_max_rs,
                            n_quad=n_quad,
                            _verify_truncation=False,
                        )
                        t_ref = ref["t_trunc"]
                        r_ref = ref["r_trunc_kpc"]
                        trunc_confirmed = (
                            ref["mass_regime"] == "finite_truncation"
                            and t_ref is not None
                            and r_ref is not None
                            and abs(t_ref - t) < math.log(1.05)
                        )
                        if not trunc_confirmed and ref["numerical_status"] != "ok":
                            numerical_status = ref["numerical_status"]
                    if trunc_confirmed:
                        r_trunc_kpc, t_trunc, mhat_tot, truncated = r_base, t, m / k, True
                        mass_regime, finite_mass = "finite_truncation", True
                    else:
                        mass_regime, finite_mass = "unresolved_horizon", True
                else:
                    mass_regime, finite_mass = "unresolved_horizon", True
            else:
                analytic_regime = "infinite_mass_tail"
                mass_regime, finite_mass = "infinite_mass_tail", False
                if numerical_zero_hit:
                    numerical_status = "numerical_breakdown_contradicts_analytic"
        else:
            analytic_regime = None
            if numerical_zero_hit and residual_d_end < -1e-9:
                try:
                    r_base = (math.exp(t) / k) * r_s_kpc
                except OverflowError:
                    r_base = float("inf")
                trunc_confirmed = math.isfinite(r_base)
                if trunc_confirmed and _verify_truncation and (eps0 > 0.0 or dt > 0.02 or t > 10.0):
                    ref_dt = min(dt / 2.0, 0.01)
                    ref_nq = max(n_quad + 16, 48)
                    ref = solve_poisson(
                        model,
                        q=q,
                        r_s_kpc=r_s_kpc,
                        r200m_kpc=r200m_kpc,
                        dt=ref_dt,
                        t_max=t_max,
                        checkpoints=(),
                        compute_jeans=False,
                        r_max_rs=r_max_rs,
                        n_quad=ref_nq,
                        _verify_truncation=False,
                    )
                    t_ref = ref["t_trunc"]
                    r_ref = ref["r_trunc_kpc"]
                    trunc_confirmed = (
                        ref["mass_regime"] == "finite_truncation"
                        and ref["residual_D_end"] < -1e-9
                        and t_ref is not None
                        and r_ref is not None
                        and abs(t_ref - t) < math.log(1.05)
                    )
                if trunc_confirmed:
                    r_trunc_kpc, t_trunc, mhat_tot, truncated = r_base, t, m / k, True
                    mass_regime, finite_mass = "finite_truncation", True
                else:
                    mass_regime, finite_mass = "unresolved_horizon", None
            elif (not numerical_zero_hit) and pohozaev_indicator:
                mass_regime, finite_mass = "infinite_mass_tail", False
            else:
                mass_regime, finite_mass = "unresolved_horizon", None

    r_end_rs = math.exp(t) / k
    if not compute_jeans:
        jeans_r_max_rs_effective, jeans_beta02, jeans_om = None, None, None
    elif truncated:
        jeans_r_max_rs_effective = min(r_max_rs, math.exp(t_trunc) / k)
        jeans_beta02 = _jeans_deficit_pct(xs, rhos, ms, dt, k, lambda x: x ** 0.4, r_max_rs=r_max_rs, truncated=True)
        jeans_om = _jeans_deficit_pct(xs, rhos, ms, dt, k, lambda x: 1.0 + (x / (k * 2.0)) ** 2, r_max_rs=r_max_rs, truncated=True)
    else:
        jeans_r_max_rs_effective = min(r_max_rs, r_end_rs)
        if r_end_rs < r_max_rs * (1.0 - 1e-9):
            jeans_beta02, jeans_om = None, None
        else:
            jeans_beta02 = _jeans_deficit_pct(xs, rhos, ms, dt, k, lambda x: x ** 0.4, r_max_rs=r_max_rs, truncated=False)
            jeans_om = _jeans_deficit_pct(xs, rhos, ms, dt, k, lambda x: 1.0 + (x / (k * 2.0)) ** 2, r_max_rs=r_max_rs, truncated=False)

    if truncated and r_trunc_kpc is not None:
        premature_truncation = r_trunc_kpc < r200m_kpc
    elif mass_regime in ("finite_mass_infinite_extent", "infinite_mass_tail"):
        premature_truncation = False
    elif (not numerical_zero_hit and t >= t_vir) or (psi_vir is not None and psi_vir > 0.0):
        premature_truncation = False
    else:
        premature_truncation = None

    # Analytic positivity and Antonov monotonicity on (0, 1) follow from exact
    # positive factors (c_norm > 0, nu > 0, mu >= 0, eps0 >= 0) and d(ln w)/de > 0,
    # distinct from float64 subnormal underflow in df_shape() at tiny eps.
    grid = (1e-6, 1e-4, 0.031, 0.14, 0.5, 0.9, 0.996, 1.0 - 1e-6)
    analytic_positive = (
        c_norm > 0.0
        and nu > 0.0
        and mu >= 0.0
        and eps0 >= 0.0
        and all(math.isfinite(log_df_shape(model, e)) for e in grid)
    )
    analytic_monotone = (
        nu > 0.0
        and mu >= 0.0
        and eps0 >= 0.0
        and all(dln_df_deps(model, e) > 0.0 for e in grid)
    )
    return {
        "key": model.key,
        "formula": model.formula,
        "complexity": model.complexity,
        "score": model.score,
        "msle": model.msle,
        "paper_status": model.paper_status,
        "norm_fitted": model.norm_fitted,
        "polytrope_index": n,
        "rho_norm_factor": norm_fac,
        "scale_k": k,
        "positive_on_open_01": analytic_positive,
        "antonov_monotone": analytic_monotone,
        "gamma_in": gamma_in,
        "central_regime": central_regime,
        "sigma2_center": sigma2_center,
        "an_evans_beta0_max": 0.5 * gamma_in,
        "gamma_vir": gamma_vir,
        "psi_vir": psi_vir,
        "mhat_vir": mhat_vir,
        "finite_mass": finite_mass,
        "mass_regime": mass_regime,
        "analytic_regime": analytic_regime,
        "numerical_status": numerical_status,
        "numerical_t_end": t,
        "pohozaev_P_end": pohozaev_p_end,
        "pohozaev_indicator": pohozaev_indicator,
        "premature_truncation": premature_truncation,
        "r_trunc_kpc": r_trunc_kpc,
        "t_trunc": t_trunc,
        "r_trunc_over_r200m": None if r_trunc_kpc is None else r_trunc_kpc / r200m_kpc,
        "mhat_tot": mhat_tot,
        "mhat_tot_over_vir": None if (mhat_tot is None or mhat_vir is None) else mhat_tot / mhat_vir,
        "t_end": t,
        "m_dimless_end": m,
        "residual_D_end": residual_d_end,
        "gamma_end": gamma_end,
        "dlnm_dt_end": dlnm_dt_end,
        "outer_diagnostics": outer_diag,
        "jeans_r_max_rs_effective": jeans_r_max_rs_effective,
        "jeans_deficit_beta02_rs_pct": jeans_beta02,
        "jeans_deficit_om_rs_pct": jeans_om,
        "tidal_jump_w_at_014": df_shape(model, HALO02["eps_tidal_vir"]),
    }


def find_critical_cutoff(nu=LN10, *, lo=0.001, hi=0.005, iters=24, dt=5e-3, t_max=12.0, n_quad=32):
    """Numerical finite-horizon transition bracket (lo, hi, mid) for eps0_c via sign change of D = Psi_hat - m/x.

    Validates lo < hi with D < 0 (truncating) at lo and D > 0 at hi before bisecting.
    Note: D < 0 guarantees finite truncation, while D > 0 at a finite horizon alone does not
    prove non-truncation (only a noise-guarded Pohozaev P < 0 indicator in the nu + 3/2 + eps0/p > 5
    regime indicates non-truncation); this bracket is a numerical finite-horizon transition estimate
    verified across dt and n_quad.
    """
    lo = _check_num(lo, "lo", allow_zero=True)
    hi = _check_num(hi, "hi")
    dt = _check_num(dt, "dt")
    if dt > 0.1:
        raise ValueError("dt must be <= 0.1")
    t_max = _check_num(t_max, "t_max")
    if t_max > 200.0:
        raise ValueError("t_max must be <= 200.0")
    n_quad = _check_n_quad(n_quad)
    if isinstance(iters, bool) or not isinstance(iters, int) or iters < 1:
        raise ValueError("iters must be a positive integer")
    if lo >= hi:
        raise ValueError("invalid bisection bracket: require lo < hi")

    def _probe(eps0_val):
        probe = HaloModel("probe", "", nu, nu, eps0_val, 2.134e-3, 13, None, 0.0, "probe", True)
        return solve_poisson(
            probe,
            dt=dt,
            t_max=t_max,
            checkpoints=(),
            compute_jeans=False,
            n_quad=n_quad,
            _verify_truncation=False,
        )

    res_lo, res_hi = _probe(lo), _probe(hi)
    lo_trunc = res_lo["mass_regime"] == "finite_truncation" or res_lo["residual_D_end"] < 0.0
    hi_pos_d = res_hi["mass_regime"] != "finite_truncation" and res_hi["residual_D_end"] > 0.0
    if not (lo_trunc and hi_pos_d):
        raise ValueError(f"invalid bisection bracket: require D < 0 at lo={lo} and D > 0 at hi={hi}")

    for _ in range(iters):
        mid = 0.5 * (lo + hi)
        res = _probe(mid)
        if res["mass_regime"] == "finite_truncation" or res["residual_D_end"] <= 0.0:
            lo = mid
        else:
            hi = mid
    return (lo, hi, 0.5 * (lo + hi))


def critical_cutoff_convergence(nu=LN10, dts=(0.01, 0.005, 0.0025), n_quads=(24, 32, 48), *, dt_ref=0.005, t_max=11.0):
    """Check step-size and quadrature-order convergence of the finite-horizon critical cutoff bracket.

    Reports each quadrature order's own bisection bracket (lo, hi, mid, width, dt, t_max, n_quad)
    alongside cross-resolution spreads (across all n_quads and 32 vs 48) so single-order bisection
    width is clearly distinguished from quadrature discretization uncertainty.
    """
    dt_ref = _check_num(dt_ref, "dt_ref")
    t_max = _check_num(t_max, "t_max")
    base_lo, base_hi, base_mid = find_critical_cutoff(
        nu=nu, lo=0.001, hi=0.005, iters=28, dt=dt_ref, t_max=t_max, n_quad=32
    )
    base_bracket = {
        "lo": base_lo,
        "hi": base_hi,
        "mid": base_mid,
        "width": base_hi - base_lo,
        "dt": dt_ref,
        "t_max": t_max,
        "n_quad": 32,
    }
    dt_brackets = {}
    for dt_val in dts:
        dt_val = _check_num(dt_val, "dt")
        dt_key = f"dt_{dt_val!r}"
        if dt_val == dt_ref:
            dt_brackets[dt_key] = dict(base_bracket)
        else:
            lo_d, hi_d, mid_d = find_critical_cutoff(
                nu=nu, lo=base_mid - 1e-5, hi=base_mid + 1e-5, iters=20, dt=dt_val, t_max=t_max, n_quad=32
            )
            dt_brackets[dt_key] = {
                "lo": lo_d,
                "hi": hi_d,
                "mid": mid_d,
                "width": hi_d - lo_d,
                "dt": dt_val,
                "t_max": t_max,
                "n_quad": 32,
            }
    nquad_brackets = {}
    for nq in n_quads:
        nq = _check_n_quad(nq)
        if nq == 32:
            nquad_brackets[f"nquad_{nq}"] = dict(base_bracket)
        else:
            lo_q, hi_q, mid_q = find_critical_cutoff(
                nu=nu, lo=base_mid - 1e-5, hi=base_mid + 1e-5, iters=20, dt=dt_ref, t_max=t_max, n_quad=nq
            )
            nquad_brackets[f"nquad_{nq}"] = {
                "lo": lo_q,
                "hi": hi_q,
                "mid": mid_q,
                "width": hi_q - lo_q,
                "dt": dt_ref,
                "t_max": t_max,
                "n_quad": nq,
            }
    nq_mids = [b["mid"] for b in nquad_brackets.values()]
    dt_mids = [b["mid"] for b in dt_brackets.values()]
    spread_all_nquad = (max(nq_mids) - min(nq_mids)) if nq_mids else 0.0
    spread_32_48 = (
        abs(nquad_brackets["nquad_48"]["mid"] - nquad_brackets["nquad_32"]["mid"])
        if ("nquad_32" in nquad_brackets and "nquad_48" in nquad_brackets)
        else None
    )
    spread_all_dt = (max(dt_mids) - min(dt_mids)) if dt_mids else 0.0
    combined_lo = min(b["lo"] for b in nquad_brackets.values()) if nquad_brackets else base_lo
    combined_hi = max(b["hi"] for b in nquad_brackets.values()) if nquad_brackets else base_hi
    return {
        "bracket": base_bracket,
        "dt_ref": dt_ref,
        "t_max": t_max,
        "nquad_brackets": nquad_brackets,
        "dt_brackets": dt_brackets,
        "bisection_width_nquad_32": base_bracket["width"],
        "cross_nquad_spread": spread_all_nquad,
        "nquad_32_48_spread": spread_32_48,
        "cross_dt_spread": spread_all_dt,
        "combined_nquad_envelope": {
            "lo": combined_lo,
            "hi": combined_hi,
            "width": combined_hi - combined_lo,
        },
    }


def benchmark_all():
    conv = critical_cutoff_convergence()
    bracket = conv.pop("bracket")
    return {
        "paper": "arXiv:2611.35205v1",
        "msle_cutoff": MSLE_CUTOFF,
        "halo02": HALO02,
        "poisson_source_convention": {
            "physical_density": "rho_hat(Psi_hat) = rho / rho_s = rho_norm_factor * rho_tilde(Psi_hat)",
            "normalization_factor": "4 * sqrt(2) * pi * C * q^(3/2) * B(nu + 1, 3/2)",
            "rescaled_source": "rho_tilde(Psi_hat) = Psi_hat^(nu + 3/2) * F(Psi_hat)",
        },
        "critical_cutoff_eps0": bracket["mid"],
        "critical_cutoff_bracket": bracket,
        "critical_cutoff_convergence": conv,
        "models": [solve_poisson(m) for m in MODELS],
        "table4_form3": solve_poisson(TABLE4_FORM3),
    }


def format_table(report):
    hdr = f"{'Model':12s} {'MSLE':>6s} {'Status':8s} {'g_in':>6s} {'g(Rvir)':>7s} {'g_end':>7s} {'FiniteM':>7s} {'r_trunc/Rvir':>12s} {'Regime':27s} {'OM_bias@rs':>10s}"
    br = report["critical_cutoff_bracket"]
    conv = report["critical_cutoff_convergence"]
    s32_48 = conv["nquad_32_48_spread"]
    s32_48_str = "N/A" if s32_48 is None else f"{s32_48:.2e}"
    lines = [
        f"PySR 4-Model Dark-Matter Halo Benchmark ({report['paper']}, Halo 02: q={report['halo02']['q']}, R200m={report['halo02']['r200m_kpc']} kpc)",
        (
            f"Critical exponential cutoff (mu=nu=ln 10, t_max={br['t_max']:g}, dt={br['dt']:g}, n_quad={br['n_quad']}): "
            f"eps0_c = {report['critical_cutoff_eps0']:.6f} ({report['critical_cutoff_eps0']:.10f}, "
            f"bisection width={br['width']:.2e}; cross-n_quad spread={conv['cross_nquad_spread']:.2e}, 32-vs-48={s32_48_str})"
        ),
        "",
        hdr,
        "-" * len(hdr),
    ]
    for r in (*report["models"], report["table4_form3"]):
        gv = "N/A" if r["gamma_vir"] is None else f"{r['gamma_vir']:.3f}"
        ge = "N/A" if r["gamma_end"] is None else f"{r['gamma_end']:.4f}"
        if r["r_trunc_over_r200m"] is not None:
            rt = f"{r['r_trunc_over_r200m']:.3f}"
        elif r["mass_regime"] in ("infinite_mass_tail", "finite_mass_infinite_extent"):
            rt = "INF"
        else:
            rt = "UNRESOLVED"
        om = "N/A" if r["jeans_deficit_om_rs_pct"] is None else f"{r['jeans_deficit_om_rs_pct']:+.2f}%"
        lines.append(
            f"{r['key']:12s} {r['msle']:6.4f} {r['paper_status']:8s} {r['gamma_in']:6.4f} {gv:>7s} {ge:>7s} "
            f"{str(r['finite_mass']):>7s} {rt:>12s} {r['mass_regime']:27s} {om:>10s}"
        )
    return "\n".join(lines)


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--json", action="store_true", help="emit strict JSON report")
    args = p.parse_args(argv)
    report = benchmark_all()
    print(json.dumps(report, indent=2, allow_nan=False) if args.json else format_table(report))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
