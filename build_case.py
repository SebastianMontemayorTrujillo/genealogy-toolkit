"""Build an offline pedigree, source check and optional search queue in a new directory."""
import argparse
import csv
import shutil
import subprocess

import common
import pedigree
import research


def build(relationships, ledger, root, output, *, ancestor=None, search_input=None):
    destination = research.local_path(output)
    rows = list(research.read_csv(research.local_path(relationships), common.REQUIRED))
    index = research.evidence_index(research.read_csv(research.local_path(ledger), ("id", "person", "url")))
    charts = {"tree": pedigree.render(rows, root), "close": pedigree.render(rows, root, 6)}
    _, parents = common._tree(rows)
    links = [e for child in common._upward(parents, root) for e in parents[child].values()]
    count = 0
    routes = []
    if ancestor:
        count, routes = common.trace_ancestry(rows, root, ancestor)
        if not routes:
            raise ValueError("Choose a distinct ancestor connected to this person.")
        charts["routes"] = pedigree.render(routes, root, highlights=[ancestor])

    destination.mkdir(mode=0o700)
    if search_input:
        research.run(search_input, destination / "queue.csv", ledger)
    missing = 0
    with research.private_file(destination / "checks.csv") as stream:
        writer = csv.DictWriter(stream, common.STEP + ("citation_check", "missing_ids"), lineterminator="\n")
        writer.writeheader()
        for link in links:
            ids = link["evidence_ids"].split()
            unknown = [key for key in ids if key.casefold() not in index]
            status = "uncited" if not ids else "missing" if unknown else "resolved"
            missing += status != "resolved"
            writer.writerow(dict(link, citation_check=status, missing_ids=" ".join(unknown)))
    if routes:
        with research.private_file(destination / "routes.csv") as stream:
            writer = csv.DictWriter(stream, common.STEP, lineterminator="\n")
            writer.writeheader()
            writer.writerows(routes)
    renderer = shutil.which("resvg")
    for name, svg in charts.items():
        with research.private_file(destination / (name + ".svg")) as stream:
            stream.write(svg)
    if renderer:
        for name, svg in charts.items():
            with research.private_file(destination / (name + ".png"), binary=True) as stream:
                subprocess.run([renderer, "--width", "3200", "-", "-c"], input=svg.encode(),
                               stdout=stream, check=True)
    return {"links": len(links), "citation_issues": missing, "routes": count, "png": bool(renderer)}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("relationships")
    parser.add_argument("ledger")
    parser.add_argument("root")
    parser.add_argument("output", help="New private directory outside Git")
    parser.add_argument("--ancestor", help="Also isolate every route to this ancestor")
    parser.add_argument("--search-input", help="Also plan searches from this local CSV")
    try:
        result = build(**vars(parser.parse_args()))
    except (ValueError, OSError, csv.Error, subprocess.CalledProcessError) as error:
        parser.error(str(error))
    print(f"{result['links']} links checked, {result['citation_issues']} with missing citations.")
    if result["routes"]:
        print(f"{result['routes']} routes traced.")
    print("SVG and PNG files ready." if result["png"] else "SVG files ready. Install resvg for PNGs.")
