"""Find the lowest shared ancestors in one local tree or two explicitly linked trees."""
import argparse
import csv
import sys
from collections import deque
from graphlib import CycleError, TopologicalSorter

from research import local_path, private_file, read_csv

REQUIRED = ("child_id", "child_name", "parent_id", "parent_name")
STEP = REQUIRED + ("verification_status", "evidence_ids")
PAIR = ("left_id", "right_id")
SUMMARY = ("left_id", "left_name", "right_id", "right_name", "left_distance", "right_distance")
COMPARISON_FIELDS = SUMMARY + ("side", "step") + STEP


def _tree(rows, statuses=None):
    names, parents = {}, {}
    for row in rows:
        edge = {k: (row.get(k) or "").strip() for k in STEP}
        if not all(edge[k] for k in REQUIRED):
            raise ValueError("Each child and parent needs a stable ID and name.")
        for role in ("child", "parent"):
            key, name = edge[role + "_id"], edge[role + "_name"]
            if names.setdefault(key, name) != name:
                raise ValueError("Inconsistent names for one person ID within a tree.")
            parents.setdefault(key, {})
        links = parents[edge["child_id"]]
        if edge["parent_id"] in links:
            raise ValueError("Duplicate child-parent link. Combine its evidence in one row.")
        links[edge["parent_id"]] = edge
    if statuses is not None:
        if isinstance(statuses, str) or not statuses or any(not s.strip() for s in statuses):
            raise ValueError("Supply one or more nonblank verification statuses.")
        allowed = {s.strip() for s in statuses}
        # Keep isolated IDs for crosswalk validation and zero-length paths.
        for key, links in parents.items():
            parents[key] = {p: r for p, r in links.items() if r["verification_status"] in allowed}
    return names, parents


def _upward(parents, start):
    if start not in parents:
        raise ValueError("Starting ID missing from its tree.")
    previous = {start: None}
    queue = deque([start])
    while queue:
        for parent, edge in parents[queue.popleft()].items():
            if parent not in previous:
                previous[parent] = edge
                queue.append(parent)
    return previous


def _path(previous, key):
    steps = []
    while previous[key]:
        steps.append(previous[key])
        key = steps[-1]["child_id"]
    return steps[::-1]


def ancestor_order(graph):
    try:
        return list(TopologicalSorter(graph).static_order())
    except CycleError:
        raise ValueError("Parent links or reviewed pairs create a cycle.") from None


def trace_ancestry(rows, person_id, ancestor_id, *, statuses=None):
    """Count all paths and return each link on them once, in child-first order."""
    names, parents = _tree(rows, statuses)
    if ancestor_id not in names:
        raise ValueError("Ancestor ID missing from its tree.")
    reachable = _upward(parents, person_id)
    # Count routes without expanding a repeated branch into every possible path.
    counts = {}
    for key in ancestor_order(parents):
        counts[key] = 1 if key == ancestor_id else sum(counts[p] for p in parents[key])
    links = [edge for child in reachable if child != ancestor_id
             for parent, edge in parents[child].items() if counts[parent]]
    return counts[person_id], links


def compare(left_rows, left_id, right_rows, right_id, pairs=None, *, statuses=None, stop_at=None):
    """Use the same list twice for one tree. Stop IDs remain matchable in a single tree."""
    left, lp = _tree(left_rows, statuses)
    if stop_at is not None:
        if pairs is not None or left_rows is not right_rows:
            raise ValueError("Stop IDs apply only to comparisons within one tree.")
        if not stop_at or isinstance(stop_at, str) or any(key not in lp for key in stop_at):
            raise ValueError("Supply one or more existing person IDs as stop points.")
        ancestor_order(lp)  # A cut must not conceal a cycle in the selected links.
        for key in stop_at:
            lp[key] = {}
    graph = {key: set(links) for key, links in lp.items()}
    if pairs is None:
        if left_rows is not right_rows:
            raise ValueError("Supply reviewed ID pairs for separate trees.")
        right, rp = left, lp
        matches = {key: key for key in left}
    else:
        right, rp = _tree(right_rows, statuses)
        matches = {}
        mapped = {}
        for pair in pairs:
            a, b = pair.get("left_id"), pair.get("right_id")
            if a not in left or b not in right:
                raise ValueError("Crosswalk ID missing from its tree.")
            if a in matches or b in mapped:
                raise ValueError("Each crosswalk ID must appear only once per side.")
            matches[a], mapped[b] = b, a
        # Unmapped right-hand IDs live in a separate namespace, even for identical text.
        for key in right:
            mapped.setdefault(key, (key,))
        for key, links in rp.items():
            graph.setdefault(mapped[key], set()).update(mapped[p] for p in links)

    # Trace each side independently. Use the combined graph only to exclude older matches.
    lprev, rprev = _upward(lp, left_id), _upward(rp, right_id)
    shared = {a for a, b in matches.items() if a in lprev and b in rprev}
    older = set()
    for key in reversed(ancestor_order(graph)):
        if key in shared or key in older:
            older.update(graph[key])

    results = []
    for a in shared - older:
        b = matches[a]
        lpath, rpath = _path(lprev, a), _path(rprev, b)
        results.append(dict(left_id=a, left_name=left[a], left_distance=len(lpath), left_path=lpath,
                            right_id=b, right_name=right[b], right_distance=len(rpath), right_path=rpath))
    return sorted(results, key=lambda r: (r["left_distance"] + r["right_distance"], r["left_id"]))


def comparison_rows(results):
    """Yield CSV rows for both paths, including step zero for a starting ancestor."""
    for result in results:
        summary = [result[k] for k in SUMMARY]
        for side in ("left", "right"):
            for i, edge in enumerate(result[side + "_path"] or [{}], 1):
                yield summary + [side, i if edge else 0] + [edge.get(k, "") for k in STEP]


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("relationships")
    parser.add_argument("left_id")
    parser.add_argument("right_id")
    parser.add_argument("--other", help="Second local relationships CSV")
    parser.add_argument("--pairs", help="Reviewed left_id,right_id links between trees")
    parser.add_argument("--status", action="append", help="Keep links with this verification_status in both trees. Repeat to allow more.")
    parser.add_argument("--stop-at", action="append", metavar="ID",
                        help="Within one tree, keep this person but skip their parents. Repeat for more IDs.")
    parser.add_argument("--svg", help="Write a new private two-column SVG instead of printing CSV")
    args = parser.parse_args()
    if bool(args.other) != bool(args.pairs):
        parser.error("Use --other and --pairs together.")
    try:
        first = list(read_csv(local_path(args.relationships), REQUIRED))
        second = list(read_csv(local_path(args.other), REQUIRED)) if args.other else first
        pairs = read_csv(local_path(args.pairs), PAIR) if args.pairs else None
        results = compare(first, args.left_id, second, args.right_id, pairs, statuses=args.status,
                          stop_at=args.stop_at)
        if args.svg is not None:
            from pedigree import render_kinship
            dest = local_path(args.svg)
            if dest.suffix.lower() != ".svg":
                raise ValueError("Choose an .svg output file.")
            drawing = render_kinship(results)
            with private_file(dest) as stream:
                stream.write(drawing)
            sys.exit(0)
    except (ValueError, OSError, csv.Error) as error:
        parser.error(str(error))
    sys.stdout.reconfigure(encoding="utf-8", newline="")
    writer = csv.writer(sys.stdout, lineterminator="\n")
    writer.writerow(COMPARISON_FIELDS)
    writer.writerows(comparison_rows(results))
    if not results:
        print("No shared ancestor found in the supplied records and links.", file=sys.stderr)
