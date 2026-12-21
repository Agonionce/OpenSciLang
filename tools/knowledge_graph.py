"""Executable Multi-Paper Scientific Knowledge Graph Engine for OpenSciLang.

Provides four zero-dependency CLI operations over composable scientific graphs
(`knowledge/graphs/*.json`, schema `knowledge/schema.json`):

  1. `validate`       Strict schema check, DAG acyclicity on `depends_on`, strict
                      separation of `cites` vs `depends_on`, assumption provenance
                      audit, and live on-disk verification of `rattle_link` and
                      `repo_links`.
  2. `revise`         Minimal invalidated transitive closure vs unaffected reusable
                      closure when dropping one or more nodes, strictly following
                      `depends_on` edges only (proving `cites`-only nodes are never
                      falsely invalidated).
  3. `query-pendulum` Multi-paper pendulum composer ("4th researcher" solver) that
                      enforces `L_center = L_top + R`, separates raw-L_top error,
                      exact AGM elliptic-integral amplitude error, and finite-sphere
                      inertia error against a caller tolerance `tol`.
  4. `discriminate`   Optimal next-experiment designer maximizing observable
                      separation |Delta y| between competing models within physical
                      grids and reporting 3-sigma / 5-sigma budgets for the
                      uncertainty of the final contrast.

Uses Python 3 standard library only, zero bare `assert` statements, deterministic
JSON output byte-identical under `python3 -B -I` and `python3 -B -I -O`, and exits
with code 64 (EX_USAGE) on CLI usage errors.
"""

import argparse
from collections import deque
import json
import math
from pathlib import Path
import re
import sys


EXIT_USAGE = 64
REPO_ROOT = Path(__file__).resolve().parents[1]
KNOWLEDGE_DIR = REPO_ROOT / "knowledge"
GRAPHS_DIR = KNOWLEDGE_DIR / "graphs"
SCHEMA_PATH = KNOWLEDGE_DIR / "schema.json"

VALID_KINDS = frozenset({
    "assumption",
    "equation",
    "approximation",
    "model",
    "adapter",
    "correction",
    "transfer",
    "discrepancy",
    "counterexample",
    "bibliography_note",
})

VALID_STATUSES = frozenset({
    "verified_in_rattle",
    "recomputed_exact",
    "empirical_bounded",
    "open_dispute",
    "falsified_outside_domain",
})

VALID_PROVENANCES = frozenset({
    "stated_in_source",
    "derived",
    "introduced_in_modeling",
})

VALID_RELATIONS = frozenset({
    "derives_from",
    "approximates",
    "requires_assumption",
    "measures_via",
    "transfers_structure_from",
})

VALID_DISPUTE_STATUSES = frozenset({
    "open",
    "resolved_by_domain_restriction",
    "falsified_outside_domain",
})

GRAPH_ID_RE = re.compile(r"^[a-z][a-z0-9_]{1,63}$")
NODE_ID_RE = re.compile(r"^[a-z][a-z0-9_]*(\.[a-z0-9_]+)+$")

DISCRIMINATE_PAIRS = (
    "pendulum_small_vs_exact",
    "pendulum_point_vs_sphere",
    "cooling_newton_vs_stefan_boltzmann",
    "coulomb_r2_vs_r1_vs_r3",
    "oscillator_viscous_vs_dry_friction",
)


class GraphValidationError(ValueError):
    """Raised when a knowledge graph violates schema, DAG, citation, or repo-link rules."""


def _require(cond: bool, msg: str) -> None:
    if not cond:
        raise GraphValidationError(msg)


def unique_pairs(pairs: list[tuple[str, object]]) -> dict[str, object]:
    obj: dict[str, object] = {}
    for key, value in pairs:
        if key in obj:
            raise GraphValidationError(f"Duplicate JSON key: {key!r}")
        obj[key] = value
    return obj


def load_json_strict(path: Path) -> dict:
    raw = path.read_bytes()
    data = json.loads(raw.decode("utf-8"), object_pairs_hook=unique_pairs)
    _require(isinstance(data, dict), f"Expected top-level JSON object in {path}")
    return data


def resolve_graph_path(graph_ref: str, graphs_dir: Path = GRAPHS_DIR) -> Path:
    candidate = Path(graph_ref)
    if candidate.is_file():
        return candidate.resolve()
    named = graphs_dir / (graph_ref if graph_ref.endswith(".json") else f"{graph_ref}.json")
    if named.is_file():
        return named.resolve()
    raise FileNotFoundError(f"Graph not found: {graph_ref!r}")


def _check_nonempty_str(val: object, ctx: str) -> str:
    _require(isinstance(val, str) and len(val.strip()) > 0, f"{ctx} must be a non-empty string")
    return val  # type: ignore[return-value]


def _check_exact_keys(obj: object, required: set[str], optional: set[str], ctx: str) -> dict:
    _require(isinstance(obj, dict), f"{ctx} must be a JSON object")
    keys = set(obj.keys())  # type: ignore[union-attr]
    missing = sorted(required - keys)
    extra = sorted(keys - (required | optional))
    _require(not missing, f"{ctx} missing required keys: {missing}")
    _require(not extra, f"{ctx} has unexpected keys: {extra}")
    return obj  # type: ignore[return-value]


def _safe_repo_path(rel_path: str, repo_root: Path, ctx: str) -> Path:
    _check_nonempty_str(rel_path, ctx)
    _require(
        not rel_path.startswith("/") and "\\" not in rel_path and ".." not in Path(rel_path).parts,
        f"{ctx} must be a safe relative repo path without traversal: {rel_path!r}",
    )
    resolved = (repo_root / rel_path).resolve()
    root_resolved = repo_root.resolve()
    _require(
        resolved == root_resolved or root_resolved in resolved.parents,
        f"{ctx} escapes repository root: {rel_path!r}",
    )
    _require(resolved.is_file(), f"{ctx} target file does not exist on disk: {rel_path!r}")
    return resolved


def find_dependency_cycle(nodes_by_id: dict[str, dict]) -> list[str] | None:
    """Return an explicit directed cycle path in `depends_on`, or None if acyclic."""
    # state: 0 = unvisited, 1 = visiting, 2 = done
    state: dict[str, int] = {nid: 0 for nid in nodes_by_id}
    stack: list[str] = []
    pos_in_stack: dict[str, int] = {}

    def dfs(u: str) -> list[str] | None:
        state[u] = 1
        pos_in_stack[u] = len(stack)
        stack.append(u)
        for edge in nodes_by_id[u]["depends_on"]:
            v = edge["target"]
            if state[v] == 1:
                return stack[pos_in_stack[v] :] + [v]
            if state[v] == 0:
                cyc = dfs(v)
                if cyc is not None:
                    return cyc
        stack.pop()
        del pos_in_stack[u]
        state[u] = 2
        return None

    for nid in sorted(nodes_by_id):
        if state[nid] == 0:
            cyc = dfs(nid)
            if cyc is not None:
                return cyc
    return None


