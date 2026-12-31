"""Draw an offline, top-down SVG pedigree from a local relationship CSV."""
import argparse
import csv
import textwrap
from collections import defaultdict
from xml.etree import ElementTree as ET

from common import REQUIRED, _tree, ancestor_order
from research import local_path, private_file, read_csv

INK = "#193c37"
PAPER = "#faf8f2"
PALETTE = (("#f2e5ca", "#997237"), ("#e3ecd9", "#607d52"),
           ("#dfebef", "#477588"), ("#f3e1d9", "#a36453"))
RUST = "#965127"
DASH = {"record": "none", "family": "2 7", "review": "10 7"}


def _levels(parents, root, generations):
    if root not in parents:
        raise ValueError("Starting ID missing from its tree.")
    if generations is not None and generations < 1:
        raise ValueError("Count at least the starting generation.")
    if any(len(links) > 2 for links in parents.values()):
        raise ValueError("Choose at most two parents per person in a pedigree.")
    ancestor_order(parents)

    # Each occurrence remembers the exact child it connects to, even on repeated paths.
    levels = [[(root, None, "")]]
    count = 1
    while generations is None or len(levels) < generations:
        row = []
        for index, (child, _, branch) in enumerate(levels[-1]):
            for side, key in enumerate(parents[child]):
                split = str(side) if len(parents[child]) == 2 else ""
                row.append((key, index, (branch + split)[:2]))
        if not row:
            break
        count += len(row)
        if count > 4096:
            raise ValueError("More than 4096 positions. Reduce --generations or choose a closer root.")
        levels.append(row)
    return levels


def _quality(status):
    if status in ("documented_parents", "documented_via_child_baptism", "documented", "verified"):
        return "record"
    if status in ("family_confirmed", "family_reported"):
        return "family"
    return "review"


def _label(group, label, width, color):
    # shortcut: allow extra room for variable-width serif fonts. Recheck unusual scripts in print.
    size = min(29, width / 9)
    words = label.split()
    while size >= 10:
        limit = int((width - 20) / (size * 0.56))
        lines = textwrap.wrap(label, limit, break_on_hyphens=False, break_long_words=False)
        if max(map(len, lines)) <= limit and len(lines) * size * 1.1 <= 90:
            break
        size -= 1
    else:
        raise ValueError("Name too long for a card. Use a shorter display name in the chart copy.")
    if len(lines) == 2:
        splits = ((" ".join(words[:n]), " ".join(words[n:])) for n in range(1, len(words)))
        lines = min(splits, key=lambda pair: max(map(len, pair)))
    for i, line in enumerate(lines):
        baseline = (i - (len(lines) - 1) / 2) * size * 1.1 + size * 0.32
        ET.SubElement(group, "text", y=f"{baseline:.1f}", fill=color,
                      **{"font-size": f"{size:.1f}", "font-family": "Georgia, Times New Roman, serif"}).text = line


