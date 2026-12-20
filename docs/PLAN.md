# Implementation Plan

**Status:** prototype roadmap  
**Last reviewed:** 2026-12-18

**Target:** one verified SCP-3960-inspired VRChat avatar and one reliable local OSC controller first; edge deployment and multiple instances only after that baseline passes.

This plan deliberately separates source-code checks, Blender/Unity validation, live VRChat integration, and hardware qualification. Passing one layer does not imply that a later layer works.

## 1. Product definition

### Deliverable

A small (target height 0.310 m) dark hooded mechanical companion avatar, plus a local controller that can react to its own VRChat Contact Receiver parameters, approach/follow a companion at a bounded pace, stop at a configured proximity threshold, respond to head pats and chest-hatch changes, and emit flat chatbox dialogue.

### Workstreams

1. **Character asset:** procedural Blender source, rig, materials, hatch animation, exportable FBX.
2. **VRChat avatar:** Unity project, Humanoid mapping, FX Animator, Contacts, PhysBones, and OSC parameter configuration.
3. **Controller:** Python package, OSC transport, safe movement state machine, configuration, offline and local integration tests.
4. **Edge research:** official Android/Waydroid compatibility and RK3588/MI50 graphics and resource measurements. This is a later investigation, not a delivery assumption.

### Explicit non-goals for the first release

- No anti-cheat bypass, modified client, APK patching, process injection, or automation intended to evade platform controls.
- No unattended public-world bot fleet. All first live tests are operator-supervised and use authorized client/account configurations.
- No remote OSC listener exposed to the public network.
- No claim that 4–5 clients, 240×160 at 15 FPS, a particular renderer, or a given per-client RAM/VRAM budget will work until measured.
- No LLM or TTS integration in the initial controller. Chatbox text and the optional VRChat chatbox sound flag are not speech synthesis.
- No bundling of generated reference renders until the actual image files and their redistribution terms are available and recorded.

## 2. Current baseline and blockers

### Implemented in the repository

- Procedural Blender builder for hood, cape, segmented armor, spherical joints, glowing eyes, rune cavity, armature, and chest-hatch action.
- Python configuration loader, follower decision logic, OSC sender/listener adapter, CLI and dry-run mode.
- Unit tests for configuration validation, bounded movement, stale data, head-pat edge handling, and chatbox formatting.
- Avatar setup and edge-deployment notes, attribution and initial license notice.

### Not yet demonstrated

