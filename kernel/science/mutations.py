"""Recreate 68 negative inputs from the 14 reviewed Rattle packages.

Only local file operations. No imports from the source tree, no execution,
and no verification of theorems. The separate vacuity study is excluded.
"""
from hashlib import sha256
from pathlib import Path
import stat


# PR number -> kernel name, reviewed input tree digest (raw LF bytes).
_KERNELS = {
    '286': ('velocity', '52a53561ceaf03dac7aab3c832f67781696435c4ac2cc3774e72e84b69ffe8ff'),
    '288': ('heat', 'afbdffda22af1ff84604159763d379f2c49b30d59c1da88a002e95e1e65e9eb8'),
    '301': ('velocity_io', 'b1e20f6acebacc711f9dbb4ab389dd8626144cc407d26455b0444fec4730257b'),
    '302': ('snell', '1e7a84ba01bb36c4934eb43652507e87e2c1a90f591a9730bb1467e904bef9ce'),
    '304': ('parallel', '0d9d006b9466002c55cebd3a4247ac651ede15b128cbe3f107d645d685ed305f'),
    '308': ('galileo', '3b785bf024c3edf84a44890c37f468c440ef80fb158876b000f1d084e9fc9ebb'),
    '310': ('boyle', 'e5c77e2708742cf447f6e5c787ad3bee3edb465f465c8fb8f7bb2b4df7f29898'),
    '312': ('newton', '3c6b1932cfbfec39d72473516b56b66da90a31782d41eea12082abab2fda6570'),
    '316': ('kepler', '7b84dd93dbccf46258db1bc06b4beb0ab7d9e7d2c028769530b4b840f2979592'),
    '326': ('heat_io', '15e378c8ec6371b624d333a933c6b538e5ff1f74d3feeb95616a1789792ca44f'),
    '334': ('coulomb', '2d47966bee50001319fb1a2281e75498f606f43eea17c53dfb295f665051b230'),
    '340': ('kirchhoff', '87968ae369f4caf506ce1bdcbb1be2917372ad217c82bd6671c1dc44be4a016f'),
    '341': ('cooling', '9c14760d36a55a62a08f2f6f6dd2fb9eee50d126367ac86bbf937abc3ae5fbca'),
    '346': ('hooke', 'fc7f29aaace898e6f027fa9602bb71330f231cb3d8e7191bc6d21064b6bc32a0'),
}

_LIB = 'src/lib.rt'
_CORE = 'core/src/lib.rt'
_MAIN = 'app/src/main.rt'
_GUARANTEE = 'app/proofs/Guarantee.antt'

