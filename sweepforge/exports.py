"""Portable calculations and conceptual millimetre drawings for Sweepforge."""
from __future__ import annotations

import hashlib
import html
import io
import json
import math
from pathlib import Path
import zipfile

from .core import analyze

LOCKED_REQUIREMENTS = "numpy==2.3.5\nscipy==1.18.1\nmpmath==1.3.0\n"


def _json(value) -> bytes:
    return (json.dumps(value, sort_keys=True, indent=2, allow_nan=False) + "\n").encode()


def flat_patterns(request: dict, design: dict) -> dict:
    """Draw six separate capsule bars, matching the nominal checked body radii.

    BCP must be assembled as a rigid triangle; these are not three free joints.
    Unsupported geometry returns a refusal record without discarding evidence.
    """
    r, p, q, u, v, *_ = design["z"]
    radius = request["linkRadiusMm"]
    lengths = [("AD", design["groundMm"]), ("AB", r), ("CD", q),
               ("BC", p), ("BP", math.hypot(u, v)),
               ("CP", math.hypot(u - p, v))]
    note = ("Conceptual nominal capsule bars in millimetres. Assemble BC/BP/CP "
            "as one rigid BCP triangle, retaining the sign of v. Hole sizes are "
            "illustrative, not a bearing or fastener specification. No kerf "
            "compensation, material, load or physical safety validation.")
    if (not math.isfinite(radius) or radius <= 0 or
            any(not math.isfinite(length) or length <= 1e-9 for _, length in lengths) or
            abs(v) <= 1e-9):
        return {"metadata": {"supported": False, "units": "mm", "reason":
                "Flat patterns require a positive body radius, nonzero bars, and a noncollinear BCP triangle.",
                "limits": note}}
    # Separate pieces have exactly the checked capsule silhouettes. Do not
    # widen an end for a bearing, since that would invalidate body clearance.
    margin = max(5.0, 3 * radius)
    pitch = 2 * radius + margin
    x = margin + radius
    pieces = []
    for i, (name, length) in enumerate(lengths):
        y = margin + radius + i * pitch
        hole_radius = min(1.0, radius / 3, length / 6)
        pieces.append({"name": name, "lengthMm": length,
                       "bodyRadiusMm": radius, "holeRadiusMm": hole_radius,
                       "holeCentersMm": [[x, y], [x + length, y]],
                       "jointLabels": list(name)})
    width = max(length for _, length in lengths) + 2 * (margin + radius)
    height = 2 * (margin + radius) + (len(pieces) - 1) * pitch
    metadata = {"supported": True, "units": "mm", "pieces": pieces,
                "assembly": {"B": [0, 0], "C": [p, 0], "P": [u, v],
                             "rigidPieces": ["BC", "BP", "CP"]}, "limits": note}
    svg = [f'<svg xmlns="http://www.w3.org/2000/svg" width="{width:.12g}mm" height="{height:.12g}mm" viewBox="0 0 {width:.12g} {height:.12g}">',
           '<title>Sweepforge conceptual capsule bars, millimetres</title>',
           f'<desc>{html.escape(note)}</desc>',
           '<metadata>' + html.escape(json.dumps(metadata, sort_keys=True, allow_nan=False)) + '</metadata>']
    dxf = ["0", "SECTION", "2", "HEADER", "9", "$ACADVER", "1", "AC1015",
           "9", "$INSUNITS", "70", "4", "9", "$MEASUREMENT", "70", "1",
           "9", "$HANDSEED", "5", "100",
           "0", "ENDSEC", "0", "SECTION", "2", "TABLES", "0", "TABLE", "2", "LAYER",
           "5", "1", "100", "AcDbSymbolTable", "70", "19"]
    layers = [("0", 7)] + [(prefix + piece["name"], color) for piece in pieces
                           for prefix, color in [("CUT_OUTLINE_", 7), ("CUT_HOLES_", 7),
                                                 ("REFERENCE_CENTERLINE_", 4)]]
    for handle, (layer, color) in enumerate(layers, start=2):
        dxf.extend(["0", "LAYER", "5", f"{handle:X}", "100", "AcDbSymbolTableRecord", "100", "AcDbLayerTableRecord",
                    "2", layer, "70", "0", "62", str(color), "6", "CONTINUOUS"])
    dxf.extend(["0", "ENDTAB", "0", "ENDSEC", "0", "SECTION", "2", "ENTITIES"])
    next_handle = 32

    def entity(kind, layer, pairs):
        nonlocal next_handle
        dxf.extend(["0", kind, "5", f"{next_handle:X}", "100", "AcDbEntity", "8", layer,
                    "100", "AcDbLine" if kind == "LINE" else "AcDbCircle"])
        next_handle += 1
        for code, value in pairs:
            if kind == "ARC" and code == 50:
                dxf.extend(["100", "AcDbArc"])
            dxf.extend([str(code), f"{value:.12g}" if isinstance(value, (int, float)) else str(value)])

    for piece in pieces:
        name, length = piece["name"], piece["lengthMm"]
        (sx, sy), (ex, ey) = piece["holeCentersMm"]
        rad = piece["holeRadiusMm"]
        # Two straight sides and two semicircles are the exact capsule outline.
        path = (f"M {sx:.12g} {sy-radius:.12g} H {ex:.12g} "
                f"A {radius:.12g} {radius:.12g} 0 0 1 {ex:.12g} {sy+radius:.12g} "
                f"H {sx:.12g} A {radius:.12g} {radius:.12g} 0 0 1 {sx:.12g} {sy-radius:.12g} Z")
        svg.append(f'<g id="{name}" data-length-mm="{length:.12g}" data-body-radius-mm="{radius:.12g}">')
        svg.append(f'<path data-role="cut-outline" d="{path}" fill="none" stroke="black" stroke-width="0.1"/>')
        for label, (hx, hy) in zip(piece["jointLabels"], piece["holeCentersMm"]):
            svg.append(f'<circle data-role="cut-hole" data-joint="{label}" cx="{hx:.12g}" cy="{hy:.12g}" r="{rad:.12g}" fill="none" stroke="black" stroke-width="0.1"/>')
            # Labels and centerlines are reference only, on distinct roles/layers.
            svg.append(f'<text data-role="reference" x="{hx:.12g}" y="{hy+radius+2:.12g}" font-size="2">{label}</text>')
            entity("CIRCLE", f"CUT_HOLES_{name}", [(10, hx), (20, hy), (30, 0), (40, rad)])
        svg.append(f'<line data-role="reference-centerline" x1="{sx:.12g}" y1="{sy:.12g}" x2="{ex:.12g}" y2="{ey:.12g}" stroke="#467b91" stroke-width="0.1" stroke-dasharray="1 1"/>')
        svg.append('</g>')
        entity("LINE", f"CUT_OUTLINE_{name}", [(10, sx), (20, sy-radius), (30, 0), (11, ex), (21, sy-radius), (31, 0)])
        entity("ARC", f"CUT_OUTLINE_{name}", [(10, ex), (20, sy), (30, 0), (40, radius), (50, 270), (51, 90)])
        entity("LINE", f"CUT_OUTLINE_{name}", [(10, ex), (20, sy+radius), (30, 0), (11, sx), (21, sy+radius), (31, 0)])
        entity("ARC", f"CUT_OUTLINE_{name}", [(10, sx), (20, sy), (30, 0), (40, radius), (50, 90), (51, 270)])
        entity("LINE", f"REFERENCE_CENTERLINE_{name}", [(10, sx), (20, sy), (30, 0), (11, ex), (21, ey), (31, 0)])
    svg.append('</svg>')
    dxf.extend(["0", "ENDSEC", "0", "EOF"])
    return {"metadata": metadata, "svg": ("\n".join(svg) + "\n").encode(),
            "dxf": ("\n".join(dxf) + "\n").encode()}