def validate_graph_data(graph: dict, repo_root: Path = REPO_ROOT) -> dict:
    """Validate an in-memory graph dictionary against all schema, DAG, citation,
    provenance, and live repo-link invariants. Returns a structured audit summary."""
    _check_exact_keys(
        graph,
        {"schema_version", "graph_id", "title", "summary", "sources", "nodes"},
        set(),
        "graph",
    )
    _require(graph["schema_version"] == "1.0.0", f"Unsupported schema_version: {graph['schema_version']!r}")
    graph_id = _check_nonempty_str(graph["graph_id"], "graph.graph_id")
    _require(GRAPH_ID_RE.match(graph_id) is not None, f"Invalid graph_id: {graph_id!r}")
    _check_nonempty_str(graph["title"], "graph.title")
    _check_nonempty_str(graph["summary"], "graph.summary")

    sources = graph["sources"]
    _require(isinstance(sources, dict) and len(sources) >= 1, "graph.sources must be a non-empty object")
    for s_key, s_val in sources.items():
        _check_nonempty_str(s_key, "source key")
        s_obj = _check_exact_keys(
            s_val,
            {"citation", "year", "locator"},
            {"url_or_doi"},
            f"sources[{s_key!r}]",
        )
        _check_nonempty_str(s_obj["citation"], f"sources[{s_key!r}].citation")
        _check_nonempty_str(s_obj["locator"], f"sources[{s_key!r}].locator")
        year = s_obj["year"]
        _require(
            isinstance(year, int) and not isinstance(year, bool) and 1500 <= year <= 2100,
            f"sources[{s_key!r}].year must be an integer in [1500, 2100]",
        )
        if "url_or_doi" in s_obj:
            _check_nonempty_str(s_obj["url_or_doi"], f"sources[{s_key!r}].url_or_doi")

    nodes = graph["nodes"]
    _require(isinstance(nodes, list) and len(nodes) >= 1, "graph.nodes must be a non-empty list")

    nodes_by_id: dict[str, dict] = {}
    for idx, node in enumerate(nodes):
        ctx = f"nodes[{idx}]"
        n_obj = _check_exact_keys(
            node,
            {
                "id",
                "kind",
                "title",
                "statement",
                "status",
                "variables",
                "assumptions",
                "depends_on",
                "cites",
                "disputes",
                "failure_records",
            },
            {"rattle_link", "repo_links"},
            ctx,
        )
        nid = _check_nonempty_str(n_obj["id"], f"{ctx}.id")
        _require(NODE_ID_RE.match(nid) is not None, f"Invalid node id format: {nid!r}")
        _require(nid not in nodes_by_id, f"Duplicate node id: {nid!r}")
        _require(n_obj["kind"] in VALID_KINDS, f"{nid}: invalid kind {n_obj['kind']!r}")
        _check_nonempty_str(n_obj["title"], f"{nid}.title")
        _check_nonempty_str(n_obj["statement"], f"{nid}.statement")
        _require(n_obj["status"] in VALID_STATUSES, f"{nid}: invalid status {n_obj['status']!r}")

        _require(isinstance(n_obj["variables"], list), f"{nid}.variables must be a list")
        for v_idx, var in enumerate(n_obj["variables"]):
            v_obj = _check_exact_keys(
                var,
                {"symbol", "meaning", "unit", "historical_symbol", "modern_symbol"},
                set(),
                f"{nid}.variables[{v_idx}]",
            )
            for field in ("symbol", "meaning", "unit", "historical_symbol", "modern_symbol"):
                _check_nonempty_str(v_obj[field], f"{nid}.variables[{v_idx}].{field}")

        _require(
            isinstance(n_obj["assumptions"], list) and len(n_obj["assumptions"]) >= 1,
            f"{nid}.assumptions must be a non-empty list",
        )
        for a_idx, asm in enumerate(n_obj["assumptions"]):
            a_obj = _check_exact_keys(
                asm,
                {"id", "text", "provenance", "source_locator"},
                set(),
                f"{nid}.assumptions[{a_idx}]",
            )
            _check_nonempty_str(a_obj["id"], f"{nid}.assumptions[{a_idx}].id")
            _check_nonempty_str(a_obj["text"], f"{nid}.assumptions[{a_idx}].text")
            _require(
                a_obj["provenance"] in VALID_PROVENANCES,
                f"{nid}.assumptions[{a_idx}].provenance invalid: {a_obj['provenance']!r}",
            )
            _check_nonempty_str(a_obj["source_locator"], f"{nid}.assumptions[{a_idx}].source_locator")

        _require(isinstance(n_obj["disputes"], list), f"{nid}.disputes must be a list")
        for d_idx, disp in enumerate(n_obj["disputes"]):
            d_obj = _check_exact_keys(
                disp,
                {"summary", "source_locator", "status"},
                set(),
                f"{nid}.disputes[{d_idx}]",
            )
            _check_nonempty_str(d_obj["summary"], f"{nid}.disputes[{d_idx}].summary")
            _check_nonempty_str(d_obj["source_locator"], f"{nid}.disputes[{d_idx}].source_locator")
            _require(
                d_obj["status"] in VALID_DISPUTE_STATUSES,
                f"{nid}.disputes[{d_idx}].status invalid: {d_obj['status']!r}",
            )

        _require(isinstance(n_obj["failure_records"], list), f"{nid}.failure_records must be a list")
        for f_idx, frec in enumerate(n_obj["failure_records"]):
            f_obj = _check_exact_keys(
                frec,
                {"regime", "witness", "quantitative_effect"},
                set(),
                f"{nid}.failure_records[{f_idx}]",
            )
            for field in ("regime", "witness", "quantitative_effect"):
                _check_nonempty_str(f_obj[field], f"{nid}.failure_records[{f_idx}].{field}")

        nodes_by_id[nid] = n_obj

    # Pass 2: edges (`depends_on` vs `cites` strict separation) and on-disk repo/Rattle links
    dep_edge_count = 0
    cite_source_count = 0
    cite_node_count = 0
    rattle_links_verified = 0
    repo_links_verified = 0
    provenance_counts = {p: 0 for p in sorted(VALID_PROVENANCES)}

    for nid, n_obj in nodes_by_id.items():
        for asm in n_obj["assumptions"]:
            provenance_counts[asm["provenance"]] += 1

        _require(isinstance(n_obj["depends_on"], list), f"{nid}.depends_on must be a list")
        dep_targets: set[str] = set()
        for e_idx, edge in enumerate(n_obj["depends_on"]):
            e_obj = _check_exact_keys(
                edge,
                {"target", "relation", "note"},
                set(),
                f"{nid}.depends_on[{e_idx}]",
            )
            tgt = _check_nonempty_str(e_obj["target"], f"{nid}.depends_on[{e_idx}].target")
            _require(tgt in nodes_by_id, f"{nid}.depends_on references unknown node: {tgt!r}")
            _require(tgt != nid, f"{nid}.depends_on contains self-loop on {nid!r}")
            _require(
                e_obj["relation"] in VALID_RELATIONS,
                f"{nid}.depends_on[{e_idx}].relation invalid: {e_obj['relation']!r}",
            )
            _check_nonempty_str(e_obj["note"], f"{nid}.depends_on[{e_idx}].note")
            _require(tgt not in dep_targets, f"{nid}.depends_on has duplicate edge to {tgt!r}")
            dep_targets.add(tgt)
            dep_edge_count += 1

        _require(isinstance(n_obj["cites"], list), f"{nid}.cites must be a list")
        cite_node_targets: set[str] = set()
        for c_idx, cite in enumerate(n_obj["cites"]):
            c_obj = _check_exact_keys(
                cite,
                {"target", "target_kind", "locator", "note"},
                set(),
                f"{nid}.cites[{c_idx}]",
            )
            tgt = _check_nonempty_str(c_obj["target"], f"{nid}.cites[{c_idx}].target")
            tkind = c_obj["target_kind"]
            _require(tkind in ("source", "node"), f"{nid}.cites[{c_idx}].target_kind invalid: {tkind!r}")
            _check_nonempty_str(c_obj["locator"], f"{nid}.cites[{c_idx}].locator")
            _check_nonempty_str(c_obj["note"], f"{nid}.cites[{c_idx}].note")
            if tkind == "source":
                _require(tgt in sources, f"{nid}.cites references unknown source: {tgt!r}")
                cite_source_count += 1
            else:
                _require(tgt in nodes_by_id, f"{nid}.cites references unknown node: {tgt!r}")
                _require(tgt != nid, f"{nid}.cites cannot self-cite {nid!r}")
                _require(
                    tgt not in dep_targets,
                    f"{nid}: strict cites/depends_on separation violated for target {tgt!r}",
                )
                cite_node_targets.add(tgt)
                cite_node_count += 1

        if n_obj["status"] == "verified_in_rattle":
            _require(
                "rattle_link" in n_obj,
                f"{nid}: status 'verified_in_rattle' requires a valid rattle_link",
            )

        if "rattle_link" in n_obj:
            rl = _check_exact_keys(n_obj["rattle_link"], {"path", "symbols"}, set(), f"{nid}.rattle_link")
            _require(
                isinstance(rl["path"], str) and rl["path"].startswith("kernel/"),
                f"{nid}.rattle_link.path must live under kernel/: {rl['path']!r}",
            )
            resolved = _safe_repo_path(rl["path"], repo_root, f"{nid}.rattle_link.path")
            text = resolved.read_text("utf-8")
            _require(
                isinstance(rl["symbols"], list) and len(rl["symbols"]) >= 1,
                f"{nid}.rattle_link.symbols must be a non-empty list",
            )
            for sym in rl["symbols"]:
                _check_nonempty_str(sym, f"{nid}.rattle_link.symbols[]")
                _require(
                    sym in text,
                    f"{nid}.rattle_link symbol {sym!r} not found in {rl['path']!r}",
                )
            rattle_links_verified += 1

        if "repo_links" in n_obj:
            rlinks = n_obj["repo_links"]
            _require(isinstance(rlinks, list), f"{nid}.repo_links must be a list")
            for r_idx, rel in enumerate(rlinks):
                _safe_repo_path(rel, repo_root, f"{nid}.repo_links[{r_idx}]")
                repo_links_verified += 1

    cycle = find_dependency_cycle(nodes_by_id)
    _require(cycle is None, f"Cycle detected in depends_on DAG: {' -> '.join(cycle or [])}")

    return {
        "graph_id": graph_id,
        "schema_version": graph["schema_version"],
        "valid": True,
        "node_count": len(nodes_by_id),
        "source_count": len(sources),
        "depends_on_edges": dep_edge_count,
        "cites_source_edges": cite_source_count,
        "cites_node_edges": cite_node_count,
        "rattle_links_verified": rattle_links_verified,
        "repo_links_verified": repo_links_verified,
        "assumption_provenance_counts": provenance_counts,
    }