- Blender 4.5.18 LTS and 5.2.5 LTS have both executed the procedural builder, structural/pose reporter, FBX export and clean-process re-import, and six CPU preview renders in CI. Exact PR-head run [50232843748](https://github.com/HelaFaye/scp-3960-companion/actions/runs/50232843748) passed both Blender jobs and all four Python versions. Each Blender version passed 18 structural/pose checks, 11 FBX re-import checks, and 6 preview renders; evaluated height was 0.309972763 m. Unity import, Humanoid mapping, broad mechanical-clearance review, and VRChat runtime gates remain open.
- The Unity project, Animator Controllers, VRC Avatar Descriptor, Contacts, PhysBones, and uploaded avatar do not exist yet.
- The OSC transport has not been tested against a real VRChat client.
- Exact PR-head CI run [50225351948](https://github.com/HelaFaye/scp-3960-companion/actions/runs/50225351948) and push run [50225347237](https://github.com/HelaFaye/scp-3960-companion/actions/runs/50225347237) passed on commit `6802f76ab65840c6aa73aeb5500962d3bad1a333`. The existing Python 3.10–3.13 matrix passed alongside the new Blender 4.5.18 headless acceptance job. This does not compile Unity C# or qualify AArch64, VRChat, Waydroid, GPU, or physical hardware.
- Waydroid, ARM64 Android client compatibility, MI50 rendering, memory use, concurrency, and thermals are all unverified.

### Code-level issue to resolve before live control

VRChat avatar-parameter OSC output is change-driven. An unchanged proximity value is not guaranteed to be retransmitted periodically, so a per-channel timeout would falsely expire a valid stationary contact. The VexRock-targeted implementation therefore latches the last FollowFront/Left/Right values while a separate alternating ControllerHeartbeat parameter is arriving. If the heartbeat expires, all owned axes are neutralized. This cannot detect a single lost Contact state-change/exit packet while heartbeats continue; that residual risk is documented, tested as a limitation, and requires supervised use.

## 3. Version and integration constraints

Pin versions in the project and revisit them only through a deliberate update.

| Component | Initial target | Basis |
|---|---|---|
| Blender baseline | 4.5 LTS | Active LTS with support through July 2027 |
| Blender forward compatibility | 5.2 LTS | Active LTS with support through July 2028 |
| Unity Editor for VRChat | 2022.3.22f1 | VRChat's current supported Unity version at plan review |
| VRChat SDK | 3.10.7 baseline | Released 2026-12-04; its release note says it remains on Unity 2022.3 and warns not to upgrade the project to Unity 6 |
| Python | 3.10+ | Current package declaration; retain 3.10–3.13 CI coverage unless a dependency forces a change |

Use VRChat Creator Companion to create and maintain the avatar project. Do not upgrade the avatar project to Unity 6 while VRChat's current supported version page says otherwise. Record the exact VCC package versions used for the first working Unity build.

References:
- [Blender active LTS releases](https://www.blender.org/download/lts/)
- [Blender 4.5 LTS support window](https://www.blender.org/releases/4-5/)
- [VRChat current Unity version](https://creators.vrchat.com/sdk/upgrade/current-unity-version/)
- [VRChat SDK releases](https://creators.vrchat.com/releases/)
- [VRChat OSC as Input Controller](https://docs.vrchat.com/docs/osc-as-input-controller)
- [VRChat OSC Avatar Parameters](https://docs.vrchat.com/docs/osc-avatar-parameters)
- [VRChat Contacts](https://creators.vrchat.com/common-components/contacts/)
- [VRChat PhysBones](https://creators.vrchat.com/common-components/physbones/)

## 4. Ordered implementation phases

### Phase 0 — Establish a trustworthy CI and repository baseline

**Priority:** P0 · **Blocks all later acceptance**

Tasks:
- Preserve the green Python 3.10–3.13 matrix that was recovered in run 50206561109 attempt 2.
- Extend CI to exercise OSC UDP listener allowlisting, heartbeat loss behavior, JSON validation, and the VexRock deployment scripts on every supported Python version.
- Make CI install the package from `pyproject.toml`, run all unit tests, execute the CLI dry run, and compile the Blender script.
- Add static checks for formatting/imports and JSON configuration validity.
- Add a dedicated `blender-acceptance` job to the existing workflow (rather than duplicating triggers): pin Blender 4.5.18 LTS, verify the official archive SHA-256, run the builder and structural reporter headlessly, and retain the `.blend`, JSON report, and log as a workflow artifact.
- Keep generated .blend, .fbx, Unity Library, cache, and build outputs out of normal source commits unless an asset is intentionally approved for distribution.

**Acceptance gate:**
- A push produces a completed green workflow with visible job steps.
- Every Python matrix version installs the package, passes all unit tests, and completes the dry run.
- The two dedicated CI jobs execute the builder, structural/pose reporter, FBX round-trip validator, and six preview renders in Blender 4.5.18 and 5.2.5. Exact PR-head run [50232843748](https://github.com/HelaFaye/scp-3960-companion/actions/runs/50232843748) passed all jobs; Python py_compile remains a separate syntax-only check.
- CI failure reports are diagnosable from job logs.

### Phase 1 — Make the Python controller safe and deterministic

**Priority:** P0 · **Must pass before any live test**

Tasks:
- Use an explicit alternating Bool ControllerHeartbeat parameter for client-output liveness; do not time out unchanged proximity values because OSC avatar-parameter output is change-driven.
- Latch the most recent three proximity values while the heartbeat is fresh and neutralize movement when the heartbeat is absent or stale.
- Add tests for heartbeat timeout, latched unchanged proximity values, malformed sensor values, and explicit packet-loss limitations. A single missed Contact change while heartbeat continues is not detectable by this protocol; keep movement supervised.
- Add configurable deadband/hysteresis around stop and follow thresholds so noisy proximity values do not cause repeated start/stop oscillation.
- Make all movement outputs finite and bounded to the official OSC axis range. Preserve neutral values on hold, stale data, disabled following, exceptions, and shutdown.
- Add an explicit operator stop/disable control and make the process report its active mode and last sensor update.
- Harden the UDP listener: restrict accepted sender addresses, keep loopback as the default, and require an explicit allowlist when binding to a non-loopback interface for a container. Document the exact allowed sender and firewall rule.
- Handle bind failures, send failures, listener startup rollback, and shutdown exceptions without leaving other bots or listeners running.
- Add protocol-level local UDP tests with a fake VRChat endpoint. Keep these tests independent of a real VRChat login/session.
- Validate OSC argument types and message lengths before state changes.
- Add a testable timing model for chat rate limiting and the 50 ms control loop.

**Acceptance gate:**
- Missing or expired avatar heartbeat forces `/input/Vertical=0`, `/input/Horizontal=0`, and `/input/LookHorizontal=0`.
- An explicit source-IP allowlist is enforced by the UDP dispatcher, not only recommended in documentation.
- The remaining inability to detect one lost Contact change packet while the heartbeat continues is disclosed and included in supervised test planning.
- Non-loopback listener mode refuses to start without a narrow sender allowlist.
- Repeated, malformed, NaN, infinite, and out-of-range sensor inputs are tested.
- Local UDP tests prove the configured OSC addresses and data types reach the intended bot only.

### Phase 2 — Execute and correct the Blender model builder

**Priority:** P0 · **First visual milestone**

Tasks:
- Run the builder headlessly in CI on Blender 4.5 LTS and inspect the result interactively. Blender 4.5.18 and 5.2.5 both pass headless build, structural/pose validation, FBX round trip, and six-view CPU preview gates. Continue broader interactive topology/deformation and material review.
- Add a build mode that does not delete a user's scene by surprise (explicit scene-reset confirmation/flag or a dedicated clean file workflow).
- Generate a machine-readable build report containing object names, mesh counts, material values, rig bones, and evaluated world-space bounds.
- Measure the complete evaluated character height and verify the 0.310 m target. If the exact target is not met, fix the geometry rather than scaling the exported avatar blindly.
- Compare each material's base color, metallic, roughness, and emission against the handoff specification.
- Inspect eye placement, shadowed face void, hood point, cape drape, boots, spherical joints, rods, and chest cutaway from front/side/rear/top/bottom views.
- Ensure the cutaway is visibly hollow and contains rune geometry only: no accidental cables, internal wires, or power-source meshes.
- Add deterministic camera/light/render setup for preview images. Do not use reference image filenames as source assets when their files are not present.
- Keep headless assertions for required objects, evaluated dimensions, rig/weight structure, and hatch action in the CI reporter. Extend them only when new acceptance criteria are backed by the visual specification.

**Acceptance gate:**
- Blender 4.5.18 LTS runs the builder and reporter without exceptions in CI; exact PR-head run [50225351948](https://github.com/HelaFaye/scp-3960-companion/actions/runs/50225351948) passed 13/13 structural checks.
- Both Blender 4.5.18 and 5.2.5 reports measure 0.309972763 m against the 0.310 m ±0.002 m target.
- Both versions pass 18 structural/pose checks, 11 FBX re-import checks, and 6 CPU preview renders.
- The preview set covers front, side, three-quarter, open hatch, face close-up, and articulated pose. Full top/rear/bottom inspection and detailed topology/deformation review remain open.
- All named materials and expected material channels match the specification.
- The scene contains no unintended objects or conventional power/wiring geometry in the chest cavity.

### Phase 3 — Correct the mechanical rig and export pipeline

**Priority:** P0 · **Required before Unity import**

Tasks:
- The body is now bound using one-hot, full-weight rigid bone groups per mechanical component instead of blended automatic weights. CI verifies all 5,232 body vertices have exactly one intended rigid-bone assignment; continue human pose/clearance inspection before treating the armor as qualified.
- Mechanical polycarbonate parts are kept rigid; the cape is a separate flexible skinned mesh weighted to Cape_01 through Cape_03.
- The arms are aligned into a level T-pose and the rest-pose vertical alignment is checked in Blender CI. Unity Humanoid mapping remains outstanding.
- CI applies representative shoulder, elbow, hip, knee, and hood rotations. It verifies the five target rigid groups move and sampled within-group distances remain unchanged (maximum observed error about 4.1e-8 m). This checks rigid shape preservation, not all collision gaps/intersections; broader pose and clearance review remains open.
- CI verifies nonzero cape weights on Cape_01 through Cape_03 and measurable cape deformation (about 0.02265 m in the test pose). Leg/floor collisions and full motion clearance still require inspection.
- The door is parented to a dedicated Chest_Hatch hinge bone beneath Chest; it rotates around that bone's local Y axis (the vertical hinge axis). CI checks closed/open/closed frames and FBX-preserved bone animation, and the open-hatch preview shows the door swung away from the rune cavity.
- FBX export is part of the Blender validation invocation. It exports the armature and intended meshes without leaf bones, then imports the result into a fresh Blender process and verifies object names, scale, required bones, one-hot rigid weights, cape weights/modifier, hatch hinge hierarchy, and animation channels. The FBX remains a CI artifact and is not committed to source control.

**Acceptance gate:**
- Blender 4.5.18 and 5.2.5 CI pose diagnostics preserve sampled rigid-part distances (error about 4.1e-8 m) and demonstrate measurable cape deformation.
- The hatch closed/open/closed animation is parented to the vertical Chest_Hatch hinge bone; its armature animation survives FBX re-import.
- Both versions pass 11 FBX re-import checks for object hierarchy, required bones, scale, weights, cape modifier, and hatch animation. Unity FBX import and Humanoid configuration remain outstanding, so Phase 3 is not closed.

### Phase 4 — Build a minimal, version-pinned Unity avatar project

**Priority:** P1 · **Depends on Phases 2–3**

Tasks:
- Create a Unity avatar project using VRChat Creator Companion and Unity 2022.3.22f1.
- Record VRChat SDK 3.10.7 and all required package versions. Keep Unity packages and generated assets reproducible without committing user credentials or Unity cache directories.
- Add Unity-specific ignore rules for Library, Temp, Obj, Logs, Builds, UserSettings, and local credential/config files.
- Import the approved FBX and preserve material PBR/emission values.
- Use `unity/Assets/Editor/SCP3960UnityImport.cs` to apply the explicit 19-bone Humanoid mapping to the selected FBX. Keep `Chest_Hatch`, `Cape_01`–`Cape_03`, and `Hood_Tip` in the skeleton hierarchy but outside the Humanoid map.
- Run its read-only validator and review JSON scale, Avatar validity, required Mecanim bones, T-pose, meshes, material assignments/properties, and hatch-animation report. Then inspect the FBX manually in Unity's Configure Avatar view.
- Create FX Animator assets for `HoodWiggle` and `ChestHatchOpen`, with explicit defaults and transitions.
- Use the additive Editor tools `unity/Assets/Editor/SCP3960UnityImport.cs` and `unity/Assets/Editor/SCP3960HeartbeatSetup.cs` for the selected-FBX import contract and local-only `ControllerHeartbeat` loop. Compile and inspect both in the pinned Unity/VRChat SDK project; do not treat Python source-contract tests as Unity qualification.
- Run the test-only `unity-ci-project/` through the license-gated GameCI `unity-editor-import` job. It imports the exact Blender CI FBX in Unity 2022.3.22f1, compiles the importer source, applies the shared Humanoid import API, and asserts the generated Avatar and complete validator report. A skipped job means Unity license secrets are not configured; it is not a passing gate.
- Add the VRC Avatar Descriptor, viewpoint, expression parameters only where needed, and a minimal avatar menu only if it improves testability.
- Keep avatar-specific source and package manifests in a stable directory; do not check in personal upload credentials.

**Acceptance gate:**
- The license-gated GameCI Unity 2022.3.22f1 EditMode test imports the exact Blender artifact, compiles the C# importer, generates a valid Humanoid Avatar, and passes every importer report check.
- The Unity-side validator report is reviewed; Avatar Definition / Humanoid validation also passes in the actual Configure view.
- Viewpoint aligns with the face after coordinate conversion.
- Animator parameters drive hood wiggle and chest hatch reliably.
- A local SDK Build & Test avatar loads without errors.

### Phase 5 — Calibrate Avatar Dynamics and the OSC contract

**Priority:** P1 · **Depends on Phase 4**

Tasks:
- Create Contact Receivers for front, left, right proximity and head-pat events. Use Float parameters for Proximity and Bool parameters for constant contact.
- Treat the raw handoff offsets/radii as untrusted starting notes, not values to copy. The specified front/side offsets and 1.8–2.0 m radii are far larger than a 0.310 m character. Derive contact geometry from actual evaluated mesh bounds and test sender-avatar dimensions.
- Confirm which avatar parameters are sent to OSC output and which parameter is an OSC input to the local avatar. Keep names and types identical in Unity, config, runtime, and tests.
- Verify the official OSC axis semantics and zero-reset behavior. Do not assume an input parameter or receiver name implies the correct wire address/type.
- Verify head-pat rising/falling edge behavior and whether `HoodWiggle` should be a short pulse or remain true while contact is active.
- Test Contact Proximity with one controlled sender avatar at known positions and record the observed Float values.
- Check Contact and PhysBone performance impacts and target avatar performance rank.

**Acceptance gate:**
- Contact geometry fits the 31 cm avatar and has documented measured bounds.
- Front/left/right proximity values are monotonic and distinguishable during a controlled approach.
- HeadPat and ChestHatchOpen are correct Bool values.
- HoodWiggle and hatch Animator state work in Build & Test.
- Contact and PhysBone behavior meets current VRChat avatar performance constraints.

### Phase 6 — End-to-end desktop integration with one client

**Priority:** P1 · **First live-control gate**

Tasks:
- Start with one official VRChat desktop client, one bot config, and loopback OSC only.
- Confirm the client's configured receive/output port pair; verify both directions before enabling movement.
- Run `scp3960-probe` on UDP 9001 before starting the controller. Require all six expected OSC outputs, at least one heartbeat transition, a fresh final heartbeat, correct types, and no unexpected sender packets.
- Run a supervised test in a private test instance or controlled local environment.
- Begin with sensor display / dry-run only, then test look control, then low-speed forward movement, then stop-distance tuning.
- Inject missing packets, delayed packets, duplicate packets, malformed values, process termination, and listener restart.
- Keep the client visible during Avatar Dynamics tests and confirm it continues updating Contacts.
- Verify that stopping the controller or losing sensor packets leaves all axes neutral.
- Do not add extra clients during this phase.

**Acceptance gate:**
- One official client reliably emits the expected parameter messages.
- The read-only probe returns PASS for the six expected avatar parameters and confirms the alternating heartbeat.
- One controller instance controls only its configured client.
- No unbounded movement, stuck axis, repeated trigger, or stale-sensor continuation occurs during fault injection.
- A supervised 30-minute test completes with recorded logs and no safety-critical failure.

### Phase 7 — Evaluate Android / Waydroid feasibility without bypass assumptions

**Priority:** P2 · **Only after desktop qualification**

Tasks:
- Verify that the current official VRChat Android app supports the target ARM64 environment and that use in Waydroid is compatible with the service's current terms and technical requirements. Do not treat the Android route as an anti-cheat bypass.
- Stop this path if it requires modifying the client, evading anti-cheat, falsifying device identity, or bypassing service controls.
- On the Orange Pi 5 Plus, inspect the installed kernel, DRM devices, render nodes, Mesa drivers, Vulkan/OpenGL ES capabilities, and actual renderer selection without changing boot configuration.
- Do not assume `/dev/dri/renderD129`, Zink, RADV, or MI50 acceleration is available because a property file names it. Prove the actual device and renderer with runtime diagnostics.
- Test one Android client first. Confirm both OSC directions across the Waydroid/host network boundary.
- Begin with loopback testing, then use the narrowest host interface, sender allowlist, and firewall rules needed for container access.
- Measure RSS, system RAM, GPU VRAM, GPU utilization, CPU per-core load, thermals, power, frame cadence, OSC cadence, and packet loss.
- Keep rollback instructions and do not modify boot/kernel configuration as part of an early graphics experiment.

**Acceptance gate:**
- The official client installs and launches unmodified in a supported configuration.
- Renderer selection is measured, not inferred.
- One client passes the same OSC and fail-safe tests as the desktop baseline.
- A 30-minute run has a logged resource baseline and no thermal, memory, or stability issue.

### Phase 8 — Multi-instance scaling and optional local intelligence

**Priority:** P3 · **Depends on Phase 7**

Tasks:
- Add clients one at a time. Assign distinct OSC receive/output ports, listener sockets, unit IDs, and explicit sender allowlists.
- Add per-instance health reporting and ensure a failed client cannot block other bot cleanup or shutdown.
- Benchmark each added instance; do not extrapolate linearly from the first client.
- Retest packet loss, frame pacing, CPU scheduling, memory pressure, and thermal behavior at every step.
- Revisit the handoff's 4–5-client, 1.5 GB RAM / 700 MB VRAM per instance, and 27 GB remaining-HBM claims only as hypotheses to compare with measurements.
- Implement trait behavior (Loyal, Curious, Focused, Tenacious, Calm) as bounded dialogue/behavior modifiers; traits must never override movement safety limits.
- Evaluate a separate local LLM/TTS process only after rendering and controller budgets are measured. Keep model inference off the controller's critical movement loop.

**Acceptance gate:**
- Each instance is isolated and uniquely addressed.
- Resource/performance reports exist for every supported instance count.
- No capacity claim is made above the highest sustained count that passed.
- Optional LLM/TTS load cannot interfere with movement control or fail-safe shutdown.

### Phase 9 — Release and maintenance

**Priority:** P3 · **Only after all relevant gates pass**

Tasks:
- Produce a release bundle containing the approved Blender source, FBX, Unity source project (without private credentials/cache), Python package, configuration example, setup instructions, and verification report.
- Record hashes and toolchain versions for model, FBX, and release archives.
- Complete an asset inventory: source article attribution, author/source links, license for each external font/texture/model/audio/package, and whether redistribution is permitted.
- Review the existing CC BY-SA 3.0 notice and per-component license scope before distribution. SCP Wiki licensing guidance requires article/wiki attribution and CC BY-SA 3.0 for derivative works; it also notes that game software licensing can be complex and recommends contacting the Licensing Team or obtaining legal advice for that case.
- Keep software dependencies' licenses and upstream notices separate from SCP-source attribution.
- Publish only after the asset inventory and licensing scope are complete. Do not apply a conflicting proprietary or non-share-alike restriction to SCP-derived material.

**Acceptance gate:**
- A clean environment can reproduce the controller tests and Blender build.
- The Unity project opens using the documented supported editor/SDK versions.
- Every redistributed asset has a documented source and license.
- Release notes state exactly which desktop, avatar, and hardware combinations were tested.

## 5. Priority order and dependencies

| Order | Phase | Priority | Depends on | Result |
|---:|---|---|---|---|
| 1 | CI and repository baseline | P0 | — | Trustworthy automated checks |
| 2 | Controller safety and deterministic behavior | P0 | 1 | Safe offline/local controller |
| 3 | Blender builder verification | P0 | 1 | Measured character model |
| 4 | Rig and FBX correction | P0 | 3 | Unity-importable asset |
| 5 | Unity avatar project | P1 | 4 | Local SDK Build & Test avatar |
| 6 | Contacts and OSC calibration | P1 | 2, 5 | Correct sensor/actuator contract |
| 7 | One-client desktop integration | P1 | 6 | End-to-end qualified desktop behavior |
| 8 | Android/Waydroid feasibility | P2 | 7 | One-client edge feasibility report |
| 9 | Multi-instance and optional LLM/TTS | P3 | 8 | Measured scaling/optional intelligence |
| 10 | Release and maintenance | P3 | Relevant preceding gates | Reproducible, attributed package |

Controller hardening (Phase 1) and Blender verification (Phase 2) can proceed in parallel once Phase 0 CI is green. Rig/FBX work (Phase 3) depends on the Blender model review. Do not skip a gate because a later component appears to work in a synthetic test.

## 6. Immediate next actions

1. **Enable the Unity Editor CI gate:** create a Personal `.ulf` license in Unity Hub and add `UNITY_LICENSE`, `UNITY_EMAIL`, and `UNITY_PASSWORD` as repository Actions secrets, or add Professional `UNITY_EMAIL`, `UNITY_PASSWORD`, and `UNITY_SERIAL`. Never commit or share the secret values.
2. **Launch Unity CI manually:** open **Actions → CI → Run workflow**, select `fix/unity-importer-temporary-animator`, and run it. Confirm the `unity-editor-import` job is no longer skipped, then inspect its Unity 2022.3.22f1 EditMode result and `unity-ci-import-report.json` artifact.
3. **Open the production VCC project:** use Unity 2022.3.22f1 / VRChat SDK 3.10.7, copy both production Editor tools and the approved FBX into `Assets/`, inspect Configure Avatar/T-pose/material appearance, then configure and validate the heartbeat FX tool.
4. **Inspect materials and avatar assembly:** compare imported albedo/metallic/smoothness/emission against Blender, create the VRC Avatar Descriptor and viewpoint, and run a local SDK Build & Test.
5. **Run `scp3960-probe` against one Build & Test avatar:** use the default-generated OSC config for a local test; verify all six output types and heartbeat alternation before enabling movement.
6. **Calibrate Contacts:** measure receiver geometry against the imported 0.310 m avatar and controlled sender-avatar positions.
7. **Validate one desktop client:** test heartbeat loss, missed Contact events, low-speed movement, and shutdown in a supervised session.

The VexRock branch has a green CI baseline. The next milestone is one real avatar/client integration check, followed by installation and qualification on an actual Orange Pi. Waydroid, GPU, and multi-client qualification remain subsequent gates.


## 7. VexRock-targeted implementation update — 2026-12-17

The platform audit found that the VexRock `main` branch is still a diagnostics/build foundation. Its pinned stock desktop/kernel build and customization hook are proposed in open, stacked PRs #10 and #9; there is no merged image build or hardware qualification on the reviewed baseline. The companion's native AArch64 install is therefore kept independent of those PRs and installs to an already provisioned Linux user session.

Implementation on branch `feat/vexrock-arm64-runtime`:

- Replace the old shared sensor timeout model with an alternating `ControllerHeartbeat` Bool. VRChat OSC avatar-parameter output is change-driven, so unchanged proximity values are latched while heartbeat messages continue.
- Require exact IPv4 sender allowlists at the OSC listener. Loopback remains the default; non-loopback binding rejects wildcard addresses and requires explicit unicast sender addresses.
- Best-effort shutdown tries to zero each movement axis even if one UDP send fails; the CLI independently handles listener shutdown and chat failures.
- Add localhost UDP tests, VexRock host preflight, an AArch64 per-user systemd service, and an installer that preserves an existing config and does not enable or start the service.
- Update avatar setup, architecture, edge-deployment and README documentation with the heartbeat and platform limitations.

The exact-head CI run [50210600476](https://github.com/HelaFaye/scp-3960-companion/actions/runs/50210600476) passed all four Python matrix jobs; each ran 20 unit/protocol tests and passed the deployment fixture. No installer has been run on the Orange Pi, no actual systemd service has been enabled, no avatar heartbeat has been validated in VRChat, and no hardware claim is made.

Residual protocol constraint: the heartbeat shows that avatar parameter output is still alive; it does not acknowledge each Contact state-change packet. A lost contact-exit update may leave a latched value active until the avatar emits another change. This is a supervised prototype limitation, not a safety-certified control solution.


## 8. Unity heartbeat tooling and OSC probe — 2026-12-18

Added a Unity Editor source overlay and a listen-only probe as the next integration gate:

- `unity/Assets/Editor/SCP3960HeartbeatSetup.cs` adds a separate generated FX layer with two heartbeat states. It requires an editable custom FX Animator Controller; it does not replace a default/package controller or overwrite unrelated layers. A separate **Validate Controller Heartbeat** menu command checks the generated assets without mutating them.
- `ControllerHeartbeat` is added as a Bool Expression Parameter marked unsaved and not network-synced. The two states use local-only Avatar Parameter Driver behaviors to set alternating values on state entry.
- The marker child is parented under the avatar Animator root and the two 0.5-second clips provide a timed state loop. The 0.5-second state duration is above VRChat's documented 0.02-second minimum guidance for reliable state-behavior execution. The helper must still be compiled and inspected in the actual Unity/VCC project; this repository does not contain a complete Unity project.
- `scp3960-probe` listens only. It requires exact sender IPv4 filtering and verifies the six expected avatar parameters, exact OSC types, at least one heartbeat transition, and a fresh heartbeat at sample end. It does not send bot inputs or enable movement.
- `docs/osc-verification.md` documents a one-client Build & Test/published-avatar procedure. Stop the live controller while probing because both bind the VRChat output port (UDP 9001).

Official VRChat documentation says state behaviors run on entry to a state, that Avatar Parameter Driver can set Bool values and has a Local Only mode, and that OSC avatar-parameter outputs are sent as their values change. See [State Behaviors](https://creators.vrchat.com/avatars/state-behaviors/) and [OSC Avatar Parameters](https://docs.vrchat.com/docs/osc-avatar-parameters).

Exact Python/UDP probe validation is covered by CI. VRChat's OSC documentation notes that Build & Test can use OSC but does not persist the generated OSC configuration to disk; published avatars use a per-avatar local config if present, or VRChat generates a default config when one is absent. Thus a Build & Test session can validate the emitted parameter stream, but persistent custom OSC config editing/verification requires a published test avatar. Actual C# compilation, Animator preview, Build & Test, published-avatar OSC configuration, and a real one-client probe still require the pinned Unity/VRChat environment.


## 9. Unity API and repository-instruction review — 2026-12-18

The shared AGENTS.md template supplied for this task has now been compared against the project-specific root instructions. The root instructions are being aligned with the template's durable practices: inspect branch/worktree/submodule and exact target before edits; make small evidence-led changes; keep plan/progress/handoff actionable; integrate checks into existing CI rather than duplicate workflows; review exact upstream dependencies before updates; preserve provenance and default physical operations to read-only; and keep AGENTS.md itself current. Irrelevant ESP32/GBA emulator examples from the generic template are not being copied.

The Unity helper received a source-level hardening pass:

- The marker object now lives directly under the avatar's Animator transform, and its animation binding path is calculated relative to that Animator root.
- The tool verifies that an Animator exists and that the generated marker is inside its hierarchy.
- It reserves a generated animation subfolder beside the assigned FX controller and avoids overwriting unrelated clips/assets that happen to have the same filename.
- An existing reserved marker with components/children is treated as a conflict and left untouched with an actionable error.
- Reruns update only the generated heartbeat states and clips; unrelated FX layers and states are not intentionally modified.

Official VRChat docs reviewed on 2026-12-18:

- SDK 3.10.7 remains on Unity 2022.3; the current supported Unity version is 2022.3.22f1. Unity 6 is not supported for this SDK.
- Avatar Parameter Driver operations are applied once on state entry, and Local Only limits operation to the local avatar wearer. VRChat recommends allowing at least 0.02 seconds for a state and its adjacent transitions; the generated heartbeat uses 0.5-second states.
- OSC avatar-parameter outputs send values when parameters change.
- Build & Test supports OSC but does not persist generated OSC configuration files to disk. Published avatars use a local per-avatar config when present; otherwise VRChat generates a default config.

These source-level checks do not compile the C# helper. This repository has no complete Unity project or pinned VCC package cache; the current execution environment also has no Unity Editor or C# compiler. Unity compilation, Animator preview, Build & Test, and real-client OSC remain manual integration gates.


## 10. Additional Unity helper validation and documentation recovery — 2026-12-18

- The supplied shared AGENTS.md template has been adapted into the root file. The resulting guidance now explicitly requires current branch/worktree/ref inspection, evidence-led changes, plan/progress/handoff maintenance, exact PR-head CI/log checks, non-duplicated CI workflows, periodic dependency/upstream review, read-only-first hardware practice, and living AGENTS.md maintenance. ESP32/GBA-only examples were intentionally omitted.
- A source-level follow-up hardened the heartbeat helper: the timing marker is parented directly under the avatar Animator, clip bindings are relative to that Animator root, generated clips live in a reserved folder, and unrelated clips/assets with colliding names are not overwritten.
- Added **SCP-3960 → Validate Controller Heartbeat**. It is read-only and checks the generated FX layer/default state, two Bool parameter-driver actions and Local Only flags, alternating transitions, expression parameter type/sync/save flags, clock marker location, clip location, curve binding, and clip duration. It is a Unity-side validator, not a substitute for actual Unity compilation or VRChat runtime testing.
- The original full implementation roadmap was restored from its last intact Git revision after the document had been accidentally replaced with a progress-log copy. The distinction is restored: docs/PLAN.md is the roadmap; docs/PROGRESS.md is the chronological record.
- Official docs were rechecked on 2026-12-18: VRChat SDK 3.10.7 remains on Unity 2022.3; supported Unity is 2022.3.22f1; Avatar Parameter Driver state behaviors run on state entry, with documented guidance to allow at least 0.02 seconds across the state and adjacent transitions; the generated period is 0.5 seconds. OSC outputs are change-driven. Build & Test supports OSC but does not persist generated config files; published avatars use per-avatar local config when present, otherwise a default config is generated.
- Exact C# compilation, Animator preview, invocation of the new Unity validator, Build & Test, and real one-client OSC remain unverified. The execution environment does not contain Unity/Unity Hub or a C# compiler, and this repository does not contain a complete VCC project or SDK package cache.

## 11. Final Node 24 CI action update — 2026-12-18

- Updated the existing single CI workflow to use actions/checkout@v7 and actions/setup-python@v7, replacing the previous v4/v5 action pins that generated Node 20 deprecation warnings on the current hosted runners.
- Upstream sources reviewed: [actions/checkout v7.0.1](https://github.com/actions/checkout/releases/tag/v7.0.1) and [actions/setup-python v7.1.0](https://github.com/actions/setup-python/releases/tag/v7.1.0). Their action metadata declares the Node 24 runtime. The workflow stayed on one existing push/PR workflow; no duplicate workflow was added.
- Exact PR-head run [50214596045](https://github.com/HelaFaye/scp-3960-companion/actions/runs/50214596045) completed successfully on Python 3.10, 3.11, 3.12, and 3.13. Each job ran 28 tests (112 successful test executions) and passed package installation, both JSON config checks, controller dry-run, probe CLI, Python compileall, Blender Python syntax compilation, VexRock deployment fixtures, and whitespace checks.
- The job logs contained zero Node 20 deprecation warnings and no other warnings. This resolves the observed action-runtime deprecation on this workflow.
- This CI run is the Python/host validation gate only; it does not compile or run the Unity C# helper. The VCC project, Unity Editor compile, read-only asset validator invocation, avatar Build & Test, and actual VRChat client OSC output remain outstanding manual integration gates.

## 12. Blender acceptance-report tooling — 2026-12-18

- Added `blender/validate_scp_3960.py`, a post-build reporter that measures evaluated world-space bounds after modifiers and checks the 0.310 m target (±0.002 m), metric units, required humanoid/secondary bones, armature modifiers and nonzero weights, actual Cape_01/02/03 vertex-group influences, Chest bone parenting, and closed-open-closed hatch rotation at frames 1/20/40.
- The reporter emits a JSON report and optionally saves the generated `.blend`. It refuses to overwrite output files unless `--force` is explicit. A failed report still preserves requested outputs for inspection and exits nonzero.
- Added `docs/blender-validation.md` with a single-process background invocation. It uses `--factory-startup` because the existing builder calls `read_factory_settings(use_empty=True)` and resets the open scene. The builder's documentation and root AGENTS.md now explicitly prohibit running it in an existing user project.
- Updated the existing CI workflow to syntax-check both Blender scripts. This is Python syntax only; no Blender binary is installed in this task environment and no actual geometry report has been produced yet.
- The Blender report is a structural first pass, not a substitute for manual topology/deformation, pose, hinge-clearance, render, FBX, Unity Humanoid, or VRChat acceptance.


## 13. Final patch-range CI and Blender API review — 2026-12-18

- Corrected the CI whitespace gate. The old plain git diff --check ran in a clean checkout and could pass without inspecting the submitted patch. The workflow now fetches full history and checks PR base-to-head or push before-to-head ranges. It also syntax-checks scripts/check.sh.
- The first meaningful patch-range run exposed three trailing spaces in Markdown metadata line breaks. Those were replaced with explicit paragraph breaks. A direct inspection of the current PR diff then found zero added lines with trailing whitespace.
- Latest exact current PR-head run [50221746209](https://github.com/HelaFaye/scp-3960-companion/actions/runs/50221746209) passed for Python 3.10, 3.11, 3.12, and 3.13. Each job ran 28 tests (112 total), compiled both Blender scripts, passed the deployment fixture, and passed the patch-range whitespace check. All four logs contained zero warnings and zero errors.
- Reviewed Blender 4.5 API documentation for the reporter's evaluated dependency-graph approach: evaluated objects include animation/modifier state, and temporary evaluated meshes are released using to_mesh_clear(). The exact API links are documented in docs/blender-validation.md.
- The current branch is green for source/host CI. The Blender executable is absent in this environment, so no measured bounds report or visual/deformation inspection has been produced. Unity/VCC compilation, the read-only Unity validator, Build & Test, and real-client OSC remain separate unverified gates.


## Cross-repository private-project validation runner (2026-12-19)

- The private `HelaFaye/MoonHues-Palette` Actions workflow has repeatedly failed before runner allocation (`runner_id: 0`, no runner name, no steps). This is an infrastructure/admission failure; do not modify application code to mask it or claim a test failure.
- An opt-in manual job is being added to this repository's existing CI workflow because this public repository has previously obtained hosted runners successfully. It checks out an exact private MoonHues branch or commit using a narrowly scoped `MOONHUES_READ_TOKEN` secret, runs only synthetic unit tests and the queue dry-run, and suppresses detailed private-source output from public logs.
- The token must be fine-grained and limited to **Contents: read** on `HelaFaye/MoonHues-Palette`. It is configured by the repository owner in this repository's Actions secrets; no token is stored in source or workflow artifacts.
- This is a manual validation bridge, not a permanent dependency between the projects. The normal SCP-3960 CI matrix remains unchanged. The MoonHues source, tests, and assets are not copied into this public repository.