def offline_html(result: dict) -> bytes:
    """Standalone playback independently derives poses from frozen dimensions.

    Playback is nominal illustration. Only Python replay recomputes bounds.
    """
    playback = (Path(__file__).parent / "assets/playback.js").read_text(encoding="utf-8")
    witness = result["report"]["witness"]
    frozen = json.dumps({"request": result["request"], "design": result["design"], "witness": witness},
                        sort_keys=True, allow_nan=False).replace("<", "\\u003c").replace(">", "\\u003e").replace("&", "\\u0026")
    report = html.escape(json.dumps(result["report"], sort_keys=True, indent=2, allow_nan=False))
    checked = ("All six capsule bars and the tool disk" if result["request"]["components"] == "all"
               else "Tool disk only; bars are drawn for context and excluded from the check")
    tools = ('<button id="witness">Jump to witness</button>'
             '<button id="focus-obstacle" aria-pressed="false">Focus obstacle</button>'
             if witness else '')
    headline = {"collision":"Nominal collision", "clear_under_model":"Clear under the declared model",
                "unresolved":"Unresolved", "no_obstacles":"No obstacles supplied"}[result["report"]["state"]]
    return f'''<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Sweepforge frozen mechanism playback</title>
<style>body{{background:#111b27;color:#eae1cb;font:16px system-ui;max-width:1100px;margin:30px auto;padding:0 20px}}canvas{{width:100%;background:#182637;border-radius:12px}}button{{background:#c7efe3;color:#102e31;border:1px solid transparent;border-radius:6px;padding:11px 16px;font:inherit;font-weight:600;cursor:pointer}}button[aria-pressed=true]{{background:#fcc779}}:focus-visible{{outline:3px solid #f5c573;outline-offset:4px}}.transport{{display:flex;align-items:center;gap:12px;flex-wrap:wrap}}input{{min-width:130px;flex:1}}output,#inspection{{font-family:ui-monospace,monospace}}#inspection{{color:#f5c573}}h1{{font-size:clamp(24px,4vw,40px)}}pre{{white-space:pre-wrap;overflow-wrap:anywhere;background:#182637;padding:20px}}.note{{color:#afd4de}}</style>
<h1>Sweepforge · {headline}</h1><p class="note">Offline nominal playback. Exported evidence below is a saved result, not a new clearance check. Recompute with the included verifier.py.</p><p>Checked scope: {checked}.</p>
<canvas id="scene" width="1100" height="580" aria-label="Frozen planar mechanism"></canvas>
<p class="transport"><button id="play">Play</button>
<input id="phase" type="range" min="0" max="360" step="any" value="0" aria-label="Crank phase in degrees">
<span id="phase-value"></span>{tools}</p>
<p id="inspection"></p><p id="playback-message">One uniformly timed revolution. Gold traces the nominal tool path.
Blue shows the requested path. Pink marks obstacles and any clearance margin. The green marker locates the tool center.
A negative nominal gap indicates overlap at the displayed phase. Playback values are illustrative.</p>
<h2>Exported report</h2><pre>{report}</pre><h2>Recompute</h2><pre>python -m pip install -r requirements.lock
python verifier.py</pre><p>Python 3.12 or later. Dependency installation requires access to a package source or a local wheel cache. Recalculation and playback use no network. SHA256SUMS.json detects changes against its included manifest; it is not an authenticity signature.</p>
<p>Only the declared planar capsule/disk geometry and tolerance model are covered. Loads, materials, joint layering, own-link contact, compliance, fabrication, and physical safety are not checked. See fabrication.json before using any drawing.</p>
<script id="frozen" type="application/json">{frozen}</script><script>{playback}</script></html>'''.encode()