def revise_graph(graph: dict, dropped_ids: list[str], repo_root: Path = REPO_ROOT) -> dict:
    """Compute exact minimal invalidated transitive closure vs unaffected reusable
    closure when dropping `dropped_ids`, strictly traversing `depends_on` edges only."""
    validate_graph_data(graph, repo_root=repo_root)
    nodes_by_id = {n["id"]: n for n in graph["nodes"]}
    _require(len(dropped_ids) >= 1, "At least one --drop node id is required")
    for did in dropped_ids:
        _require(did in nodes_by_id, f"Unknown node id to drop: {did!r}")

    # Reverse adjacency for depends_on: if B depends_on A, then dropping A invalidates B.
    dependents: dict[str, list[tuple[str, str]]] = {nid: [] for nid in nodes_by_id}
    for nid, n_obj in nodes_by_id.items():
        for edge in n_obj["depends_on"]:
            dependents[edge["target"]].append((nid, edge["relation"]))

    invalidated: set[str] = set()
    reasons: dict[str, list[dict[str, str]]] = {}
    queue: deque[str] = deque()

    for did in sorted(set(dropped_ids)):
        invalidated.add(did)
        reasons[did] = [{"via": did, "relation": "dropped_root"}]
        queue.append(did)

    while queue:
        curr = queue.popleft()
        for child, relation in sorted(dependents[curr]):
            reasons.setdefault(child, []).append({"via": curr, "relation": relation})
            if child not in invalidated:
                invalidated.add(child)
                queue.append(child)

    unaffected = sorted(set(nodes_by_id.keys()) - invalidated)
    cited_only_preserved: list[dict[str, object]] = []
    for nid in unaffected:
        cited_inval = sorted({
            c["target"]
            for c in nodes_by_id[nid]["cites"]
            if c["target_kind"] == "node" and c["target"] in invalidated
        })
        if cited_inval:
            cited_only_preserved.append({
                "node": nid,
                "cites_invalidated": cited_inval,
            })

    return {
        "graph_id": graph["graph_id"],
        "dropped": sorted(set(dropped_ids)),
        "invalidated": sorted(invalidated),
        "unaffected_reusable": unaffected,
        "cited_only_preserved": cited_only_preserved,
        "invalidation_reasons": {k: reasons[k] for k in sorted(reasons)},
        "counts": {
            "total_nodes": len(nodes_by_id),
            "invalidated": len(invalidated),
            "unaffected_reusable": len(unaffected),
            "cited_only_preserved": len(cited_only_preserved),
        },
    }


