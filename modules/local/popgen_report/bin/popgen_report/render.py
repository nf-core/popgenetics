"""HTML page (self-contained: figures embedded, no external files) and report_data.json."""
import base64
import html
import io
import json
import math
import os

PALETTE_CSS = """
:root { --surface:#fcfcfb; --page:#f9f9f7; --ink:#0b0b0b; --ink2:#52514e; --muted:#898781;
        --rule:#e1e0d9; --accent:#2a78d6; --ok:#006300; --warnbg:#fff4d6; --errbg:#fbebeb; --err:#a32020; }
* { box-sizing:border-box; }
body { margin:0; background:var(--page); color:var(--ink);
       font:15px/1.55 system-ui,-apple-system,"Segoe UI",sans-serif; }
header { background:var(--surface); border-bottom:1px solid var(--rule); padding:28px 0 18px; }
.wrap { max-width:1120px; margin:0 auto; padding:0 24px; }
h1 { font-size:26px; margin:0 0 4px; letter-spacing:-0.01em; }
.meta { color:var(--ink2); font-size:13px; }
nav { margin-top:14px; display:flex; flex-wrap:wrap; gap:6px; }
nav a { font-size:13px; color:var(--ink); text-decoration:none; padding:4px 10px; border:1px solid var(--rule);
        border-radius:999px; background:var(--page); display:inline-flex; gap:6px; align-items:center; }
nav a:hover { border-color:var(--accent); }
.dot { width:8px; height:8px; border-radius:50%; display:inline-block; }
.dot.ran { background:var(--ok); } .dot.skipped { background:var(--muted); }
.dot.missing, .dot.failed_check { background:var(--err); }
section { background:var(--surface); border:1px solid var(--rule); border-radius:10px; margin:22px 0; padding:22px 26px; }
h2 { font-size:19px; margin:0 0 10px; display:flex; align-items:center; gap:10px; }
h3 { font-size:14px; margin:22px 0 8px; color:var(--ink2); text-transform:uppercase; letter-spacing:0.04em; }
.badge { font-size:11px; font-weight:600; padding:2px 9px; border-radius:999px; letter-spacing:0.02em; }
.badge.ran { background:#e5f4e4; color:var(--ok); } .badge.skipped { background:#f0efec; color:var(--ink2); }
.badge.missing, .badge.failed_check { background:var(--errbg); color:var(--err); }
.notice { border-radius:8px; padding:10px 14px; margin:10px 0; font-size:14px; }
.notice.skipped { background:#f0efec; color:var(--ink2); }
.notice.missing, .notice.failed_check { background:var(--errbg); color:var(--err); }
.warn { background:var(--warnbg); border-radius:8px; padding:8px 14px; margin:10px 0; font-size:14px; }
.warn ul { margin:4px 0; padding-left:18px; }
figure { margin:18px 0; }
figure img { max-width:100%; height:auto; border:1px solid var(--rule); border-radius:6px; background:var(--surface); }
figcaption { color:var(--ink2); font-size:13px; margin-top:6px; max-width:900px; }
table { border-collapse:collapse; font-size:13px; margin:6px 0 14px; width:100%; }
th, td { text-align:left; padding:6px 10px; border-bottom:1px solid var(--rule); vertical-align:top; }
th { color:var(--ink2); font-weight:600; background:var(--page); }
td.num, th.num { text-align:right; font-variant-numeric:tabular-nums; }
details summary { cursor:pointer; color:var(--accent); font-size:13px; margin:6px 0; }
code { font:12px ui-monospace,SFMono-Regular,Menlo,monospace; background:var(--page); padding:1px 4px; border-radius:4px; }
footer { color:var(--muted); font-size:12px; padding:10px 0 40px; }
@media print { body { background:#fff; } section { break-inside:avoid; border:none; } nav { display:none; } }
"""

STATE_TEXT = {"ran": "Ran", "skipped": "Skipped", "missing": "Missing output", "failed_check": "Failed check"}


def figure_png(fig, dpi=150):
    buf = io.BytesIO()
    fig.savefig(buf, format="png", dpi=dpi, metadata={"Software": None})
    return buf.getvalue()


def _table(t):
    numeric = [all(_is_num(r[i]) for r in t.rows if i < len(r) and r[i] != "") and any(r[i] != "" for r in t.rows)
               for i in range(len(t.columns))]
    head = "".join(f'<th class="{"num" if numeric[i] else ""}">{html.escape(c)}</th>' for i, c in enumerate(t.columns))
    body = "".join("<tr>" + "".join(f'<td class="{"num" if numeric[i] else ""}">{html.escape(str(v))}</td>'
                                    for i, v in enumerate(r)) + "</tr>" for r in t.rows)
    out = f"<table><thead><tr>{head}</tr></thead><tbody>{body}</tbody></table>"
    if len(t.rows) > 15:
        out = f"<details><summary>{html.escape(t.title)} ({len(t.rows)} rows)</summary>{out}</details>"
    else:
        out = f"<h3>{html.escape(t.title)}</h3>{out}"
    if t.note:
        out += f'<p class="meta">{html.escape(t.note)}</p>'
    return out