_VERIFIER = r'''#!/usr/bin/env python3
"""Recompute Sweepforge evidence using the included source; no network calls."""
from pathlib import Path
import hashlib
import importlib.metadata
import json
import sys

def unique(fields):
    value = dict(fields)
    if len(value) != len(fields):
        raise SystemExit("Repeated JSON field")
    return value

def same(expected, claimed, approximate=False):
    if type(claimed) is not type(expected):
        return False
    if isinstance(expected, dict):
        return expected.keys() == claimed.keys() and all(
            same(v, claimed[k], approximate) for k, v in expected.items())
    if isinstance(expected, list):
        return len(expected) == len(claimed) and all(
            same(a, b, approximate) for a, b in zip(expected, claimed, strict=True))
    if approximate and isinstance(expected, float):
        return abs(expected - claimed) <= 1e-9
    return expected == claimed

def main():
    if sys.version_info < (3, 12):
        raise SystemExit("Python 3.12 or later is required")
    base = Path(__file__).resolve().parent
    def read(name):
        return json.loads((base / name).read_bytes(), object_pairs_hook=unique)

    manifest = read("SHA256SUMS.json")
    required = {"request.json", "design.json", "evidence.json", "fabrication.json",
                "offline.html", "verifier.py", "requirements.lock", "README.txt", "source/LICENSE"}
    required.update("source/sweepforge/" + name for name in ("__init__.py", "core.py", "exports.py"))
    if type(manifest) is not dict or not required.issubset(manifest):
        raise SystemExit("Incomplete checksum manifest")
    for name, expected in manifest.items():
        relative = Path(name)
        if relative.is_absolute() or ".." in relative.parts or "\\" in name:
            raise SystemExit("Unsafe manifest path")
        target = base / relative
        if target.is_symlink() or not target.resolve().is_relative_to(base):
            raise SystemExit("Manifest path escapes bundle")
        if not target.is_file() or hashlib.sha256(target.read_bytes()).hexdigest() != expected:
            raise SystemExit("Checksum mismatch: " + name)
    for name, version in {"numpy": "2.3.5", "scipy": "1.18.1", "mpmath": "1.3.0"}.items():
        try:
            found = importlib.metadata.version(name)
        except importlib.metadata.PackageNotFoundError:
            raise SystemExit("Missing dependency: " + name + "; install requirements.lock")
        if found != version:
            raise SystemExit("Dependency version mismatch: " + name + "=" + found + "; expected " + version)
    sys.path.insert(0, str(base / "source"))
    from sweepforge.core import analyze
    from sweepforge.exports import _bundle_files

    claimed = read("evidence.json")
    actual = analyze({"request": read("request.json"), "design": read("design.json")}, fit=False)
    print(json.dumps(actual, sort_keys=True, indent=2, allow_nan=False))
    if type(claimed) is not dict or claimed.keys() != actual.keys():
        raise SystemExit("Incomplete or unexpected evidence fields")
    # The verdict, witness and inputs must agree exactly, including numeric
    # types. Only derived, nominal floating-point values allow roundoff.
    for key, value in actual.items():
        if not same(value, claimed[key], key in ("poses", "path", "fit", "baseline")):
            raise SystemExit("Recomputed " + key + " differs from exported evidence")
    files = _bundle_files(actual)
    if manifest.keys() != files.keys():
        raise SystemExit("Generated files differ from checksum manifest")
    for name, contents in files.items():
        if name != "evidence.json" and hashlib.sha256(contents).hexdigest() != manifest[name]:
            raise SystemExit("Recomputed artifact differs: " + name)
    print("Recomputed report matches. Checked inputs, nominal evidence and generated files. "
          "Checksums do not establish authenticity.", file=sys.stderr)

if __name__ == "__main__":
    main()
'''