# ---- Multi-paper Pendulum Physics & "4th Researcher" Solver ----


def agm(a: float, b: float) -> float:
    """Gauss arithmetic-geometric mean AGM(a, b) for positive real a, b."""
    _require(a > 0.0 and b > 0.0, "AGM requires strictly positive inputs")
    while abs(a - b) > 1e-15 * max(a, b):
        a, b = 0.5 * (a + b), math.sqrt(a * b)
    return 0.5 * (a + b)


def pendulum_agm_ratio(theta0_rad: float) -> float:
    """Exact large-amplitude period ratio T(theta0) / T0 = (2/pi) * K(sin(theta0/2))
    = 1 / AGM(1, cos(theta0/2)) for 0 <= theta0 < pi."""
    _require(0.0 <= theta0_rad < math.pi, "theta0_rad must lie in [0, pi)")
    if theta0_rad == 0.0:
        return 1.0
    return 1.0 / agm(1.0, math.cos(0.5 * theta0_rad))


def pendulum_series_ratio(theta0_rad: float, terms: int = 8) -> float:
    """Exact Legendre series sum_{n=0}^{terms-1} [((2n)! / (2^{2n} (n!)^2))^2 * sin^{2n}(theta0/2)]."""
    _require(0.0 <= theta0_rad < math.pi, "theta0_rad must lie in [0, pi)")
    s2 = math.sin(0.5 * theta0_rad) ** 2
    total = 1.0
    coeff = 1.0
    power = 1.0
    for n in range(1, terms):
        coeff *= (2 * n - 1) / (2 * n)
        power *= s2
        total += (coeff * coeff) * power
    return total


