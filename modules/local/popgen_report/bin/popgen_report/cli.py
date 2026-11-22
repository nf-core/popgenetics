"""popgen_report --manifest manifest.json --inputs inputs/ --outdir . --prefix <dataset>"""
import argparse

import matplotlib.pyplot as plt

from . import render
from .inputs import Manifest
from .sections import admixture, pca, populations, qc, roh, summary, treemix


def main(argv=None):
    parser = argparse.ArgumentParser(prog="popgen_report")
    parser.add_argument("--manifest", required=True)
    parser.add_argument("--inputs", required=True)
    parser.add_argument("--outdir", default=".")
    parser.add_argument("--prefix", default=None)
    args = parser.parse_args(argv)

    manifest = Manifest(args.manifest, args.inputs)
    qc_enabled = manifest.section("qc").get("enabled", True)
    sections = [qc.build(manifest), populations.build(manifest, qc_enabled)]
    # A section absent from the manifest is not part of this report (not yet reported), which
    # is different from an analysis that was switched off: that one is listed as skipped.
    for key, module in (("pca", pca), ("admixture", admixture), ("roh", roh), ("treemix", treemix)):
        if key in manifest.sections:
            sections.append(module.build(manifest))
    sections = [summary.build(manifest, sections)] + sections
    render.write(sections, manifest, args.outdir, args.prefix or manifest.dataset)
    plt.close("all")
    problems = [s for s in sections if s.state in ("missing", "failed_check")]
    for s in problems:
        print(f"WARNING: report section '{s.title}': {s.state}: {s.reason}")
    if problems and manifest.validation == "strict":
        import os
        import sys
        page = os.path.abspath(os.path.join(args.outdir, f"{args.prefix or manifest.dataset}.popgen_report.html"))
        print(f"report_validation = strict: {len(problems)} section(s) failed: "
              + "; ".join(f"{s.title} ({s.state}): {s.reason}" for s in problems)
              + f". The report was written to {page}", file=sys.stderr)
        return 1
    return 0
