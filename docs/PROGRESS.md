# Progress — VexRock-targeted companion

**Updated:** 2026-12-18

**Working branch:** fix/unity-importer-temporary-animator

**Platform repository reviewed:** HelaFaye/OrangePi5P-Gaming-Armbian main at 4ee7545db6b72574098cd827b14cade1de92ae5b

## Platform audit

- VexRock main is a diagnostics and Armbian build-framework foundation, not a published or hardware-qualified image.
- VexRock PR #10 contains the pinned Orange Pi 5 Plus / Ubuntu Resolute / RK35xx vendor-kernel build baseline and AMDGPU/KFD cross-build. PR #9 adds the target-scoped customization hook. Both remain open and stacked; this companion implementation does not assume either is merged.
- The Python OSC controller is a user-space service. It has no direct MI50, ROCm, HIP, Vulkan, DRM, or kernel dependency.
- Android/Waydroid and the official VRChat client on the target are independent compatibility gates.

## Implemented on this branch

- Added an exact IPv4 source allowlist to every OSC listener; loopback remains the default.
- Replaced the incorrect periodic proximity timeout model with a separate alternating ControllerHeartbeat Bool parameter. The controller stops all owned axes when the heartbeat is missing or expired.
- Contact Proximity values remain latched until their next explicit change, because avatar-parameter OSC output is change-driven.
- Hardened best-effort axis neutralization and CLI listener cleanup against individual UDP send failures.
- Added config, controller, and localhost UDP protocol tests, including sender-address rejection.
- Added native AArch64 host preflight, a per-user systemd service, an installer that preserves existing user config, and a VexRock-specific example config.
- Updated README, avatar setup, architecture, edge deployment, and PLAN to document the changed OSC semantics and platform scope.

## Validation state

