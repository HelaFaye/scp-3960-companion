# Blender build and acceptance report

The procedural builder and the acceptance reporter are separate scripts:

- `blender/scp_3960_builder.py` builds the character. It calls `read_factory_settings(use_empty=True)` and therefore intentionally replaces the open Blender file with an empty scene before generating anything.
- `blender/validate_scp_3960.py` runs after the builder. It measures evaluated world-space mesh bounds after modifiers, checks key armature/deformation contracts, checks the cape chain has nonzero assigned weights, and checks the chest hatch's bone parent and closed-open-closed animation.

## Run in an isolated Blender process

Do not run the builder in an existing user project. Use the pinned Blender 4.5 LTS installation and `--factory-startup` so the destructive scene reset occurs only in a disposable background process.

From the repository root:

~~~bash
OUT="/tmp/scp3960-blender-validation-$(date +%Y%m%d-%H%M%S)"
mkdir -p "$OUT"

blender --version

blender --background --factory-startup \
  --python blender/scp_3960_builder.py \
  --python blender/validate_scp_3960.py -- \
  --report-json "$OUT/report.json" \
  --save-blend "$OUT/scp-3960.blend"

printf 'Blender exit status: %s\n' "$?"
~~~

The command does not write a `.blend` or report into the repository. The reporter refuses to overwrite an existing output path unless `--force` is supplied. If any acceptance check fails, the report and `.blend` are still written to the requested output paths for diagnosis, and Blender exits nonzero.

## Reported acceptance checks

The JSON report includes the Blender version, evaluated world-space min/max/dimensions, measured height, mesh object names, armature weighting statistics, chest-hatch rotations, and individual pass/fail items. The measurement uses the evaluated dependency graph and evaluated objects so animation/modifier state is included; it creates a temporary mesh with Object.to_mesh() and releases it with Object.to_mesh_clear(). See the official Blender [Dependency Graph API](https://docs.blender.org/api/4.5/bpy.types.Depsgraph.html) and [Object API](https://docs.blender.org/api/4.5/bpy.types.Object.html).

It currently checks:

- Assembled mesh height is 0.310 m within ±0.002 m, measured from evaluated mesh geometry after modifiers.
- Metric scene units with a scale length of 1.0.
- Required humanoid and secondary-motion bones exist.
- Body and cape are parented to the expected armature, have an Armature modifier, and have nonzero vertex weights.
- Cape_01, Cape_02, and Cape_03 each have nonzero assigned cape vertex weights.
- Chest_Hatch_Door is bone-parented to the Chest bone and its local Z rotation is closed at frames 1 and 40 and open at frame 20.
- Object names do not indicate conventional wiring, cables, batteries, or power supplies.

A `PASS` is a structural acceptance result for the generated Blender scene only. It does not prove that armor deforms correctly, that the mesh is visually acceptable, that a Unity Humanoid mapping succeeds, or that an FBX imports into VRChat. Inspect the generated `.blend` in Blender: pose the limbs, inspect body/cape vertex groups and weight maps, verify hatch hinge clearance, and capture any required preview renders before FBX export.

## Scope and limitations

- The script and report are not a substitute for a human topology/deformation review.
- The reporter does not export FBX or modify a Unity project.
- Unity Humanoid mapping, Avatar Dynamics, Contact calibration, avatar Build & Test, and real-client OSC remain separate gates.
## CI execution and current evidence

The existing `.github/workflows/ci.yml` includes a dedicated `blender-acceptance` job. It runs Blender **4.5.18 LTS** headlessly on Ubuntu 24.04, downloads the official Linux archive, verifies its published SHA-256, runs the builder and reporter in a disposable `--factory-startup` process, and uploads the generated `.blend`, JSON report, and log as the `scp3960-blender-acceptance` artifact (14-day retention).

The exact current PR-head run [50225351948](https://github.com/HelaFaye/scp-3960-companion/actions/runs/50225351948) and push run [50225347237](https://github.com/HelaFaye/scp-3960-companion/actions/runs/50225347237) both passed. Blender 4.5.18 LTS (build hash `4b433dc91dcc`) completed the build and all **13 of 13** structural checks. The measured evaluated height was **0.309972763 m**, within the 0.310 m ±0.002 m target. The report includes 6,062 evaluated vertices, all required bones, assigned body/cape weights, nonzero Cape_01/02/03 cape influences, Chest-bone hatch parenting, and closed-open-closed hatch motion.

Download the [CI-generated Blender project and JSON report](https://github.com/HelaFaye/scp-3960-companion/actions/runs/50225351948/artifacts/17195031814) from the workflow artifact. The artifact is retained for 14 days.

This CI result is structural acceptance only. It does not prove visual quality, rigid-armor deformation, joint clearances, topology suitability, a valid FBX export/import, Unity Humanoid mapping, or VRChat behavior.
