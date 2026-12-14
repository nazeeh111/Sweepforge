# Sweepforge

**Draw a motion. Fit a one-motor mechanism. Check what happens between the frames.**

Sweepforge is a local workshop for timed-path linkage design. Edit a loop, fit a planar crank-rocker, add circular obstacles, and inspect the sweep of its bar shapes across a whole revolution and a declared dimension tolerance. Export the frozen design, conceptual flat patterns and calculations someone else can rerun.

No account, AI provider, cloud computation or runtime network dependency. Original software and synthetic examples, MIT licensed.

<picture>
  <source media="(max-width: 600px)" srcset="docs/presentation/between-frames-mobile.svg">
  <img src="docs/presentation/between-frames.svg" alt="Actual fitted linkage and an equal-scale detail of its one millimetre obstacle. All 64 sampled tool positions miss, with a 0.751 millimetre minimum sampled gap, while the native interval checker finds a collision between frames 53 and 54. The midpoint probe is a diamond; the stored interval witness is a red circle. This diagnostic excludes bars and uses zero dimension tolerance.">
</picture>

**The fitted motion can look clear in every playback frame and still collide.**
In this executed workbench case, one timed target moves by 0.2 mm. The refit stays
within 0.178 mm of all requested samples, yet the between-frame check finds the
nominal tool inside the forbidden disk. [Follow the real edit, native export and fresh replay](docs/presentation/README.md) · [Download the native calculation bundle](https://raw.githubusercontent.com/nazeeh111/Sweepforge/2067ab3d9bda0a2862ee339e703770a294b400fa/docs/presentation/ui-design.zip).


## Try it

**[Open the no-install frozen demo](https://nazeeh111.github.io/Sweepforge/)** to explore a real exported mechanism and saved collision evidence. The full fitting and interval checker run in the local workshop below.

Use Python 3.12 or later and **install the current source** for the
Studio budget control and the witness and obstacle controls in new ZIP
exports. From a checkout of this branch, run

```sh
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.lock .
sweepforge studio
```

Open **http://127.0.0.1:6381/**. Dependency installation needs a package
source or a local wheel cache. Calculations use no network. The
[historical v0.1.1 download](https://github.com/nazeeh111/Sweepforge/releases/tag/v0.1.1)
predates these controls. Use the source install above and export again
to inspect a previous design with the current viewer.

Start with **Sculpted loop**. Drag a cyan target point, then **Fit mechanism**. Add an obstacle or edit bar radius and dimension tolerance, then **Check current dimensions**. Dimension edits invalidate the previous result. Export recomputes from the frozen inputs and never accepts a client-supplied verdict.

The **Between 64 frames** example is an intentional counterexample: 64 nominal tool-point samples miss a 1 mm disk, but an interval check finds a collision between them. This diagnostic example explicitly excludes bars. The ordinary full-body mode checks six capsule-shaped bars and the tool.

A zero gap at a sampled frame means **contact**. A negative sampled gap
means overlap at that frame. Only an interval witness confirms a
collision. The Studio draws the six checked bars at their nominal
radius, including fixed AD. Dashed guide links are excluded in
**Tool only** mode. The cross identifies the tool center.

If a check uses up its work units, increase **Interval budget** and
choose **Check current dimensions** again. This leaves the geometry and
tolerances unchanged. An unresolved result at 8,000 units is still open.

### Inspect a collision without running a fit

```sh
sweepforge check examples/between-frames-design.json --out between.json
sweepforge export examples/between-frames-design.json --out between.zip
```

Open `offline.html` from the extracted ZIP. Choose **Jump to witness**,
then **Focus obstacle**. The green point marks the center of the tool.
Read its instantaneous nominal gap alongside the interval report.

In a fresh check the 64 sampled frames miss by at least **0.748815 mm**.
At **300.9375°** the nominal tool reaches the obstacle center. The
interval proof succeeds in **eight work units** even after widening the
dimension box to ±0.05 mm in Studio. An earlier search used all 8,000
units at that tolerance without deciding. The [frozen demo](https://nazeeh111.github.io/Sweepforge/)
retains the earlier witness at zero tolerance. Both phases lie in the
overlap. [See the controls and exact proof conditions](docs/method.md#finding-and-checking-an-overlap).

## What makes the check different from playback

Animation samples a motion. Sweepforge encloses entire angle intervals, retaining all admitted dimension values, and subdivides until it can establish separation, find a nominal interior collision witness, or refuse a verdict. It never turns a budget limit or touching geometry into a clear result.

| Result | Meaning |
| --- | --- |
| `clear_under_model` | Every selected shape stays outside every expanded obstacle across the entire revolution and dimension box. |
| `collision` | A nominal phase interval has a strictly interior geometric overlap. Jump to the witness in the studio. |
| `unresolved` | Tangency, tolerance overlap, invalid enclosure or the finite budget prevented a verdict. |
| `no_obstacles` | There was no clearance question to answer. |

The report binds the exact normalized request and dimensions by SHA-256. This detects changed inputs; it is not a signature. The studio displays a separate 64-frame nominal baseline, with no continuous-clearance claim.

## Take the work with you

**Export design & replay** creates a ZIP containing:

- Frozen request, dimensions and freshly computed evidence.
- A self-contained HTML playback with a phase slider. Its report is saved evidence; playback does not run the interval checker.
- SVG and DXF nominal bar patterns in millimetres, hole-center dimensions and rigid-frame assembly coordinates. Unsupported patterns are explicitly refused.
- Actual calculation source, MIT license, exact dependency lock, file digests and `verifier.py`.

Extract the bundle, install its dependencies in an isolated environment, and run `python /path/to/bundle/verifier.py` from any directory. It checks file digests and dependency versions, then recomputes the report from the bundled inputs and source. Conceptual patterns are not a validated manufacturing plan. [Fabrication limits](docs/fabrication.md) explain how the exported shapes relate to the model.

## CLI

```sh
sweepforge solve examples/sculpted-request.json --out solution.json
sweepforge check examples/sculpted-design.json --out checked.json
sweepforge export examples/sculpted-design.json --out design.zip
```

`solve` consumes a request. `check` and `export` consume `{"request": …, "design": …}`. The CLI publishes complete outputs without overwriting existing files. Choose an output directory on a filesystem that supports hard links. The [method](docs/method.md) documents the geometry, request bounds and interpretation.

## What this version covers

One planar crank-rocker topology, a fixed 80 mm ground span and the positive circle-intersection assembly branch. Ordered target points represent equal motor-phase steps. A drawn path is resampled at equal arc length, assigning a timing. Ten deterministic fitting starts can find an approximate candidate; they do not prove the best solution, uniqueness or impossibility. Fit error is measured at the target samples.

Dimension intervals cover ground, crank/coupler/rocker lengths, tool-frame coordinates and body radii. Frame rotation, phase and translation are exact conventions. Obstacles are fixed circles. Own-link contact, joint stacks, bearings, motor housing, alignment uncertainty, loads, friction, flex and physical safety are outside the model. No hardware was tested. mpmath's interval support is experimental; the method and tests state the narrower operations used.

## Verification

Tests include independent rigid-circle geometry, held-out inverse-fit positions, dimensional/angle interval containment, closest-point capsule enclosures, nominal collisions, tolerance-only uncertainty, budget/tangency refusals, strict input validation, export tampering and outside-folder replay. JavaScript geometry has independent closure controls. Hosted checks exercise Linux and macOS with fresh installed CLI runs.

See [CONTRIBUTING.md](CONTRIBUTING.md) for useful contributions and verification commands. [MIT license](LICENSE).

## Earlier workbench capture

![Actual studio: 64 tool-point samples miss the obstacle, while the interval checker finds a collision. This diagnostic checks the tool only.](docs/studio.png)

This retained capture is separate from the newly edited and fitted case above.