def query_pendulum(
    l_top: float,
    bob_radius: float,
    theta0_deg: float,
    g: float = 9.80665,
    tol: float = 0.01,
) -> dict:
    """Executable '4th researcher' solver over knowledge/graphs/pendulum.json."""
    _require(math.isfinite(l_top) and l_top > 0.0, "l_top must be finite and > 0")
    _require(math.isfinite(bob_radius) and bob_radius >= 0.0, "bob_radius must be finite and >= 0")
    _require(math.isfinite(theta0_deg) and 0.0 < theta0_deg < 180.0, "theta0_deg must lie in (0, 180)")
    _require(math.isfinite(g) and g > 0.0, "g must be finite and > 0")
    _require(math.isfinite(tol) and tol > 0.0, "tol must be finite and > 0")

    theta0_rad = math.radians(theta0_deg)
    l_center = l_top + bob_radius
    # Divide first to keep the inertia term proportional to the length scale.
    l_eff = l_center + 0.4 * (bob_radius / l_center) * bob_radius
    # Subnormal radicands can round distinct lengths to the same period.
    # The raw length is the smallest and the effective length the largest.
    _require(math.isfinite(l_eff) and sys.float_info.min <= l_top / g
             and math.isfinite(l_eff / g), "period inputs outside normal floating-point range")

    agm_ratio = pendulum_agm_ratio(theta0_rad)
    series_ratio = pendulum_series_ratio(theta0_rad, terms=12)
    sphere_ratio = math.sqrt(l_eff / l_center)

    t_raw_l_top = 2.0 * math.pi * math.sqrt(l_top / g)
    t_small_center = 2.0 * math.pi * math.sqrt(l_center / g)
    t_agm_point = t_small_center * agm_ratio
    t_sphere_small = 2.0 * math.pi * math.sqrt(l_eff / g)
    t_combined_exact = t_sphere_small * agm_ratio

    _require(0.0 < t_raw_l_top <= t_combined_exact < math.inf,
             "periods outside floating-point range")
    raw_adapter_err = abs(t_raw_l_top - t_small_center) / t_small_center
    small_angle_err = abs(t_small_center - t_agm_point) / t_agm_point
    finite_sphere_err = abs(t_small_center - t_sphere_small) / t_sphere_small
    point_small_vs_combined_err = abs(t_small_center - t_combined_exact) / t_combined_exact
    raw_vs_combined_err = abs(t_raw_l_top - t_combined_exact) / t_combined_exact

    adapter_applied = bob_radius > 0.0
    adapter_mandatory_for_tol = adapter_applied and (raw_adapter_err > tol)
    small_angle_ok = small_angle_err <= tol
    point_mass_ok = finite_sphere_err <= tol
    combined_small_point_ok = point_small_vs_combined_err <= tol

    graph = load_json_strict(GRAPHS_DIR / "pendulum.json")
    dropped: list[str] = []
    mandatory_adapters: list[str] = []
    recomputation_steps: list[str] = []

    if adapter_mandatory_for_tol:
        mandatory_adapters.append("pendulum.adapter.bob_top_length")
        recomputation_steps.append(
            f"Apply pendulum.adapter.bob_top_length: L_center = L_top + R = {l_center:.6f} m "
            f"(omitting R causes {raw_adapter_err * 100.0:.4f}% error > tol {tol * 100.0:.4f}%)."
        )

    if not point_mass_ok:
        dropped.append("pendulum.assumption.point_mass_bob")
        recomputation_steps.append(
            f"Replace point-mass inertia with pendulum.correction.finite_sphere "
            f"(L_eff = {l_eff:.6f} m; point-mass error {finite_sphere_err * 100.0:.4f}% > tol {tol * 100.0:.4f}%)."
        )
    if not small_angle_ok:
        dropped.append("pendulum.assumption.small_angle")
        recomputation_steps.append(
            f"Replace small-angle T0 with exact AGM elliptic factor 1/AGM(1, cos(theta0/2)) = {agm_ratio:.8f} "
            f"(small-angle error {small_angle_err * 100.0:.4f}% > tol {tol * 100.0:.4f}%)."
        )
    if small_angle_ok and point_mass_ok and not combined_small_point_ok:
        dropped.append("pendulum.formula.small_period")
        recomputation_steps.append(
            f"Individual small-angle ({small_angle_err * 100.0:.4f}%) and finite-sphere "
            f"({finite_sphere_err * 100.0:.4f}%) errors each satisfy tol {tol * 100.0:.4f}% individually "
            f"but compound to {point_small_vs_combined_err * 100.0:.4f}% > tol; drop joint formula "
            f"pendulum.formula.small_period (adopting exact AGM alone, finite-sphere L_eff alone, "
            f"or both satisfies tol)."
        )

    # Use the same dependency closure as the revise command. A zero-radius
    # point mass has no sphere geometry, independently of the error budget.
    invalidated_for_tol = revise_graph(graph, dropped)["invalidated"] if dropped else []
    excluded = set(invalidated_for_tol)
    if not adapter_applied:
        excluded.update(revise_graph(graph, ["pendulum.assumption.rigid_spherical_bob"])["invalidated"])
    valid_nodes = [node["id"] for node in graph["nodes"]
                   if node["kind"] != "bibliography_note" and node["id"] not in excluded]

    if combined_small_point_ok:
        recommended_model = "pendulum.formula.small_period (with L_center = L_top + R)"
    elif point_mass_ok and not small_angle_ok:
        recommended_model = "pendulum.formula.exact_agm (with L_center = L_top + R)"
    elif small_angle_ok and not point_mass_ok:
        recommended_model = "pendulum.correction.finite_sphere (small-angle L_eff)"
    elif small_angle_ok and point_mass_ok:
        recommended_model = (
            "pendulum.correction.finite_sphere + pendulum.formula.exact_agm "
            "(combined L_eff & AGM; or either AGM alone or finite-sphere L_eff alone within tol)"
        )
    else:
        recommended_model = "pendulum.correction.finite_sphere (combined L_eff & AGM)"

    return {
        "inputs": {
            "l_top_m": l_top,
            "bob_radius_m": bob_radius,
            "theta0_deg": theta0_deg,
            "theta0_rad": theta0_rad,
            "g_m_s2": g,
            "rel_tol": tol,
        },
        "lengths_m": {
            "l_top": l_top,
            "l_center": l_center,
            "l_eff": l_eff,
            "r_over_l_center": bob_radius / l_center,
            "l_eff_over_l_center": l_eff / l_center,
        },
        "periods_s": {
            "t_raw_l_top_small_angle": t_raw_l_top,
            "t_small_angle_l_center": t_small_center,
            "t_exact_agm_point": t_agm_point,
            "t_finite_sphere_small_angle": t_sphere_small,
            "t_combined_exact_sphere_agm": t_combined_exact,
        },
        "ratios": {
            "agm_ratio": agm_ratio,
            "legendre_12term_ratio": series_ratio,
            "agm_vs_series_abs_diff": abs(agm_ratio - series_ratio),
            "finite_sphere_period_ratio": sphere_ratio,
        },
        "relative_errors": {
            "raw_l_top_omission_vs_t0": raw_adapter_err,
            "small_angle_vs_agm": small_angle_err,
            "finite_sphere_vs_point": finite_sphere_err,
            "small_angle_point_vs_combined": point_small_vs_combined_err,
            "raw_l_top_vs_combined": raw_vs_combined_err,
        },
        "decisions": {
            "adapter_applied": adapter_applied,
            "adapter_mandatory_for_tol": adapter_mandatory_for_tol,
            "small_angle_within_tol": small_angle_ok,
            "point_mass_within_tol": point_mass_ok,
            "combined_small_point_within_tol": combined_small_point_ok,
            "recommended_model": recommended_model,
        },
        "mandatory_adapters": mandatory_adapters,
        "valid_nodes": sorted(set(valid_nodes)),
        "invalidated_for_tol": sorted(set(invalidated_for_tol)),
        "recomputation_steps": recomputation_steps,
        "unmodeled_residuals_note": (
            "Assumes a rigid support at large amplitudes. A flexible string can go slack. "
            "Vacuum rigid-sphere model excludes air buoyancy (~0.5*rho_air/rho_bob), "
            "hydrodynamic added mass, aerodynamic drag, finite wire mass/stretch, "
            "and pivot compliance (Nelson & Olsson 1986 Table I)."
        ),
    }


# ---- Optimal Next-Experiment Designer (`discriminate`) ----


def _cooling_iron_rk4(t0_k: float, ta_k: float, h: float, total_s: float, steps: int = 4000) -> float:
    """Integrate dT/dt = -(1/(rho*c*V_over_A)) * [h*(T-Ta) + eps*sigma*(T^4-Ta^4)] with RK4."""
    eps = 0.8
    sigma = 5.67e-8
    mc_over_a = 7870.0 * 450.0 * 0.005  # 1 cm iron slab from three-sample-radiation.json
    dt = total_s / steps
    t_val = t0_k

    def rate(temp: float) -> float:
        return -(h * (temp - ta_k) + eps * sigma * (temp ** 4 - ta_k ** 4)) / mc_over_a

    for _ in range(steps):
        k1 = rate(t_val)
        k2 = rate(t_val + 0.5 * dt * k1)
        k3 = rate(t_val + 0.5 * dt * k2)
        k4 = rate(t_val + dt * k3)
        t_val += (dt / 6.0) * (k1 + 2.0 * k2 + 2.0 * k3 + k4)
    return t_val


def discriminate_models(pair_id: str) -> dict:
    """Return a grid optimum and uncertainty budgets for the contrast."""
    result = _search_grid(pair_id)
    result["min_precision_for_falsification"]["scope"] = (
        "Standard uncertainty of the full contrast, including propagated input errors. "
        "Individual reading precision depends on the measurement model."
    )
    return result