# ID -> case, file, 1-based line, exact original lines, replacement lines.
# One contiguous change per input. Line numbers distinguish repeated guards.
_EDITS = {
    '286_0': ('mutant_break_symmetry', _LIB, 35,
              '        speed_product(p, q) <= 65\n',
              '        speed_product(p, p) <= 65\n'),
    '286_1': ('mutant_narrow_u8_mul', _LIB, 18,
              '    (p as u16) * (q as u16)\n',
              '    (p * q) as u16\n'),
    '286_2': ('mutant_reject_origin', _LIB, 32,
              '    if p == 0 || q == 0 {\n        true\n',
              '    if p == 0 && q == 0 {\n        false\n'),
    '286_3': ('mutant_threshold_66', _LIB, 35,
              '        speed_product(p, q) <= 65\n',
              '        speed_product(p, q) <= 66\n'),
    '288_0': ('mutant_allow_zero_dx', _LIB, 32,
              '    if dx == 0 {\n',
              '    if dx == 0 && (alpha != 0 || dt != 0) {\n'),
    '288_1': ('mutant_break_dirichlet_bc', _LIB, 115,
              '        Some(0)\n',
              '        Some(u_center)\n'),
    '288_2': ('mutant_relax_cfl', _LIB, 37,
              '        2u32 * r_num <= r_den\n',
              '        r_num <= r_den\n'),
    '288_3': ('mutant_stencil_wrong_neighbor', _LIB, 76,
              '            r_num * (u_left as u32) + w_center * (u_center as u32) + r_num * (u_right as u32);\n',
              '            r_num * (u_left as u32) + w_center * (u_center as u32) + r_num * (u_left as u32);\n'),
    '301_0': ('threshold_66', _CORE, 35,
              '        speed_product(p, q) <= 65\n',
              '        speed_product(p, q) <= 66\n'),
    '301_1': ('swap_output', _MAIN, 35,
              '                dst[pos] = 1;\n                dst[pos + 1] = sum;\n',
              '                dst[pos] = sum;\n                dst[pos + 1] = 1;\n'),
    '301_2': ('status_truncated', _MAIN, 92,
              '                return Err(1);\n',
              '                return Ok(());\n'),
    '301_3': ('claim', _GUARANTEE, 20,
              '  may_panic = false;\n',
              '  may_panic = true;\n'),
    '302_0': ('mutant_allow_zero_n2', _LIB, 42,
              '    if n1 == 0 || n2 == 0 || radius == 0 || h1 > radius {\n',
              '    if n1 == 0 || radius == 0 || h1 > radius {\n'),
    '302_1': ('mutant_narrow_u8_mul', _LIB, 25,
              '    (n as u16) * (h as u16)\n',
              '    (n * h) as u16\n'),
    '302_2': ('mutant_relax_tir_bound', _LIB, 45,
              '        optical_moment(n1, h1) <= optical_moment(n2, radius)\n',
              '        optical_moment(n1, h1) <= optical_moment(n2, radius) + 1\n'),
    '302_3': ('mutant_swap_indices', _LIB, 45,
              '        optical_moment(n1, h1) <= optical_moment(n2, radius)\n',
              '        optical_moment(n2, h1) <= optical_moment(n1, radius)\n'),
    '302_4': ('mutant_truncate_int_div', _LIB, 78,
              '        Some((optical_moment(n1, h1), n2 as u16))\n',
              '        Some((optical_moment(n1, h1) / (n2 as u16), 1u16))\n'),
    '304_0': ('mutant_allow_zero_denominator', _LIB, 29,
              '    r1 != 0 || r2 != 0\n',
              '    true\n'),
    '304_1': ('mutant_narrow_u16_voltage', _LIB, 74,
              '        let prod: u32 = (r1 as u32) * (r2 as u32);\n        let num: u32 = (current as u32) * prod;\n',
              '        let prod: u16 = (r1 as u16) * (r2 as u16);\n        let num: u32 = ((current as u16) * prod) as u32;\n'),
    '304_2': ('mutant_series_sum_confusion', _LIB, 51,
              '        Some((num, den))\n',
              '        Some((den, 1u16))\n'),
    '304_3': ('mutant_truncate_int_div', _LIB, 51,
              '        Some((num, den))\n',
              '        Some((num / den, 1u16))\n'),
    '308_0': ('allow_nonzero_v0', _LIB, 82,
              '    v0 == 0 && dt1 > 0 && dt1 == dt2 && a1 > 0 && a1 == a2\n',
              '    dt1 > 0 && dt1 == dt2 && a1 > 0 && a1 == a2\n'),
    '308_1': ('drop_v0_term', _LIB, 17,
              '    2 * v * time + acc * (time * time)\n',
              '    acc * (time * time)\n'),
    '308_2': ('left_euler_drift', _LIB, 72,
              '    (v_start + v_end) * step\n',
              '    2 * v_start * step\n'),
    '308_3': ('u32_overflow_narrow', _LIB, 43,
              '    let first_step = (a as u64) * ((dt as u64) * (dt as u64));\n    let odd_factor = 2 * (k as u64) + 1;\n    odd_factor * first_step\n',
              '    let first_step = (a as u32) * ((dt as u32) * (dt as u32));\n    let odd_factor = 2 * (k as u32) + 1;\n    (odd_factor * first_step) as u64\n'),
    '308_4': ('wrong_odd_factor', _LIB, 44,
              '    let odd_factor = 2 * (k as u64) + 1;\n',
              '    let odd_factor = 2 * (k as u64) + 2;\n'),
    '310_0': ('mutant_allow_zero_volume', _LIB, 37,
              '    if p1 == 0 || v1 == 0 || p2 == 0 || v2 == 0 {\n',
              '    if p1 == 0 || p2 == 0 {\n'),
    '310_1': ('mutant_invert_monotonicity', _LIB, 56,
              '        v2 < v1\n',
              '        v1 < v2\n'),
    '310_2': ('mutant_narrow_u32_tol_mul', _LIB, 40,
              '        let pv1: u64 = pv_product(p1, v1) as u64;\n        let pv2: u64 = pv_product(p2, v2) as u64;\n        79u64 * pv1 <= 80u64 * pv2 && 80u64 * pv2 <= 81u64 * pv1\n',
              '        let pv1: u32 = pv_product(p1, v1);\n        let pv2: u32 = pv_product(p2, v2);\n        79u32 * pv1 <= 80u32 * pv2 && 80u32 * pv2 <= 81u32 * pv1\n'),
    '310_3': ('mutant_relax_tolerance_bound', _LIB, 42,
              '        79u64 * pv1 <= 80u64 * pv2 && 80u64 * pv2 <= 81u64 * pv1\n',
              '        79u64 * pv1 <= 80u64 * pv2 && 80u64 * pv2 <= 82u64 * pv1\n'),
    '310_4': ('mutant_truncate_int_div', _LIB, 76,
              '        Some((pv_product(p1, v1), v2))\n',
              '        Some((pv_product(p1, v1) / (v2 as u32), 1u16))\n'),
    '312_0': ('drop_cross_term', _LIB, 61,
              '    norm_sq(vx, vy) + norm_sq(wx, wy) + 2 * dot_product(vx, vy, wx, wy)\n',
              '    norm_sq(vx, vy) + norm_sq(wx, wy)\n'),
    '312_1': ('drop_y_component', _LIB, 37,
              '    x64 * x64 + y64 * y64\n',
              '    x64 * x64\n'),
    '312_2': ('i32_overflow_narrow', _LIB, 35,
              '    let x64 = x as i64;\n    let y64 = y as i64;\n    x64 * x64 + y64 * y64\n',
              '    let x32 = x as i32;\n    let y32 = y as i32;\n    (x32 * x32 + y32 * y32) as i64\n'),
    '312_3': ('scalar_sum_conflation', _LIB, 61,
              '    norm_sq(vx, vy) + norm_sq(wx, wy) + 2 * dot_product(vx, vy, wx, wy)\n',
              '    norm_sq(vx, vy) + norm_sq(wx, wy) + 2 * ((vx as i64) * (wy as i64) + (vy as i64) * (wx as i64))\n'),
    '312_4': ('wrong_dot_sign', _LIB, 61,
              '    norm_sq(vx, vy) + norm_sq(wx, wy) + 2 * dot_product(vx, vy, wx, wy)\n',
              '    norm_sq(vx, vy) + norm_sq(wx, wy) - 2 * dot_product(vx, vy, wx, wy)\n'),
    '316_0': ('mutant_drop_positivity_guard', _LIB, 45,
              '    if t1 == 0 || a1 == 0 || t2 == 0 || a2 == 0 {\n        false\n    } else {\n        kepler_cross_term(t1, a2) == kepler_cross_term(t2, a1)\n    }\n',
              '    kepler_cross_term(t1, a2) == kepler_cross_term(t2, a1)\n'),
    '316_1': ('mutant_drop_u64_domain_cap', _LIB, 89,
              '        || t1 > 3300 || a1 > 1900 || t2 > 3300 || a2 > 1900\n',
              ''),
    '316_2': ('mutant_narrow_u32_cross', _LIB, 27,
              '    let t64: u64 = t as u64;\n    let a64: u64 = a as u64;\n    let t_sq: u64 = t64 * t64;\n    let a_cb: u64 = (a64 * a64) * a64;\n    t_sq * a_cb\n',
              '    let t32: u32 = t;\n    let a32: u32 = a as u32;\n    let t_sq: u32 = t32 * t32;\n    let a_cb: u32 = (a32 * a32) * a32;\n    (t_sq * a_cb) as u64\n'),
    '316_3': ('mutant_relax_tolerance_bound', _LIB, 72,
              '        199u64 * lhs <= 200u64 * rhs && 200u64 * rhs <= 201u64 * lhs\n',
              '        199u64 * lhs <= 200u64 * rhs && 200u64 * rhs <= 202u64 * lhs\n'),
    '316_4': ('mutant_swap_exponents', _LIB, 29,
              '    let t_sq: u64 = t64 * t64;\n    let a_cb: u64 = (a64 * a64) * a64;\n    t_sq * a_cb\n',
              '    let t_cb: u64 = (t64 * t64) * t64;\n    let a_sq: u64 = a64 * a64;\n    t_cb * a_sq\n'),
    '326_0': ('relax_cfl', _CORE, 37,
              '        2u32 * r_num <= r_den\n',
              '        2u32 * r_num <= r_den + 1u32\n'),
    '326_1': ('stencil_wrong_neighbor', _CORE, 76,
              '            r_num * (u_left as u32) + w_center * (u_center as u32) + r_num * (u_right as u32);\n',
              '            r_num * (u_left as u32) + w_center * (u_center as u32) + r_num * (u_left as u32);\n'),
    '326_2': ('swap_endian', _MAIN, 48,
              '                dst[out_pos + 1] = lo as u8;\n                dst[out_pos + 2] = hi as u8;\n',
              '                dst[out_pos + 1] = hi as u8;\n                dst[out_pos + 2] = lo as u8;\n'),
    '326_3': ('status_truncated', _MAIN, 123,
              '                return Err(1);\n',
              '                return Ok(());\n'),
    '326_4': ('claim', _GUARANTEE, 20,
              '  may_panic = false;\n',
              '  may_panic = true;\n'),
    '334_0': ('mutant_allow_zero_distance', _LIB, 49,
              '    if tau1 == 0 || d1 == 0 || tau2 == 0 || d2 == 0 {\n',
              '    if tau1 == 0 || tau2 == 0 {\n'),
    '334_1': ('mutant_invert_monotonicity', _LIB, 82,
              '    coulomb_exact_match(tau1, d1, tau2, d2) && d2 < d1\n',
              '    coulomb_exact_match(tau1, d1, tau2, d2) && d1 < d2\n'),
    '334_2': ('mutant_linear_instead_of_square', _LIB, 28,
              '    t64 * (d64 * d64)\n',
              '    t64 * d64\n'),
    '334_3': ('mutant_narrow_overflow', _LIB, 26,
              '    let t64: u64 = tau as u64;\n    let d64: u64 = d as u64;\n    t64 * (d64 * d64)\n',
              '    let t32: u32 = tau as u32;\n    let d32: u32 = d as u32;\n    (t32 * (d32 * d32)) as u64\n'),
    '334_4': ('mutant_relax_tolerance', _LIB, 71,
              '        19u64 * lhs <= 20u64 * rhs && 20u64 * rhs <= 21u64 * lhs\n',
              '        19u64 * lhs <= 20u64 * rhs && 20u64 * rhs <= 22u64 * lhs\n'),
    '340_0': ('mutant_allow_zero_resistor', _LIB, 96,
              '    if w1 == 0 || w2 == 0 || w3 == 0 || w4 == 0 {\n        false\n    } else {\n        (w1 as u32) * (w4 as u32) == (w2 as u32) * (w3 as u32)\n    }\n',
              '    (w1 as u32) * (w4 as u32) == (w2 as u32) * (w3 as u32)\n'),
    '340_1': ('mutant_drop_kcl_branch', _LIB, 33,
              '    let node_c = (i1 as i32) + (i2 as i32) - (i5 as i32);\n',
              '    let node_c = (i1 as i32) + (i2 as i32);\n'),
    '340_2': ('mutant_narrow_kvl_overflow', _LIB, 48,
              '    (i1 as i64) * (w1 as i64) + (i5 as i64) * (w5 as i64) - (i3 as i64) * (w3 as i64)\n',
              '    ((i1 as i32) * (w1 as i32) + (i5 as i32) * (w5 as i32) - (i3 as i32) * (w3 as i32)) as i64\n'),
    '340_3': ('mutant_wrong_bridge_cross_product', _LIB, 99,
              '        (w1 as u32) * (w4 as u32) == (w2 as u32) * (w3 as u32)\n',
              '        (w1 as u32) * (w3 as u32) == (w2 as u32) * (w4 as u32)\n'),
    '340_4': ('mutant_wrong_kvl_galv_sign', _LIB, 61,
              '    (i2 as i64) * (w2 as i64) + (i5 as i64) * (w5 as i64) - (i4 as i64) * (w4 as i64)\n',
              '    (i2 as i64) * (w2 as i64) - (i5 as i64) * (w5 as i64) - (i4 as i64) * (w4 as i64)\n'),
    '341_0': ('mutant_allow_zero_temp', _LIB, 73,
              '    if d2 > 0 && d2 < d1 && d1 < d0 {\n',
              '    if d2 < d1 && d1 < d0 {\n'),
    '341_1': ('mutant_conflate_linear_with_geometric', _LIB, 30,
              '        cooling_product_u32(d1, d1) == cooling_product_u32(d0, d2)\n',
              '        (d0 as u32) + (d2 as u32) == 2u32 * (d1 as u32)\n'),
    '341_2': ('mutant_drop_strict_decreasing', _LIB, 29,
              '    if d2 > 0 && d2 < d1 && d1 < d0 {\n',
              '    if d2 > 0 && d1 > 0 && d0 > 0 {\n'),
    '341_3': ('mutant_flip_radiative_ineq', _LIB, 59,
              '        cooling_product_u32(d1, d1) < cooling_product_u32(d0, d2)\n',
              '        cooling_product_u32(d1, d1) > cooling_product_u32(d0, d2)\n'),
    '341_4': ('mutant_forget_ambient_subtraction', _LIB, 88,
              '        is_geometric_cooling(t0 - ta, t1 - ta, t2 - ta)\n',
              '        is_geometric_cooling(t0, t1, t2)\n'),
    '341_5': ('mutant_narrow_u16_mul', _LIB, 18,
              '    (a as u32) * (b as u32)\n',
              '    (a * b) as u32\n'),
    '346_0': ('mutant_allow_zero_extension', _LIB, 40,
              '    if f1 > 0 && f2 > 0 && x1 > 0 && x2 > 0 && x1 <= x_yield && x2 <= x_yield {\n',
              '    if f1 > 0 && f2 > 0 && x1 <= x_yield && x2 <= x_yield {\n'),
    '346_1': ('mutant_drop_half_in_energy', _LIB, 56,
              '        2u64 * u == hooke_two_energy_u64(k, x)\n',
              '        u == hooke_two_energy_u64(k, x)\n'),
    '346_2': ('mutant_forget_baseline_subtraction', _LIB, 109,
              '        hooke_proportional(f1, l1 - l0, f2, l2 - l0, x_yield)\n',
              '        hooke_proportional(f1, l1, f2, l2, x_yield)\n'),
    '346_3': ('mutant_ignore_yield_limit', _LIB, 40,
              '    if f1 > 0 && f2 > 0 && x1 > 0 && x2 > 0 && x1 <= x_yield && x2 <= x_yield {\n',
              '    if f1 > 0 && f2 > 0 && x1 > 0 && x2 > 0 {\n'),
    '346_4': ('mutant_narrow_u16_energy', _LIB, 26,
              '    let k64 = k as u64;\n    let x64 = x as u64;\n    k64 * (x64 * x64)\n',
              '    (k * (x * x)) as u64\n'),
    '346_5': ('mutant_wrong_cross_ratio', _LIB, 41,
              '        (f1 as u32) * (x2 as u32) == (f2 as u32) * (x1 as u32)\n',
              '        (f1 as u32) * (x1 as u32) == (f2 as u32) * (x2 as u32)\n'),
}