def _is_num(v):
    try:
        float(str(v).replace(",", "").replace("%", ""))
        return True
    except ValueError:
        return False


def write(sections, manifest, outdir, prefix):
    figdir = os.path.join(outdir, "figures")
    os.makedirs(figdir, exist_ok=True)
    parts = []
    for s in sections:
        body = [f'<section id="{s.key}"><h2>{html.escape(s.title)} '
                f'<span class="badge {s.state}">{STATE_TEXT[s.state]}</span></h2>']
        if s.state != "ran" and s.reason:
            body.append(f'<div class="notice {s.state}">{html.escape(s.reason)}</div>')
        for alert in s.alerts:
            body.append(f'<div class="notice failed_check"><strong>Attention:</strong> {html.escape(alert)}</div>')
        body += [f"<p>{html.escape(p)}</p>" for p in s.paragraphs]
        if s.warnings and s.key != "summary":
            body.append('<div class="warn"><strong>Warnings</strong><ul>'
                        + "".join(f"<li>{html.escape(w)}</li>" for w in s.warnings) + "</ul></div>")
        for f in s.figures:
            png = figure_png(f.figure)
            name = f"{prefix}.{f.name}.png"
            with open(os.path.join(figdir, name), "wb") as handle:
                handle.write(png)
            data = base64.b64encode(png).decode("ascii")
            body.append(f'<figure><img alt="{html.escape(f.caption)}" src="data:image/png;base64,{data}"/>'
                        f"<figcaption>{html.escape(f.caption)}</figcaption></figure>")
        body += [_table(t) for t in s.tables]
        if s.sources:
            src = ", ".join(f"<code>{html.escape(v)}</code>" for v in s.sources.values() if v)
            if src:
                body.append(f'<p class="meta">From: {src}</p>')
        body.append("</section>")
        parts.append("".join(body))

    pipe = manifest.pipeline
    nav = "".join(f'<a href="#{s.key}"><span class="dot {s.state}"></span>{html.escape(s.title)}</a>' for s in sections)
    title = f"{manifest.dataset}: population genetics report"
    page = (
        "<!doctype html><html lang=\"en\"><head><meta charset=\"utf-8\">"
        "<meta name=\"viewport\" content=\"width=device-width, initial-scale=1\">"
        f"<title>{html.escape(title)}</title><style>{PALETTE_CSS}</style></head><body>"
        f'<header><div class="wrap"><h1>{html.escape(manifest.dataset)}</h1>'
        f'<div class="meta">Population genetics report · {html.escape(str(pipe.get("name", "")))} '
        f'{html.escape(str(pipe.get("version", "")))}{_provenance(pipe)}</div>'
        f"<nav>{nav}</nav></div></header><main class=\"wrap\">{''.join(parts)}</main>"
        '<footer class="wrap">Every value in this report is read from the pipeline outputs listed under each '
        'section; the same values are in report_data.json.</footer></body></html>')
    with open(os.path.join(outdir, f"{prefix}.popgen_report.html"), "w") as handle:
        handle.write(page)

    data = {
        "dataset": manifest.dataset,
        "validation": manifest.validation,
        "pipeline": {k: pipe.get(k) for k in ("name", "version")},
        "sections": {s.key: s.to_json() for s in sections},
    }
    with open(os.path.join(outdir, f"{prefix}.report_data.json"), "w") as handle:
        json.dump(_json_safe(data), handle, indent=2, sort_keys=True, default=_jsonable,
                  allow_nan=False)
        handle.write("\n")


def _provenance(pipe):
    """Session ID, not run name: -resume keeps the session, so a report reused from the cache
    still names the run that produced it, and the report task is not re-run just to rename it."""
    parts = []
    if pipe.get("session_id"):
        parts.append(f"session {html.escape(str(pipe['session_id']))}")
    elif pipe.get("run_name"):
        parts.append(f"run {html.escape(str(pipe['run_name']))}")
    if pipe.get("revision"):
        parts.append(f"revision {html.escape(str(pipe['revision']))}")
    return "".join(f" · {p}" for p in parts)


def _json_safe(value):
    """Non-finite numbers become null, recursively; nothing else is changed.

    report_data.json has to be valid JSON. Python writes NaN, Infinity and -Infinity as bare
    tokens, which strict readers reject, and the pipeline parses this file with Groovy's
    JsonSlurper once the report is written, so a single non-finite value anywhere in any section
    would fail the run after the report had already been built. allow_nan=False on the dump keeps
    that from being reintroduced quietly: it raises instead of writing an invalid token.
    """
    if isinstance(value, dict):
        return {k: _json_safe(v) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [_json_safe(v) for v in value]
    if isinstance(value, float):
        return value if math.isfinite(value) else None
    try:
        import numpy as np
        if isinstance(value, np.floating):
            return float(value) if np.isfinite(value) else None
    except ImportError:
        pass
    return value


def _jsonable(value):
    try:
        import numpy as np
        if isinstance(value, np.integer):
            return int(value)
        if isinstance(value, np.floating):
            return float(value)
    except ImportError:
        pass
    raise TypeError(f"not JSON serialisable: {type(value)}")