def _search_grid(pair_id: str) -> dict:
    """Find the best separation on the indicated discrete search grid."""
    _require(
        pair_id in DISCRIMINATE_PAIRS,
        f"Unknown model pair {pair_id!r}. Valid pairs: {', '.join(DISCRIMINATE_PAIRS)}",
    )

    if pair_id == "pendulum_small_vs_exact":
        l_center = 1.0
        g = 9.80665
        t0 = 2.0 * math.pi * math.sqrt(l_center / g)
        best = None
        for deg_x2 in range(10, 121):  # 5.0 deg to 60.0 deg in 0.5 deg steps
            deg = 0.5 * deg_x2
            t_ex = t0 * pendulum_agm_ratio(math.radians(deg))
            sep = abs(t_ex - t0)
            if best is None or sep > best["abs_separation"]:
                best = {
                    "theta0_deg": deg,
                    "model_a_small_angle_s": t0,
                    "model_b_exact_agm_s": t_ex,
                    "abs_separation": sep,
                    "rel_separation": sep / t_ex,
                }
        _require(best is not None, "Sweep failed")
        sep = best["abs_separation"]  # type: ignore[index]
        return {
            "pair_id": pair_id,
            "model_a": "pendulum.formula.small_period (T0 = 2*pi*sqrt(L/g))",
            "model_b": "pendulum.formula.exact_agm (T0 / AGM(1, cos(theta0/2)))",
            "search_bounds": {"theta0_deg": [5.0, 60.0], "step_deg": 0.5, "l_center_m": l_center, "g_m_s2": g},
            "observable": "single-oscillation period T (s)",
            "optimal_setting": {
                "theta0_deg": best["theta0_deg"],  # type: ignore[index]
                "l_center_m": l_center,
                "g_m_s2": g,
            },
            "predictions": {
                "model_a": best["model_a_small_angle_s"],  # type: ignore[index]
                "model_b": best["model_b_exact_agm_s"],  # type: ignore[index]
            },
            "max_abs_separation": sep,
            "rel_separation": best["rel_separation"],  # type: ignore[index]
            "min_precision_for_falsification": {
                "sigma_3_max_abs_uncertainty": sep / 3.0,
                "sigma_5_max_abs_uncertainty": sep / 5.0,
                "sigma_3_max_rel_uncertainty": best["rel_separation"] / 3.0,  # type: ignore[index]
                "sigma_5_max_rel_uncertainty": best["rel_separation"] / 5.0,  # type: ignore[index]
                "unit": "s",
            },
            "physical_mechanism": (
                "T_AGM(theta0)/T0 is strictly increasing on [0, pi), so maximizing release "
                "angle theta0 within the experimental ceiling maximizes |Delta T|."
            ),
        }

    if pair_id == "pendulum_point_vs_sphere":
        l_center = 0.20
        g = 9.80665
        t_point = 2.0 * math.pi * math.sqrt(l_center / g)
        best = None
        for pct in range(1, 26):  # R / L_center in [0.01, 0.25]
            ratio = pct / 100.0
            radius = ratio * l_center
            l_top = l_center * (100 - pct) / 100.0
            l_eff = l_center * (1.0 + 0.4 * ratio * ratio)
            t_sphere = 2.0 * math.pi * math.sqrt(l_eff / g)
            sep = abs(t_sphere - t_point)
            if best is None or sep > best["abs_separation"]:
                best = {
                    "r_over_l_center": ratio,
                    "bob_radius_m": radius,
                    "l_top_m": l_top,
                    "l_eff_m": l_eff,
                    "t_point_s": t_point,
                    "t_sphere_s": t_sphere,
                    "abs_separation": sep,
                    "rel_separation": sep / t_sphere,
                }
        _require(best is not None, "Sweep failed")
        sep = best["abs_separation"]  # type: ignore[index]
        return {
            "pair_id": pair_id,
            "model_a": "pendulum.formula.small_period (point-mass L_center)",
            "model_b": "pendulum.correction.finite_sphere (L_eff = L_center + 2*R^2/(5*L_center))",
            "search_bounds": {"r_over_l_center": [0.01, 0.25], "ratio_step": 0.01, "l_center_m": l_center, "theta0_deg": "small (<= 2 deg)"},
            "observable": "small-angle oscillation period T (s)",
            "optimal_setting": {
                "l_center_m": l_center,
                "bob_radius_m": best["bob_radius_m"],  # type: ignore[index]
                "l_top_m": best["l_top_m"],  # type: ignore[index]
                "r_over_l_center": best["r_over_l_center"],  # type: ignore[index]
            },
            "predictions": {
                "model_a": best["t_point_s"],  # type: ignore[index]
                "model_b": best["t_sphere_s"],  # type: ignore[index]
            },
            "max_abs_separation": sep,
            "rel_separation": best["rel_separation"],  # type: ignore[index]
            "min_precision_for_falsification": {
                "sigma_3_max_abs_uncertainty": sep / 3.0,
                "sigma_5_max_abs_uncertainty": sep / 5.0,
                "sigma_3_max_rel_uncertainty": best["rel_separation"] / 3.0,  # type: ignore[index]
                "sigma_5_max_rel_uncertainty": best["rel_separation"] / 5.0,  # type: ignore[index]
                "unit": "s",
            },
            "physical_mechanism": (
                "Finite-sphere inertia scales as (2/5)*(R/L_center)^2; maximizing R/L_center "
                "at small release angle isolates rotational inertia from large-angle elliptic error, "
                "provided L_center = L_top + R is enforced."
            ),
        }

    if pair_id == "cooling_newton_vs_stefan_boltzmann":
        ta_k = 283.15  # 10 C
        h_conv = 10.0  # W/(m^2*K)
        dt_step = 200.0
        best = None
        for t0_c in range(30, 1001, 10):
            t0_k = t0_c + 273.15
            t1_k = _cooling_iron_rk4(t0_k, ta_k, h_conv, dt_step, steps=400)
            t2_k = _cooling_iron_rk4(t1_k, ta_k, h_conv, dt_step, steps=400)
            d0, d1, d2 = t0_k - ta_k, t1_k - ta_k, t2_k - ta_k
            # Newton geometric backward extrapolation from (d1, d2) predicts d0_hat = d1^2 / d2
            d0_newton_hat = (d1 * d1) / d2
            t0_newton_hat = ta_k + d0_newton_hat
            sep = abs(t0_k - t0_newton_hat)
            rad_ratio = ((t0_k * t0_k + ta_k * ta_k) * (t0_k + ta_k)) / (4.0 * ta_k ** 3)
            if best is None or sep > best["abs_separation"]:
                best = {
                    "t0_c": float(t0_c),
                    "t0_k": t0_k,
                    "t1_k": t1_k,
                    "t2_k": t2_k,
                    "t0_newton_backward_k": t0_newton_hat,
                    "abs_separation": sep,
                    "rel_separation": sep / d0,
                    "rad_enhancement_ratio": rad_ratio,
                }
        _require(best is not None, "Sweep failed")
        sep = best["abs_separation"]  # type: ignore[index]
        return {
            "pair_id": pair_id,
            "model_a": "ck.thermal.kernel.newton_cooling (constant-h geometric extrapolation d0 = d1^2/d2)",
            "model_b": "ck.thermal.kernel.stefan_boltzmann_departure (convection + eps*sigma*(T^4 - Ta^4))",
            "search_bounds": {"t0_c": [30.0, 1000.0], "step_c": 10, "ta_c": 10.0, "h_w_m2k": h_conv, "dt_s": dt_step},
            "observable": "3-sample backward geometric temperature extrapolation T0_hat (K)",
            "optimal_setting": {
                "t0_c": best["t0_c"],  # type: ignore[index]
                "t0_k": best["t0_k"],  # type: ignore[index]
                "ta_k": ta_k,
                "h_w_m2k": h_conv,
                "dt_s": dt_step,
            },
            "predictions": {
                "model_a": best["t0_newton_backward_k"],  # type: ignore[index]
                "model_b": best["t0_k"],  # type: ignore[index]
                "rad_enhancement_ratio": best["rad_enhancement_ratio"],  # type: ignore[index]
            },
            "max_abs_separation": sep,
            "rel_separation": best["rel_separation"],  # type: ignore[index]
            "min_precision_for_falsification": {
                "sigma_3_max_abs_uncertainty": sep / 3.0,
                "sigma_5_max_abs_uncertainty": sep / 5.0,
                "sigma_3_max_rel_uncertainty": best["rel_separation"] / 3.0,  # type: ignore[index]
                "sigma_5_max_rel_uncertainty": best["rel_separation"] / 5.0,  # type: ignore[index]
                "unit": "K",
            },
            "physical_mechanism": (
                "Radiative h_rad = eps*sigma*(T^2+Ta^2)(T+Ta) grows strictly monotonically with T "
                "(29.15x small-excess limit at 1000 C), causing backward geometric extrapolation "
                "to severely underestimate true high temperature."
            ),
        }

    if pair_id == "coulomb_r2_vs_r1_vs_r3":
        # Torsion balance with lever arm R_arm = 48 lignes, ball radius a = 1.0 ligne,
        # pre-twisted tau1 = 72 deg (zero_err <= 3 deg => 4.17% <= 5%), d1 = 36 deg.
        # Enforce dipole image-charge guard 4*(a/s2)^3 <= 0.01 (s2 = 2*R_arm*sin(d2/2)).
        r_arm = 48.0
        a_ball = 1.0
        d1_deg = 36.0
        tau1_deg = 72.0
        best = None
        for d2_x4 in range(20, 121):  # d2 in [5.0, 30.0] deg in 0.25 deg steps
            d2_deg = 0.25 * d2_x4
            s2 = 2.0 * r_arm * math.sin(math.radians(d2_deg) / 2.0)
            img_res = 4.0 * ((a_ball / s2) ** 3)
            if img_res > 0.01:
                continue
            rho = d1_deg / d2_deg
            tau_r1 = tau1_deg * rho
            tau_r2 = tau1_deg * (rho ** 2)
            tau_r3 = tau1_deg * (rho ** 3)
            # Worst-case relative separation of 1/r^2 from its closer rival (1/r vs 1/r^3)
            rel_sep_r1 = abs(tau_r2 - tau_r1) / tau_r2
            rel_sep_r3 = abs(tau_r3 - tau_r2) / tau_r2
            min_rel_sep = min(rel_sep_r1, rel_sep_r3)
            min_abs_sep = min(abs(tau_r2 - tau_r1), abs(tau_r3 - tau_r2))
            if best is None or min_rel_sep > best["rel_separation"]:
                best = {
                    "d1_deg": d1_deg,
                    "d2_deg": d2_deg,
                    "ratio_d1_d2": rho,
                    "chord_s2_lignes": s2,
                    "image_residual": img_res,
                    "tau_r1_deg": tau_r1,
                    "tau_r2_deg": tau_r2,
                    "tau_r3_deg": tau_r3,
                    "abs_separation": min_abs_sep,
                    "rel_separation": min_rel_sep,
                }
        _require(best is not None, "No feasible Coulomb separation satisfies 1% image guard")
        sep = best["abs_separation"]  # type: ignore[index]
        return {
            "pair_id": pair_id,
            "model_a": "Inverse-square law F ~ 1/r^2 (ck.coulomb.kernel.inv_sq)",
            "model_b": "Competing power laws F ~ 1/r and F ~ 1/r^3",
            "search_bounds": {
                "d1_deg": d1_deg,
                "d2_deg": [5.0, 30.0],
                "step_deg": 0.25,
                "tau1_pretwisted_deg": tau1_deg,
                "image_residual_cap": 0.01,
            },
            "observable": "total torsion angle tau2 = mic2 + d2 (deg)",
            "optimal_setting": {
                "d1_deg": best["d1_deg"],  # type: ignore[index]
                "d2_deg": best["d2_deg"],  # type: ignore[index]
                "ratio_d1_d2": best["ratio_d1_d2"],  # type: ignore[index]
                "tau1_pretwisted_deg": tau1_deg,
                "chord_s2_lignes": best["chord_s2_lignes"],  # type: ignore[index]
                "image_residual_fraction": best["image_residual"],  # type: ignore[index]
            },
            "predictions": {
                "inv_r1_deg": best["tau_r1_deg"],  # type: ignore[index]
                "inv_r2_deg": best["tau_r2_deg"],  # type: ignore[index]
                "inv_r3_deg": best["tau_r3_deg"],  # type: ignore[index]
            },
            "max_abs_separation": sep,
            "rel_separation": best["rel_separation"],  # type: ignore[index]
            "min_precision_for_falsification": {
                "sigma_3_max_abs_uncertainty": sep / 3.0,
                "sigma_5_max_abs_uncertainty": sep / 5.0,
                "sigma_3_max_rel_uncertainty": best["rel_separation"] / 3.0,  # type: ignore[index]
                "sigma_5_max_rel_uncertainty": best["rel_separation"] / 5.0,  # type: ignore[index]
                "unit": "deg",
            },
            "physical_mechanism": (
                "On the 0.25 degree grid, maximizing d1/d2 subject to 4*(a/s2)^3 <= 1% yields the widest "
                "power-law lever arm without dipole image-charge contamination (unlike raw 8.5 deg)."
            ),
        }

    # pair_id == "oscillator_viscous_vs_dry_friction"
    a0 = 1.0
    eta = 0.10  # 10% amplitude loss on cycle 1 (both models calibrated identically at n=0 and n=1)
    n_max = 20
    best = None
    for n in range(1, n_max + 1):
        a_visc = a0 * ((1.0 - eta) ** n)
        a_dry = max(0.0, a0 * (1.0 - n * eta))
        sep = abs(a_visc - a_dry)
        if best is None or sep > best["abs_separation"]:
            best = {
                "cycle_n": n,
                "a_viscous_m": a_visc,
                "a_dry_friction_m": a_dry,
                "abs_separation": sep,
                "rel_separation": sep / a0,
            }
    _require(best is not None, "Sweep failed")
    sep = best["abs_separation"]  # type: ignore[index]
    return {
        "pair_id": pair_id,
        "model_a": "osc.derived.constant_q_exponential_decay (A_n = A0 * (1 - eta)^n)",
        "model_b": "osc.counterexample.coulomb_dry_friction (A_n = max(0, A0 * (1 - n*eta)))",
        "search_bounds": {"cycle_n": [1, n_max], "initial_amplitude_m": a0, "first_cycle_loss_eta": eta},
        "observable": "peak oscillation amplitude A_n at cycle n (m)",
        "optimal_setting": {
            "cycle_n": best["cycle_n"],  # type: ignore[index]
            "initial_amplitude_m": a0,
            "first_cycle_loss_eta": eta,
        },
        "predictions": {
            "model_a_viscous_m": best["a_viscous_m"],  # type: ignore[index]
            "model_b_dry_friction_m": best["a_dry_friction_m"],  # type: ignore[index]
        },
        "max_abs_separation": sep,
        "rel_separation": best["rel_separation"],  # type: ignore[index]
        "min_precision_for_falsification": {
            "sigma_3_max_abs_uncertainty": sep / 3.0,
            "sigma_5_max_abs_uncertainty": sep / 5.0,
            "sigma_3_max_rel_uncertainty": best["rel_separation"] / 3.0,  # type: ignore[index]
            "sigma_5_max_rel_uncertainty": best["rel_separation"] / 5.0,  # type: ignore[index]
            "unit": "m",
        },
        "physical_mechanism": (
            "Both models match identically at n = 0 and n = 1; separation peaks strictly at "
            "the clipped linear envelope cutoff n* = ceil(1/eta) = 10 where the model "
            "halts at A_10 = 0 while viscous damping still retains (1 - eta)^10 * A0 = 0.3487 * A0."
        ),
    }