- The prior main-branch CI run 50206561109 attempt 2 passed on Python 3.10, 3.11, 3.12, and 3.13; it ran 13 tests per Python version plus package install, CLI dry-run, and Blender Python syntax compilation.
- Exact-head CI run [50210600476](https://github.com/HelaFaye/scp-3960-companion/actions/runs/50210600476) passed on Python 3.10–3.13. Each matrix job ran 20 unit/protocol tests, passed package installation, both JSON config validations, CLI dry-run, Blender syntax compilation, shell syntax checks, and the VexRock preflight/deployment fixture.
- The host preflight script is read-only, but it has not yet been run on an Orange Pi.
- The installer and systemd user unit have not been exercised on Armbian. The service remains opt-in and is not automatically enabled or started.
- No real VRChat client, avatar heartbeat, Contact receiver, Waydroid network path, Blender build, Unity project, MI50 rendering, or hardware workload has been validated.

## Known limitations / next gates

1. **Contact packet loss:** the heartbeat confirms that avatar output continues, not that each Contact change packet arrived. A lost single exit/change packet may leave the prior proximity value latched while heartbeats continue. Movement must remain bounded and supervised.
2. **No world-space target tracking:** proximity receivers expose near-field contact values, not player coordinates. This is a contact-reactive follower, not a long-range world-space follower.
3. **Avatar integration:** add and test the alternating ControllerHeartbeat Bool Animator output, then calibrate the three Contact receivers to the actual 0.310 m avatar scale.
4. **VexRock host qualification:** boot a recorded Armbian image, run the host preflight, install but do not auto-start the service, validate the two OSC directions, then perform one supervised client test.
5. **GPU / AI:** MI50 rendering and any local LLM/TTS service remain separate, unimplemented workstreams. No client-count or memory-per-instance claims are established.


## Unity heartbeat + one-client OSC verification — 2026-12-18

- Added root `AGENTS.md` with project boundaries, Git workflow, validation requirements, OSC contract, safety limitations, Unity/Blender expectations, VexRock deployment rules, and licensing/provenance guidance. The uploaded conversation file was a technical handoff, not a separate AGENTS template; this is a project-specific repository instruction file rather than a verbatim template copy.
- Added `unity/Assets/Editor/SCP3960HeartbeatSetup.cs`. It adds a namespaced two-state FX heartbeat layer, local-only Avatar Parameter Driver operations, and an unsaved/unsynced Bool parameter without replacing unrelated FX layers. Requires an editable custom FX Animator Controller.
- Added `src/scp3960/probe.py` and CLI entry point `scp3960-probe`. It is listen-only, defaults to 127.0.0.1:9001, accepts exact configured sender IPv4 addresses, checks six parameter names/types, validates heartbeat transitions/freshness, and exits nonzero on incomplete or malformed output.
- Added unit tests (`tests/test_probe.py`) and actual localhost UDP integration tests (`tests/test_probe_runtime.py`) for OSC parameter type validation, heartbeat transitions, and sender-IP rejection. Added `docs/osc-verification.md` and `unity/README.md`; updated avatar setup, README, plan, architecture, and CI.
- Official VRChat docs support the state-entry Avatar Parameter Driver model and change-driven avatar OSC output. The Unity helper remains uncompiled/unrun in this environment.
- Exact PR-head CI run [50212541147](https://github.com/HelaFaye/scp-3960-companion/actions/runs/50212541147) passed on Python 3.10, 3.11, 3.12, and 3.13. Each job ran 28 tests (112 successful test executions across the matrix), including real localhost UDP listener tests, and passed package installation, both JSON configs, controller dry-run, `scp3960-probe --help`, Python compileall, Blender Python syntax, VexRock deployment fixtures, and whitespace validation.
- Still unverified: Unity Editor compilation, generated Animator inspection, Build & Test, published-avatar parameter output, live `scp3960-probe` run, Orange Pi install, and hardware/client qualification. Python/UDP CI tests validate the probe's listener behavior with synthetic packets, not an actual VRChat client.


## Unity helper hardening, template alignment, and roadmap recovery — 2026-12-18

- Reworked root AGENTS.md against the newly supplied shared engineering template. It now includes repository reconnaissance, small evidence-led changes, exact target validation, maintaining plans/progress/handoffs, CI integration rather than duplication, upstream/version review, read-only-first physical safety, careful Git workflow, and living AGENTS maintenance. ESP32- and GBA-specific sample guidance was omitted as irrelevant.
- Hardened unity/Assets/Editor/SCP3960HeartbeatSetup.cs: clock marker is parented to the Avatar Animator transform; clip binding path is calculated relative to that Animator; generated clips go in SCP3960_Generated; existing unrelated clips and conflicting non-empty marker objects are preserved and reported, rather than overwritten.
- Added the read-only **SCP-3960 → Validate Controller Heartbeat** Unity Editor command. It checks generated FX layer/state/default state, Bool parameter driver operations and Local Only flags, transition timing, Expression Parameters type/saved/sync flags, clock marker hierarchy, generated clip path, curve binding, and duration. No Unity compilation or invocation of this validator has been run here.
- Updated unity/README.md and docs/osc-verification.md with the two-menu procedure and correct Build & Test semantics: Build & Test supports OSC, but does not persist generated config files to disk; the default generated output configuration is sufficient for a local test. A published avatar uses its per-avatar local OSC config when present.
- Restored the complete multi-phase implementation roadmap in docs/PLAN.md from the intact parent revision after an earlier documentation update had accidentally replaced it with a duplicate of the progress log. The roadmap and progress record are now separate again.
- Rechecked official VRChat documentation for SDK 3.10.7 / Unity 2022.3.22f1, Avatar Parameter Driver state-entry execution and timing guidance, and OSC change-driven output / Build & Test config behavior. See the official links in docs/PLAN.md and docs/osc-verification.md.
- Still unverified: Unity C# compilation against the actual SDK 3.10.7 package, generated Animator preview, invocation of the Unity validator, avatar Build & Test, real VRChat OSC output/probe, Orange Pi installation, and physical hardware/client qualification. The current repository remains a Unity source overlay only.
- The current exact-head GitHub Actions run must be checked after these commits. Python/host CI cannot compile or qualify the Unity/VRChat layer.

## Node 24 workflow update and exact PR-head CI — 2026-12-18

- Updated the existing .github/workflows/ci.yml action pins from actions/checkout@v4 / actions/setup-python@v5 to actions/checkout@v7 / actions/setup-python@v7, after inspecting the official upstream v7.0.1 / v7.1.0 metadata and release notes. Both action definitions use Node 24.
- The change removes the previously observed Node 20 deprecation warnings without adding a duplicate workflow or changing the Python matrix or test coverage.
- Exact PR-head run [50214596045](https://github.com/HelaFaye/scp-3960-companion/actions/runs/50214596045) succeeded for Python 3.10, 3.11, 3.12, and 3.13. Each job ran 28 tests (112 total passing test executions), and passed package installation, JSON validation, controller dry-run, scp3960-probe --help, Python compileall, Blender script Python syntax, deployment fixtures, and git diff --check.
- Reviewed all four final job logs: Node 20 deprecation warnings = 0; other warnings = 0.
- Unity C# compilation, the new Validate Controller Heartbeat menu command, Animator preview, avatar Build & Test, real VRChat OSC, and Orange Pi/hardware qualification remain unverified.
- Repository visibility remains public as deliberately configured by the owner to restore availability of GitHub-hosted Actions runners. Do not treat this as an accidental exposure or change visibility without an explicit new instruction.

## Blender structural acceptance reporter — 2026-12-18

- Added `blender/validate_scp_3960.py`. It is intended to run in the same Blender process after the procedural builder and records evaluated world-space bounds after modifiers, target height tolerance, required bone presence, body/cape Armature modifiers and vertex weights, actual cape chain bone influences, Chest bone parent, and hatch rotations at frames 1/20/40.
- The reporter writes JSON and optionally a `.blend` to explicit paths; existing outputs are protected unless `--force` is passed. Failed checks return a nonzero status while preserving outputs for diagnosis.
- Added `docs/blender-validation.md` with a Blender 4.5 LTS background/factory-startup command. This is important because the builder calls `read_factory_settings(use_empty=True)` and resets the current file. Do not run the builder in an existing user project.
- Updated the root `AGENTS.md`, README, avatar setup checklist, and existing CI syntax step to include the reporter. GitHub Actions only syntax-checks the two Blender Python files; it does not execute Blender.
- The current task environment has no Blender executable, Unity Editor, C# compiler, `.blend` file, or complete VCC project. No geometry report, Unity compile, or runtime test has been produced.
- The repository is public because the owner deliberately changed it to public to restore GitHub-hosted Actions runner availability. This is a current owner-configured setting, not an unaddressed privacy defect.


## Final PR-head validation and patch-range CI correction — 2026-12-18

- Fixed the whitespace CI gate to compare the actual changed patch range. PR events now check base...head; push events check before..head. Checkout fetches full history to make those refs available. Added a shell-syntax check for scripts/check.sh.
- The first range-aware PR run correctly failed on three trailing whitespace lines in Markdown header metadata. Replaced those soft line-break spaces with explicit paragraph breaks. Re-ran a direct GitHub PR diff audit: 0 added lines have trailing whitespace.
- Exact current PR-head run [50221518560](https://github.com/HelaFaye/scp-3960-companion/actions/runs/50221518560) completed successfully on Python 3.10, 3.11, 3.12, and 3.13. Each job ran 28 tests, for 112 passing test executions total. Both Blender scripts passed syntax compilation; config validation, controller dry-run, probe CLI, Python compileall, VexRock deployment fixtures, and patch-range whitespace checks passed. All final job logs reported 0 warnings and 0 errors.
- Reviewed Blender 4.5 API documentation for evaluated object geometry and temporary mesh ownership; the reporter uses evaluated objects and clears temporary meshes. Added the official Blender API references to docs/blender-validation.md.
- The latest PR head is green and mergeable, but remains unmerged. The new Blender reporter has not been executed in Blender; no measured geometry/rig report exists yet. The Unity helper remains uncompiled and unrun in a VCC project; no avatar Build & Test or live VRChat OSC test has occurred.

## Current final PR-head rerun — 2026-12-18

- After updating the final roadmap/progress notes, exact current PR-head run [50221746209](https://github.com/HelaFaye/scp-3960-companion/actions/runs/50221746209) completed successfully on Python 3.10, 3.11, 3.12, and 3.13.
- Each job ran 28 tests. Both Blender scripts syntax-compiled, the VexRock deployment fixture passed, and the corrected patch-range whitespace check passed.
- Inspected all four job logs: Node 20 deprecation warnings = 0; other warnings = 0; errors = 0.
- A direct audit of the GitHub PR diff found zero added lines with trailing whitespace.
- This is still source/host CI. It does not execute Blender or measure the asset, compile the Unity Editor helper, run the Unity validator, Build & Test an avatar, or connect to a live VRChat client.

## Blender reporter runtime audit — 2026-12-18

- A source-level runtime audit found that `evaluated_world_bounds()` referenced Blender's `Vector` type without importing it. Python syntax compilation does not detect unresolved runtime names, so the previous CI green result did not cover this defect.
- Added the explicit `from mathutils import Vector` import. The fix is queued for exact-head CI; Blender itself is still unavailable in this environment, so the acceptance report has not yet been executed.


## Blender 4.5.18 LTS headless CI acceptance — 2026-12-18

- Integrated a dedicated `blender-acceptance` job into the existing `.github/workflows/ci.yml`. It runs on Ubuntu 24.04, downloads Blender 4.5.18 LTS, verifies the published SHA-256 before extraction, runs the builder and reporter headlessly in a factory-startup process, and uploads the generated project, JSON report, and log.
- A first CI attempt completed the Blender build and reported PASS 13/13 but failed later in the shell summary because of unescaped Markdown backticks. Corrected the summary quoting; this was a workflow-wrapper failure, not a Blender or report failure.
- Final exact PR-head run [50225351948](https://github.com/HelaFaye/scp-3960-companion/actions/runs/50225351948) and push run [50225347237](https://github.com/HelaFaye/scp-3960-companion/actions/runs/50225347237) both completed successfully on `6802f76ab65840c6aa73aeb5500962d3bad1a333`. The Python 3.10–3.13 matrix passed together with the Blender job.
- Blender version: `4.5.18 LTS`, build hash `4b433dc91dcc`. Builder completed and the structural reporter returned **PASS (13 passed, 0 failed)**.
- Evaluated world-space bounds: minimum `[-0.082597636, -0.033360000, 0.000000000] m`; maximum `[0.082597636, 0.058601357, 0.309972763] m`; dimensions `[0.165195271, 0.091961354, 0.309972763] m`. Height is within the `0.310 m ±0.002 m` acceptance tolerance. The evaluated geometry contained 6,062 vertices.
- Structural results include required humanoid/secondary bones, body (4,572 assigned vertices; 0 unweighted) and cape (180 assigned; 0 unweighted) armature structure, nonzero cape weights on `Cape_01`, `Cape_02`, and `Cape_03`, Chest-bone parenting for `Chest_Hatch_Door`, and closed/open/closed hatch rotation at frames 1/20/40.
- The successful run uploaded artifact [`scp3960-blender-acceptance`](https://github.com/HelaFaye/scp-3960-companion/actions/runs/50225351948/artifacts/17195031814) (project, JSON report, log; 14-day retention). The artifact was downloaded and its JSON independently re-read: PASS, 13/13, height 0.309972763 m.
- This closes the headless Blender 4.5 structural-execution gate only. Human visual/topology review, mechanical rigid-part pose/deformation checks, Blender 5.2 compatibility, FBX export/import, Unity C# compilation, VCC/VRChat integration, live OSC, and Orange Pi/MI50/Waydroid qualification remain open.


## Mechanical rig, FBX, visual QA, and Blender 5.2 compatibility — 2026-12-18

- Replaced blended automatic weights on the hard mechanical body components with explicit one-hot, full-weight assignments. The assembled body has 5,232 vertices; CI confirms every vertex has exactly one intended rigid-bone group and none are unweighted, blended, or non-unit.
- Reworked the arm geometry and armature into a level T-pose. Automated pose diagnostics rotate the left upper arm, right lower arm, left upper leg, right lower leg, and hood tip. All five test groups show measurable displacement while maximum sampled intra-group rigid-part distance error is approximately 4.1e-8 m.
- The cape remains a separate deforming mesh weighted across Cape_01, Cape_02, and Cape_03; the test pose produces approximately 0.02265 m of measurable vertex displacement.
- The initial object-transform hatch animation did not survive FBX export/re-import. Moved the hatch to a dedicated Chest_Hatch bone parented beneath Chest, made the door bone-parented to that hinge, and animated around its local Y axis (vertical hinge axis). The open pose is about -1.43117 rad; closed/open/closed keyframes survive FBX export and are checked after clean-process re-import.
- Visual QA exposed a face-hidden-by-hood defect and overexposed face/eye presentation. Changed the sphere into an open-front cowl, moved eye geometry forward, adjusted emission/specular values, increased cape folds, and added a head close-up/material inventory. Six CPU renders now cover front, side, three-quarter, open hatch, face close-up, and articulated pose. I inspected the actual CI images; the face is visible, the rune cavity is unobstructed with the hatch open, and the hatch swings sideways clear of the cavity.
- Added a Blender 5.2.5 LTS compatibility job. Its FBX import diagnostic now enumerates modern Action slot channelbags while preserving the legacy direct-F-curve path needed by Blender 4.5. The 5.2 implementation uses the ActionChannelbag channels API.
- Final exact-head PR run [50232843748](https://github.com/HelaFaye/scp-3960-companion/actions/runs/50232843748) and push run [50232835826](https://github.com/HelaFaye/scp-3960-companion/actions/runs/50232835826) both passed on a692f68e8ec32e693ff523026e1c780bb1e35c57. All six jobs passed: Python 3.10/3.11/3.12/3.13, Blender 4.5.18, and Blender 5.2.5.
- Blender 4.5.18 LTS build 4b433dc91dcc: structural/pose 18/18 PASS, evaluated height 0.309972763 m; FBX re-import 11/11 PASS, imported height 0.309972793 m; previews 6/6 PASS.
- Blender 5.2.5 LTS build 5f2fd03c4701: structural/pose 18/18 PASS, evaluated height 0.309972763 m; FBX re-import 11/11 PASS, imported height 0.309972793 m; previews 6/6 PASS.
- CI artifacts: [4.5.18 project/FBX/reports/previews/logs](https://github.com/HelaFaye/scp-3960-companion/actions/runs/50232835826/artifacts/17198506695) and [5.2.5 project/FBX/reports/previews/logs](https://github.com/HelaFaye/scp-3960-companion/actions/runs/50232835826/artifacts/17197628953); both have 14-day retention.
- This completes automated Blender structural/pose, FBX round-trip, and preview-render execution on both pinned LTS versions. It does not complete Phase 3: Unity FBX import/Humanoid configuration and broader mechanical topology/clearance review remain outstanding. Unity C# compilation, Avatar Dynamics/Contacts calibration, avatar Build & Test, live VRChat OSC, and physical Orange Pi/MI50/Waydroid qualification also remain unverified.


## Unity FBX/Humanoid import preparation — 2026-12-17

- Verified the current official pairing before adding Unity importer code: VRChat SDK 3.10.7 was released on 2026-12-04 and explicitly remains on Unity 2022.3; VRChat's supported Editor page specifies 2022.3.22f1 and warns that Unity 6 is unsupported. Official references: https://creators.vrchat.com/releases/release-3-10-7/ and https://creators.vrchat.com/sdk/upgrade/current-unity-version/.
- Added `unity/Assets/Editor/SCP3960UnityImport.cs`. Its prepare command applies an explicit 19-bone HumanDescription mapping to the selected FBX, uses ModelImporterAnimationType.Human / CreateFromThisModel, enables animation import, and disables Optimize Game Objects so custom bones remain addressable. It requires a confirmation dialog before replacing that FBX's Humanoid mapping.
- The importer preserves and checks `Chest_Hatch`, `Cape_01`–`Cape_03`, and `Hood_Tip` as non-humanoid transforms. The read-only validator checks generated Avatar validity, every mapped Mecanim transform, Unity's complete required-bone set, 0.310 m bounds, T-pose vertical alignment, expected mesh nodes, material-slot completeness and six source material families, and the imported Chest_Hatch rotation animation curve. It writes its report to the project Library directory rather than changing source assets.
- Updated `docs/avatar-setup.md` and `unity/README.md` with the selected-FBX prepare/validate workflow and current Unity/SDK pins. Updated AGENTS.md, PLAN.md, and README.md to preserve qualification boundaries.
- Added `tests/test_unity_import_contract.py`. The existing Python matrix will execute source-level mapping/contract checks; these verify that the C# mapping agrees with the Blender bone/material naming contract. They are **not** a C# compile or Unity execution.
- No full Unity/VCC project, Unity Editor binary, license configuration, or SDK package cache is present in this repository environment. The C# source has not been compiled or executed; no Unity Humanoid Avatar has been generated or validated yet. Phase 4 remains open until the tools are copied into an actual Unity 2022.3.22f1 / VRChat SDK 3.10.7 project and the selected FBX is imported there.


### Unity importer source-contract CI result

- Exact PR-head workflow [50235124512](https://github.com/HelaFaye/scp-3960-companion/actions/runs/50235124512) attempt 2 and push workflow [50235118395](https://github.com/HelaFaye/scp-3960-companion/actions/runs/50235118395) both completed successfully on `6c1c556b27002e52f9fdf0e89287bf211f0d231c`.
- Python 3.10, 3.11, 3.12, and 3.13 each passed the full 33-test suite. The five new `UnityImportContractTests` passed in every matrix job: exact 19-bone mapping, auxiliary-bone preservation, importer settings/confirmation, read-only validation contract, and material-name agreement with Blender.
- Blender 4.5.18 and Blender 5.2.5 each completed the procedural build, 18/18 structural/pose checks, 11/11 FBX re-import checks, and six CPU renders.
- The PR's initial attempt received HTTP 403 from the external Blender 5.2.5 archive host before the Blender process started; only that failed job was rerun. PR attempt 2 passed. The push run passed on its first attempt.
- These checks validate the Python/Blender pipeline and the Unity tool's source-level contract only. They do not compile the C# Editor script or execute Unity's ModelImporter, AvatarBuilder, Avatar Definition, or VRChat SDK. Those remain Phase 4's first real-project acceptance gate.


## Unity FBX validator CI hardening — 2026-12-17

- Review found that the read-only validator assumed an imported FBX prefab already contained an Animator component before calling `Animator.GetBoneTransform`. Unity imports the Humanoid Avatar as a model sub-asset; the Animator is a separate GameObject component. The validator must not depend on a prefab instance already having that component.
- Updated `SCP3960UnityImport.cs` to add an Animator only to the disposable model instance when absent, assign the valid imported Humanoid Avatar, enable/rebind the temporary Animator, and then query Mecanim bones. The report records whether it created the component and the transform hosting it. The existing `finally` cleanup destroys the temporary instance; no source asset or user scene is changed.
- Added a dedicated CI step for `test_unity_import_contract.py` and a regression check for the missing-Animator path, Avatar assignment, enable/rebind calls, report fields, and temporary-instance cleanup.
- This is a source-contract regression check, not a Unity Editor execution. The CI workflow does not install or license the Unity Editor. Actual ModelImporter reimport and Avatar.GetBoneTransform results remain to be verified in a version-pinned VCC project.
- API references: [Unity 2022.3 Animator.GetBoneTransform](https://docs.unity3d.com/2022.3/Documentation/ScriptReference/Animator.GetBoneTransform.html), [Unity 2022.3 Animator.Rebind](https://docs.unity.cn/Documentation/ScriptReference/Animator.Rebind.html), and [Unity Humanoid Avatar import workflow](https://docs.unity.cn/Components/ConfiguringtheAvatar.html).


## Actual Unity Editor import CI harness — 2026-12-17

- Refactored the Unity importer so the confirmed menu command and CI both call `TryPrepareFbxImport(assetPath, out error)`; the shared method performs source-bone checks, builds the explicit HumanDescription, sets Humanoid / CreateFromThisModel, preserves auxiliary transforms, and performs the actual `SaveAndReimport`. Added `ValidateFbxImportJson(assetPath)` as a non-interactive entry point to the same validator.
- Added `unity-ci-project/`, a minimal Unity 2022.3.22f1 EditMode test harness with Test Framework 1.1.33. It intentionally contains no VRChat SDK package; it compiles only the UnityEngine/UnityEditor importer utility and its test assembly.
- Added an EditMode integration test that downloads the FBX generated by the same workflow run, applies the real Humanoid importer, checks Unity's generated Avatar, required Mecanim mapping, scale, T-pose, imported materials and hatch animation via the existing report, and retains the JSON report in Library for artifact upload.
- Added a GameCI `unity-editor-import` workflow job that depends on Blender 4.5.18 acceptance and uses Unity 2022.3.22f1. The job is explicitly gated by the presence of a Unity Personal `UNITY_LICENSE` or Professional `UNITY_SERIAL` secret. With neither configured, it is skipped and must not be described as passed.
- GameCI Personal activation requires a locally generated `.ulf` and repository Actions secrets `UNITY_LICENSE`, `UNITY_EMAIL`, and `UNITY_PASSWORD`; Professional activation uses `UNITY_EMAIL`, `UNITY_PASSWORD`, and `UNITY_SERIAL`. No credential or license file is handled or included by this session. References: https://game.ci/docs/github/activation/ and https://game.ci/docs/github/test-runner/.
- Unity's 2022.3 API documents that `CreateFromThisModel` also adds an Animator component to the generated model root, so the temporary Animator fallback is defensive rather than expected for this configured import path: https://docs.unity.cn/2022.3/Documentation/ScriptReference/ModelImporterAvatarSetup.CreateFromThisModel.html.
- This harness and its CI have been added but have not yet run in Unity. It will provide the first direct Unity Editor compiler, ModelImporter, AvatarBuilder, and imported-FBX acceptance when a supported license secret is configured. The standard unlicensed Python/Blender jobs do not substitute for that run.


### Manual Unity Editor CI dispatch

- Added the `workflow_dispatch` trigger to `.github/workflows/ci.yml`. After the repository owner adds a Unity Personal `UNITY_LICENSE` secret or Professional `UNITY_SERIAL` secret (and the associated email/password secrets), they can run **Actions → CI → Run workflow** against the importer branch without creating a new commit.
- The license-check step still runs first and the Unity Editor job remains skipped when the required secret is absent. Manual dispatch does not weaken or bypass the licensing gate.


## Unity CI harness path hardening and Blender mirror fallback — 2026-12-18

- Continued PR #3 on `fix/unity-importer-temporary-animator`. Latest head: `1a79fdf4379ef421fae808c9e336f3b745b6e24a`.
- Hardened the EditMode test's fixture and report paths. The FBX existence check now resolves from `Application.dataPath`, and the JSON report is written under the Unity project's absolute `Library/SCP3960/` directory. This avoids dependence on the Unity process working directory and matches the CI artifact upload path.
- Added Python source-contract coverage for the project-root paths. Fixed an initial over-escaped regex and an assertion that assumed a one-line C# call; the final test checks the actual wrapped source expression.
- Investigated repeated HTTP 403 responses from Blender's primary download host on some GitHub-hosted runner regions. The workflow now tries the primary host first, then the Blender project's listed Clarkson mirror for both the pinned archive and its matching versioned SHA-256 file. It still verifies the downloaded archive with `sha256sum --check` before extraction; no version pin or integrity check was relaxed.
- Exact current branch-head push workflow [50244390052](https://github.com/HelaFaye/scp-3960-companion/actions/runs/50244390052) completed successfully on `1a79fdf4379ef421fae808c9e336f3b745b6e24a`. The Python 3.10–3.13 jobs each passed the full 37-test suite; the dedicated Unity source-contract test invocation passed all 9 checks.
- Blender 4.5.18 passed 18/18 structural/pose checks, 11/11 FBX re-import checks, and 6/6 CPU preview renders. Blender 5.2.5 passed the same 18/18, 11/11, and 6/6 gates. Both downloaded archives passed SHA-256 verification. The workflow now has the official Clarkson mirror as a fallback if the primary download host returns an error; the presence of the fallback does not imply it was needed in this successful run.
- Latest workflow artifacts: [Blender 4.5.18 acceptance](https://github.com/HelaFaye/scp-3960-companion/actions/runs/50244390052/artifacts/17204205169) and [Blender 5.2.5 compatibility](https://github.com/HelaFaye/scp-3960-companion/actions/runs/50244390052/artifacts/17203092046).
- `unity-license-check` passed, but `unity-editor-import` was skipped because neither Unity Personal nor Professional license secret is configured. No Unity C# compilation, ModelImporter execution, AvatarBuilder validation, or direct Unity import pass is claimed. The separate production VRChat SDK/VCC and live-client gates also remain open.
- PR [#3](https://github.com/HelaFaye/scp-3960-companion/pull/3) remains open, unmerged, and mergeable. Earlier GitHub-hosted runner attempts encountered regional HTTP 403 responses from Blender's primary download host. The workflow now has a fallback, and the exact current-head run completed successfully with both Blender archive checksums verified.


## MoonHues private-project CI fallback — 2026-12-19

- Investigated MoonHues-Palette PR #11 run [50570832734](https://github.com/HelaFaye/MoonHues-Palette/actions/runs/50570832734): the run completed in seven seconds, its only job had `runner_id: 0`, empty runner name, and no steps. The workflow is enabled. This is pre-runner failure, not a Python test result. Billing/admission cause remains unverified.
- Historical evidence from this public repository shows that its hosted runners have successfully allocated while private-repository Actions runs elsewhere were blocked. Added an opt-in manual validation path to the existing CI workflow rather than duplicating the regular CI workflow.
- The fallback checks out the private MoonHues repository at an explicit branch/SHA using `MOONHUES_READ_TOKEN`, runs its standard-library unit suite and synthetic queue dry-run, and writes only pass/fail summaries to this public workflow log. Detailed output is redirected to runner-local temporary files and is not uploaded.
- Required owner action: add a fine-grained PAT as Actions secret `MOONHUES_READ_TOKEN` in this repository, scoped to `HelaFaye/MoonHues-Palette` with **Contents: read** only; then manually run **Actions → CI → Run workflow**, leaving `moonhues_ref` at the PR #11 head SHA or entering a newer exact SHA.
- No private code, source artwork, image inventory, credentials, or generated artifacts are committed to this public repository. No validation result is claimed until the fallback job actually runs.