def _package_files() -> dict[str, bytes]:
    package = Path(__file__).resolve().parent
    license_path = package.parent / "LICENSE"
    if not license_path.is_file():
        license_path = package / "assets" / "LICENSE.txt"
    license_bytes = license_path.read_bytes()
    if b"Permission is hereby granted" not in license_bytes:
        raise ValueError("Portable bundle requires the package's MIT license")
    files = {"source/LICENSE": license_bytes}
    candidates = list(package.rglob("*.py"))
    assets = package / "assets"
    if assets.exists():
        candidates.extend(path for path in assets.rglob("*") if not path.is_dir())
    for path in sorted(set(candidates)):
        relative = path.relative_to(package)
        if any(part.startswith(".") or part == "__pycache__" for part in relative.parts):
            continue
        if path.is_symlink() or not path.resolve().is_relative_to(package):
            raise ValueError("Portable bundle does not include symlinks or external sources")
        files["source/sweepforge/" + relative.as_posix()] = path.read_bytes()
    if "source/sweepforge/core.py" not in files:
        raise ValueError("Portable bundle requires its actual calculation source")
    return files


def _bundle_files(result: dict) -> dict[str, bytes]:
    # Deep-freeze plain JSON before deriving any exported views.
    result = json.loads(_json(result))
    drawings = flat_patterns(result["request"], result["design"])
    files = _package_files()
    files.update({"request.json": _json(result["request"]), "design.json": _json(result["design"]),
                  "evidence.json": _json(result), "fabrication.json": _json(drawings["metadata"]),
                  "offline.html": offline_html(result), "verifier.py": _VERIFIER.encode(),
                  "requirements.lock": LOCKED_REQUIREMENTS.encode(),
                  "README.txt": ("Sweepforge frozen calculation bundle\n\n"
                      "Python 3.12+. Install exact requirements.lock, then run python verifier.py.\n"
                      "The verifier imports included source/sweepforge, not your original workspace.\n"
                      "Offline.html independently calculates nominal playback from frozen dimensions.\n"
                      "Evidence is recomputed when exporting. Review fabrication.json for drawing status.\n"
                      "Patterns are conceptual mm outlines, not validated hardware or a cutting prescription.\n"
                      "SHA256SUMS.json is an integrity manifest, not proof of authenticity.\n"
                      "Source code is original MIT-licensed software; see source/LICENSE.\n").encode()})
    if drawings["metadata"]["supported"]:
        files["flat-patterns.svg"] = drawings["svg"]
        files["flat-patterns.dxf"] = drawings["dxf"]
    else:
        files["fabrication.txt"] = ("Drawing refused: " + drawings["metadata"]["reason"] +
                                    "\n" + drawings["metadata"]["limits"] + "\n").encode()
    return files


def build_bundle(payload: dict) -> bytes:
    """Freeze inputs and freshly recomputed evidence into a portable ZIP.

    Client reports, paths and poses are intentionally excluded from the input.
    """
    if not isinstance(payload, dict) or "request" not in payload or "design" not in payload:
        raise ValueError("Export requires request and design")
    result = analyze({"request": payload["request"], "design": payload["design"]}, fit=False)
    files = _bundle_files(result)
    files["SHA256SUMS.json"] = _json({name: hashlib.sha256(data).hexdigest() for name, data in sorted(files.items())})
    output = io.BytesIO()
    with zipfile.ZipFile(output, "w", compression=zipfile.ZIP_DEFLATED) as archive:
        for name, data in sorted(files.items()):
            item = zipfile.ZipInfo(name, date_time=(1980, 1, 1, 0, 0, 0))
            item.external_attr = 0o100644 << 16
            item.compress_type = zipfile.ZIP_DEFLATED
            archive.writestr(item, data)
    return output.getvalue()