def render(rows, root, generations=None, highlights=()):
    names, parents = _tree(rows)
    levels = _levels(parents, root, generations)
    aliases = defaultdict(dict)
    for level in levels:
        for key, _, _ in level:
            ids = aliases[names[key]]
            ids.setdefault(key, len(ids) + 1)
    count = sum(map(len, aliases.values()))
    selected = set(highlights)
    if selected - {key for level in levels for key, _, _ in level}:
        raise ValueError("Highlight ID missing from the displayed ancestors.")

    span = max(1060, max(map(len, levels)) * 196, len(levels) * 116)
    pitch = min(230, 146 + span // 86)
    width, height = span + 200, pitch * (len(levels) - 1) + 322
    svg = ET.Element("svg", xmlns="http://www.w3.org/2000/svg", viewBox=f"0 0 {width} {height}",
                     role="img", **{"aria-labelledby": "title desc", "text-anchor": "middle",
                                    "font-family": "Arial, sans-serif", "fill": INK})
    ET.SubElement(svg, "title", id="title").text = f"Ancestors of {names[root]}"
    ET.SubElement(svg, "desc", id="desc").text = (
        "Read from the top down. Each branch follows the same color through older generations. "
        "Dotted links come from family accounts. Dashed links need review. Shared people repeat on each path.")
    ET.SubElement(svg, "rect", width=str(width), height=str(height), fill=PAPER)
    scale = min(2.2, span / 1250)
    for y in (72, height - 108):
        ET.SubElement(svg, "line", x1="46", x2=str(width - 46), y1=str(y), y2=str(y), stroke="#c6ccbf")
    header = ET.SubElement(svg, "g", **{"font-size": f"{17*scale:.1f}", "letter-spacing": "2"})
    ET.SubElement(header, "text", x="46", y="48", **{"text-anchor": "start"}).text = "ANCESTRY"
    ET.SubElement(header, "text", x=str(width - 46), y="48", **{"text-anchor": "end"}).text = (
        f"{len(levels)} {'GENERATIONS' if len(levels) > 1 else 'GENERATION'}   /   "
        f"{count} {'PEOPLE' if count > 1 else 'PERSON'}")
    edges = ET.SubElement(svg, "g", fill="none", **{"stroke-width": "2.6", "stroke-linecap": "round"})
    cards = ET.SubElement(svg, "g")
    previous = []
    for depth, level in enumerate(levels):
        y = 145 + pitch * depth
        ET.SubElement(cards, "text", x="55", y=str(y + 7), fill="#64716a",
                      **{"font-size": "22"}).text = f"{depth + 1:02}"
        size = len(level)
        gap = min(span / size, 480 if depth < 3 else 340)
        card = int(gap) - 18
        vertical = size == 1 or (size == len(previous) and
                                 all(child == i for i, (_, child, _) in enumerate(level)))
        centers = []
        for i, (key, child, branch) in enumerate(level):
            # Distribute spare space in order. The minimum gap prevents overlaps on dense rows.
            fraction = (i + 0.5) / size
            if depth > 2 and len(previous) > 1:
                fraction = 0.7 * ((previous[child] - 100) / span) + 0.3 * fraction
            x = round(100 + gap * (i + 0.5) + (span - gap * size) * fraction)
            if depth and vertical:
                x = max(100 + card // 2, min(previous[child], width - 100 - card // 2))
            centers.append(x)
            fill, border = PALETTE[int(branch.ljust(2, "0"), 2)]
            quality, detail = "root", ""
            if depth:
                child_id = levels[depth - 1][child][0]
                edge = parents[child_id][key]
                quality = _quality(edge["verification_status"])
                detail = (f"\nParent of {names[child_id]} · {edge['verification_status'] or 'unclassified'}"
                          f"\n{edge['evidence_ids'] or 'No evidence IDs'}")
                start, mid = previous[child], y - pitch // 2
                ET.SubElement(edges, "path", d=f"M {start} {y-pitch+52} C {start} {mid} {x} {mid} {x} {y-52}",
                              stroke=RUST if quality == "review" else border,
                              **{"stroke-dasharray": DASH[quality]})
            group = ET.SubElement(cards, "g", transform=f"translate({x} {y})",
                                  **{"data-person": key, "class": quality})
            ET.SubElement(group, "title").text = f"{names[key]} · {key}{detail}"
            dark = key == root or key in selected
            ET.SubElement(group, "rect", x=str(-card/2), y="-52", width=str(card), height="104",
                          rx="12", fill=INK if dark else fill, stroke=RUST if quality == "review" else border,
                          **{"stroke-width": "2", "stroke-dasharray": DASH.get(quality, "none")})
            name = names[key]
            if len(aliases[name]) > 1:
                name += f" [{aliases[name][key]}]"
            _label(group, name, card, PAPER if dark else INK)
            if quality == "review":
                pos = str(card // 2 - 4)
                ET.SubElement(group, "circle", cx=pos, cy="-48", r="12", fill=RUST)
                ET.SubElement(group, "text", x=pos, y="-42", fill=PAPER, **{"font-size": "17"}).text = "?"
        previous = centers

    legend = ET.SubElement(svg, "g", transform=f"translate({width/2} {height-68}) scale({scale:.3f})",
                           **{"font-size": "18", "text-anchor": "start"})
    for x, style, label in [(-500, "record", "Documented link"), (-210, "family", "Family account"),
                            (65, "review", "Needs review")]:
        ET.SubElement(legend, "line", x1=str(x), x2=str(x + 52), y1="-5", y2="-5",
                      stroke=RUST if style == "review" else INK,
                      **{"stroke-width": "3", "stroke-dasharray": DASH[style], "stroke-linecap": "round"})
        ET.SubElement(legend, "text", x=str(x + 66)).text = label
    ET.SubElement(legend, "text", x="312").text = "●  Highlighted"
    note = "Numbers in brackets distinguish namesakes. " if len(aliases) < count else ""
    ET.SubElement(legend, "text", x="0", y="24", fill="#596b64",
                  **{"text-anchor": "middle", "font-size": "15"}).text = (
        note + "Shared ancestors repeat on each path. Every link matters when assessing a route.")
    return _xml(svg)


def _xml(svg):
    data = ET.tostring(svg, encoding="unicode")
    try:
        ET.fromstring(data)
    except ET.ParseError:
        raise ValueError("Remove invalid XML characters from chart fields.") from None
    return data


def render_kinship(matches):
    """Draw the shortest paths returned by common.compare, grouped by their child IDs."""
    if not matches:
        raise ValueError("No shared ancestor in the supplied records and links.")
    routes = defaultdict(list)
    for m in matches:
        key = tuple(tuple(r["child_id"] for r in m[side]) for side in ("left_path", "right_path"))
        routes[key].append(m)
    if sum(len(a) + len(b) + len(group) for (a, b), group in routes.items()) > 4096:
        raise ValueError("More than 4096 positions. Compare a smaller branch.")
    svg = ET.Element("svg", xmlns="http://www.w3.org/2000/svg", role="img",
                     **{"aria-labelledby": "title desc", "text-anchor": "middle",
                        "font-family": "Arial, sans-serif", "fill": INK})
    ET.SubElement(svg, "title", id="title").text = "Shared ancestors"
    ET.SubElement(svg, "desc", id="desc").text = (
        "Follow each line down from the shared ancestors. Numbers count generations. "
        "Sources and review status are attached to each line. A zero means the ancestor is a starting person.")
    back = ET.SubElement(svg, "rect", width="900", fill=PAPER)
    aliases = defaultdict(dict)
    labels = []

    def card(x, y, key, name, tip, fill, color, side):
        node = ET.SubElement(panel, "g", transform=f"translate({x} {y})", **{"data-person": key})
        ET.SubElement(node, "title").text = tip
        ET.SubElement(node, "rect", x="-184", y="-52", width="368", height="104", rx="13", fill=fill)
        ids = aliases[name]
        number = ids.setdefault((side, key), len(ids) + 1)
        labels.append((node, color, name, number))

    def line(edge, d):
        status = edge["verification_status"] or "unclassified"
        quality = _quality(status)
        link = ET.SubElement(panel, "path", d=d, fill="none", stroke=RUST if quality == "review" else INK,
                             **{"class": quality, "stroke-dasharray": DASH[quality],
                                "stroke-width": "4", "stroke-linecap": "round"})
        ET.SubElement(link, "title").text = (f"{edge['child_name']} → {edge['parent_name']} · {status}\n"
                                             f"{edge['evidence_ids'] or 'No evidence IDs'}")

    y = 0
    for num, ((left, right), group) in enumerate(routes.items(), 1):
        panel = ET.SubElement(svg, "g", **{"data-route": str(num)})
        header = ET.SubElement(panel, "g", **{"font-size": "20", "letter-spacing": "2"})
        ET.SubElement(header, "text", x="450", y=str(y+49)).text = (
            "SHARED ANCESTOR" + ("S" if len(group) > 1 else ""))
        ET.SubElement(header, "text", x="84", y=str(y+49)).text = f"{num:02} / {len(routes):02}"
        ET.SubElement(header, "text", x="809", y=str(y+49)).text = f"{len(left)} + {len(right)}"
        top = y + 140
        for i, m in enumerate(group):
            tip = f"{m['left_name']} · {m['left_id']}\n{m['right_name']} · {m['right_id']}"
            name = " / ".join(dict.fromkeys((m["left_name"], m["right_name"])))
            card(450, top + i * 120, m["left_id"], name, tip, INK, PAPER, "shared")
        y = top + len(group)*120 + 54
        for side, x, sign, fill in (("left_path", 225, -1, PALETTE[1][0]),
                                    ("right_path", 675, 1, PALETTE[2][0])):
            path = group[0][side]
            if not path:
                continue
            for i, m in enumerate(group):
                start = 450 + sign*184
                bend = x + sign*round(119 - 114*(i+1)/len(group))
                line(m[side][-1], f"M {start} {top+i*120} H {bend} V {y-52}")
            for i, step in enumerate(reversed(path)):
                cy = y + i*165
                if i:
                    line(step, f"M {x} {cy-113} V {cy-52}")
                name, key = step["child_name"], step["child_id"]
                last = i+1 == len(path)
                card(x, cy, key, name, f"{name} · {key}", INK if last else fill, PAPER if last else INK, side)
        for i in range(max(len(left), len(right))):
            ET.SubElement(panel, "text", x="450", y=str(y+i*165+7), fill="#56665f",
                          **{"font-size": "21"}).text = f"{i+1:02}"
        y += max(len(left), len(right))*165 - 38
        ET.SubElement(panel, "line", x1="42", x2="858", y1=str(y), y2=str(y), stroke="#aab9b0")
    for node, color, name, number in labels:
        _label(node, f"{name} [{number}]" if len(aliases[name]) > 1 else name, 368, color)
    for x, kind, text in [(48, "record", "Documented"), (335, "family", "Family account"),
                          (637, "review", "Needs review")]:
        ET.SubElement(svg, "line", x1=str(x), x2=str(x+49), y1=str(y+46), y2=str(y+46),
                      stroke=RUST if kind == "review" else INK,
                      **{"stroke-width": "4", "stroke-dasharray": DASH[kind], "stroke-linecap": "round"})
        ET.SubElement(svg, "text", x=str(x+62), y=str(y+54),
                      **{"text-anchor": "start", "font-size": "22"}).text = text
    svg.set("viewBox", f"0 0 900 {y+93}")
    back.set("height", str(y+93))
    return _xml(svg)


def run(relationships, root, output, generations=None, highlights=()):
    dest = local_path(output)
    if dest.suffix.lower() != ".svg":
        raise ValueError("Choose an .svg output file.")
    data = render(read_csv(local_path(relationships), REQUIRED), root, generations, highlights)
    with private_file(dest) as stream:
        stream.write(data)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("relationships")
    parser.add_argument("root")
    parser.add_argument("output", help="New private .svg file outside Git")
    parser.add_argument("--generations", type=int, help="Include the starting person as generation 1")
    parser.add_argument("--highlight", nargs="+", default=[], help="Emphasize specific person IDs")
    args = parser.parse_args()
    try:
        run(args.relationships, args.root, args.output, args.generations, args.highlight)
    except (OSError, ValueError, csv.Error) as error:
        parser.error(str(error))