# Digest of the original 335 files, keyed by "<id>/<path>".
_EXPECTED = '3e18022fce0ba74a8f2f3ad3d32cbed7880cc8c9a5fde613e3066fc06d51c0bb'


def _digest(files):
    """Hash sorted relative POSIX names, NULs and 32-byte content digests."""
    result = sha256()
    for name, data in sorted(files.items()):
        result.update(name.encode("utf-8") + b"\0" + sha256(data).digest())
    return result.hexdigest()


def _mode(path):
    meta = path.lstat()
    if stat.S_ISLNK(meta.st_mode) or getattr(meta, "st_file_attributes", 0) & 0x400:
        raise ValueError(f"Links and reparse points are unsupported: {path}")
    return meta.st_mode


def _read_package(root):
    files = {}

    def visit(path):
        mode = _mode(path)
        if stat.S_ISDIR(mode):
            for child in path.iterdir():
                visit(child)
        elif stat.S_ISREG(mode):
            files[path.relative_to(root).as_posix()] = path.read_bytes()
        else:
            raise ValueError(f"Expected a regular source file: {path}")

    visit(root)
    return files


def materialize(positive: Path, dest: Path) -> dict:
    """Write each variant under dest/<id> and return {id: {name, case}}.

    positive/<PR> must match the reviewed packages exactly, including LF.
    dest must be new or empty. Validate all inputs and edits before writing.
    Neither a compiler nor an index file is needed.
    """
    positive, dest = Path(positive), Path(dest)
    if not stat.S_ISDIR(_mode(positive)):
        raise NotADirectoryError(positive)
    if dest.exists() and (not stat.S_ISDIR(_mode(dest)) or any(dest.iterdir())):
        raise FileExistsError(f"Expected a new or empty directory: {dest}")
    packages = {}
    for pr, (_, expected) in _KERNELS.items():
        files = _read_package(positive / pr)
        if _digest(files) != expected:
            raise ValueError(f"Reviewed sources differ for PR {pr}")
        packages[pr] = files

    outputs, index = {}, {}
    for key, (case, path, line, before, after) in _EDITS.items():
        pr = key.split("_")[0]
        files = packages[pr].copy()
        lines = files[path].decode("utf-8").splitlines(keepends=True)
        start = line - 1
        end = start + before.count("\n")
        if "".join(lines[start:end]) != before or before == after:
            raise ValueError(f"Invalid edit {key} at {path}:{line}")
        lines[start:end] = [after]
        files[path] = "".join(lines).encode("utf-8")
        outputs.update({f"{key}/{p}": data for p, data in files.items()})
        index[key] = {"name": _KERNELS[pr][0], "case": case}

    if len(index) != 68 or _digest(outputs) != _EXPECTED:
        raise ValueError("Reconstructed controls differ from the reference set")
    dest.mkdir(parents=True, exist_ok=True)
    for relative, data in outputs.items():
        path = dest / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("xb") as stream:
            stream.write(data)
    return index