# ---- CLI ----


class _UsageArgumentParser(argparse.ArgumentParser):
    def error(self, message: str) -> None:
        self.print_usage(sys.stderr)
        self.exit(EXIT_USAGE, f"{self.prog}: error: {message}\n")


def _emit_json(payload: object) -> None:
    print(json.dumps(payload, ensure_ascii=False, indent=2, sort_keys=True))


def main(argv: list[str] | None = None) -> int:
    parser = _UsageArgumentParser(
        prog="knowledge_graph.py",
        description="Executable Multi-Paper Scientific Knowledge Graph CLI",
    )
    sub = parser.add_subparsers(dest="command", required=True)

    p_val = sub.add_parser("validate", help="Validate knowledge graph(s) against schema, DAG, and repo links")
    p_val.add_argument("--graph", action="append", help="Graph name (e.g. pendulum) or JSON path")
    p_val.add_argument("--all", action="store_true", help="Validate all graphs in knowledge/graphs/")

    p_rev = sub.add_parser("revise", help="Compute minimal invalidated vs reusable closure on node drop")
    p_rev.add_argument("--graph", required=True, help="Graph name (e.g. oscillator_rlc_transfer) or JSON path")
    p_rev.add_argument("--drop", required=True, action="append", help="Node ID to drop/revise (repeatable)")

    p_qp = sub.add_parser("query-pendulum", help="Compose pendulum models & error budgets against tolerance")
    p_qp.add_argument("--l-top", required=True, type=float, help="String length from pivot to top of bob (m)")
    p_qp.add_argument("--bob-radius", required=True, type=float, help="Spherical bob radius R (m)")
    p_qp.add_argument("--theta0-deg", required=True, type=float, help="Release angle theta0 (degrees)")
    p_qp.add_argument("--g", default=9.80665, type=float, help="Gravitational acceleration (m/s^2)")
    p_qp.add_argument("--tol", default=0.01, type=float, help="Relative period tolerance (e.g. 0.01 for 1 percent)")

    p_disc = sub.add_parser("discriminate", help="Compare competing models on a finite grid")
    p_disc.add_argument("--pair", help="Competing model pair id")
    p_disc.add_argument("--list-pairs", action="store_true", help="List available competing model pair ids")

    args = parser.parse_args(argv)

    try:
        if args.command == "validate":
            if args.all and args.graph:
                parser.error("Use either --all or --graph, not both")
            if args.graph:
                paths = [resolve_graph_path(g) for g in args.graph]
            else:
                paths = sorted(GRAPHS_DIR.glob("*.json"))
                _require(len(paths) >= 1, f"No graphs found in {GRAPHS_DIR}")
            results = []
            for p in paths:
                results.append(validate_graph_data(load_json_strict(p), repo_root=REPO_ROOT))
            _emit_json({"schema": str(SCHEMA_PATH.relative_to(REPO_ROOT)), "graphs": results})
            return 0

        if args.command == "revise":
            gpath = resolve_graph_path(args.graph)
            res = revise_graph(load_json_strict(gpath), args.drop, repo_root=REPO_ROOT)
            _emit_json(res)
            return 0

        if args.command == "query-pendulum":
            res = query_pendulum(
                l_top=args.l_top,
                bob_radius=args.bob_radius,
                theta0_deg=args.theta0_deg,
                g=args.g,
                tol=args.tol,
            )
            _emit_json(res)
            return 0

        if args.command == "discriminate":
            if args.list_pairs:
                if args.pair:
                    parser.error("Use either --list-pairs or --pair, not both")
                _emit_json({"pairs": list(DISCRIMINATE_PAIRS)})
                return 0
            if not args.pair:
                parser.error("Provide --pair <id> or --list-pairs")
            _emit_json(discriminate_models(args.pair))
            return 0

    except (FileNotFoundError, GraphValidationError, json.JSONDecodeError, ValueError) as exc:
        print(f"knowledge_graph error: {exc}", file=sys.stderr)
        return 1

    return 0


if __name__ == "__main__":
    sys.exit(main())
