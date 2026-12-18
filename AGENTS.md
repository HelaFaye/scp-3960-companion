# Repository Agent Instructions

These instructions apply to the entire scp-3960-companion repository. Check for a more specific AGENTS.md in any directory before changing files beneath it.

## Project purpose and boundaries

This repository contains an SCP-3960-inspired Blender source asset, VRChat avatar integration guidance, a Python OSC controller, and deployment tooling for an ordinary AArch64 Linux host such as an Armbian/VexRock installation.

Keep the workstreams separate:
- Blender/avatar source: procedural model, rig, materials, and chest-hatch animation.
- Unity/VRChat: SDK3 avatar setup, Animator layers, Avatar Dynamics, OSC parameter configuration, and Build & Test verification.
- Python controller: OSC listener/sender, bounded near-field contact-reactive movement, chatbox messages, configuration, and tests.
- Host deployment: native AArch64 Python process, read-only diagnostics, user-level systemd service, and OSC network setup.
- Future edge graphics/AI: Waydroid, RK3588 graphics, MI50, ROCm, Vulkan, LLM, and TTS are separate experiments. Do not make the OSC controller depend on GPU or inference libraries.

The contact-reactive controller is not long-range player tracking. It receives avatar Contact Receiver parameters, not player world coordinates.

## Repository and Git workflow

1. Before editing, inspect the current branch, working tree, recent commits, open PRs, and relevant CI runs. Read this file and any nested agent instructions first.
2. Make each change in the repository that owns it. VexRock (HelaFaye/OrangePi5P-Gaming-Armbian) is a separate platform repository; do not put platform kernel/image changes in this repository.
3. Preserve existing working trees, branches, local files, and user edits. Never reclone, reset, clean, rebase destructively, force-push, or rewrite history unless the user explicitly directs that exact operation.
4. Prefer a focused feature branch and pull request. Do not merge a PR, publish a release, or push directly to main unless explicitly asked.
5. Do not infer that a source file, asset, project, or build exists just because documentation describes it. Inspect the repository tree and actual file contents.
6. Keep README.md, docs/PLAN.md, docs/PROGRESS.md, and relevant integration guides aligned with implementation and validation. State the commit/run tested.
7. Keep changes small and reviewable. Avoid unrelated formatting churn and generated Unity/Blender caches.

## Project facts and hardware assumptions

The reference target is an Orange Pi 5 Plus with RK3588 and 16 GB RAM, optionally connected to an AMD Instinct MI50 32 GB GPU. These are target assumptions, not proof of support.

- The Python OSC controller is ordinary CPU-side UDP software. It does not require the MI50, ROCm/HIP, Vulkan, KFD, or /dev/dri.
- Do not change boot configuration, PCIe settings, kernel parameters, GPU driver binding, power limits, or Waydroid graphics properties as part of controller installation.
- Do not claim that VexRock currently has a merged or qualified image unless the VexRock repository and actual build evidence confirm it.
- Treat Waydroid, Android client compatibility, bidirectional OSC routing, renderer selection, MI50 acceleration, resource use, and multi-instance performance as separate acceptance gates.

## Python implementation and validation

- Supported Python baseline: Python 3.10 or newer. CI must continue testing Python 3.10, 3.11, 3.12, and 3.13 unless a documented dependency constraint requires a change.
- Keep controller decision logic independently testable from OSC sockets. Inject clocks and message senders where timing or transport behavior matters.
- Validate configuration strictly. Reject unknown keys, invalid ports, non-finite numbers, invalid address forms, duplicate client IDs, and conflicting sockets.
- Keep network listeners bound to loopback by default. Non-loopback listeners require explicit exact IPv4 sender allowlists; wildcard binds and implicit LAN exposure are not acceptable.
- Keep movement inputs finite and bounded. Every stop path must attempt to neutralize all owned axes: /input/Vertical, /input/Horizontal, and /input/LookHorizontal.
- Keep test coverage for malformed OSC packets, source-IP rejection, heartbeat timeout, shutdown/send failures, and multi-client socket isolation.
- Run and report package installation, JSON validation, unit/protocol tests, CLI dry-run, Blender script syntax compilation, and deployment-script checks. Do not claim a check passed unless the output/run confirms it.

Typical checks:

~~~bash
python -m pip install -e .
python -m json.tool config/example.json > /dev/null
python -m json.tool config/vexrock.example.json > /dev/null
python -m unittest discover -s tests -v
scp3960 --config config/example.json --dry-run
python -m py_compile blender/scp_3960_builder.py
bash -n scripts/check-vexrock-platform.sh
bash -n scripts/install-vexrock-user-service.sh
bash tests/test-vexrock-deploy.sh
~~~

## OSC contract and movement safety

Incoming VRChat avatar parameters (VRChat → controller):

| Parameter | OSC type | Meaning |
|---|---|---|
| FollowFront | Float | Front Contact Receiver proximity, 0.0–1.0 |
| FollowLeft | Float | Left Contact Receiver proximity, 0.0–1.0 |
| FollowRight | Float | Right Contact Receiver proximity, 0.0–1.0 |
| HeadPat | Bool | Head contact state |
| ChestHatchOpen | Bool | Chest hatch state |
| ControllerHeartbeat | Bool | Alternating avatar-output liveness signal |

Outgoing controller commands (controller → VRChat):
- /input/Vertical
- /input/Horizontal
- /input/LookHorizontal
- /chatbox/input
- /avatar/parameters/HoodWiggle

VRChat avatar-parameter OSC output is change-driven. Do not impose a periodic freshness timeout on unchanged Contact parameter values: a valid unchanged value is not guaranteed to be retransmitted. The ControllerHeartbeat Bool must alternate in the avatar Animator; absence/expiry neutralizes movement axes.

The heartbeat only proves that avatar parameter output is still active. It does not acknowledge individual Contact change packets. A lost Contact exit/change packet can leave a latched proximity value until another change arrives. Disclose this limitation and keep all live tests operator-supervised. Do not claim safety certification, unattended operation, or fail-safe robotics behavior.

The default movement controller is near-field and contact-reactive. Do not add world tracking or remote player discovery without a separately specified, authorized design and test plan.

## Unity and VRChat integration

- Use VRChat Creator Companion and the currently supported Unity Editor version verified from official VRChat documentation at implementation time. The current documented baseline at the last review was Unity 2022.3.22f1; VRChat SDK 3.10.7 continued to require Unity 2022.3. Do not upgrade the avatar project to Unity 6 unless VRChat officially changes its supported version.
- Verify SDK APIs and Avatar Dynamics behavior against official VRChat Creator documentation and the actual installed SDK package. Do not rely only on old examples or third-party snippets.
- Do not replace an existing FX Animator Controller, Avatar Descriptor, Expression Parameters asset, or menu without preserving existing layers/parameters and obtaining explicit direction for destructive changes.
- Generated Unity editor tooling must be idempotent, use a clearly namespaced layer/parameter, preserve unrelated assets, and fail with actionable messages when required assets are absent or incompatible.
- Keep local-only helper parameters unsynced unless network synchronization is required and justified. Account for expression parameter memory limits when adding synced parameters.
- Contact Receiver offsets/radii in the source handoff are not calibrated. Its meter-scale 1.8–2.0 m proximity spheres are far too large to copy unchanged onto a 0.310 m character.
- A source-only Unity helper is not a generated Unity project. State whether the script has merely passed static review, compiled in Unity, or been exercised on an actual avatar.

## Blender asset workflow

- Inspect blender/scp_3960_builder.py before modifying it. Run it in the supported Blender release when available; py_compile alone is only a syntax check.
- Never clear or replace a user's active Blender scene without an explicit, clearly scoped action. Prefer a new clean file or explicit builder option.
- Measure evaluated world-space bounds after modifiers; the 0.310 m target must be verified, not assumed.
- Mechanical armor should not be treated as soft deforming skin. Validate rigid armor parenting/weights, joint clearances, cape deformation, and chest-hatch hinge motion.
- The chest cutaway must remain free of conventional wires, cables, and power-source geometry in accordance with the supplied character specification.
- Do not commit .blend, .fbx, renders, textures, or other generated binaries unless they are intentionally approved and their provenance/redistribution terms are recorded.

## VexRock / Armbian deployment

- Host diagnostics must be read-only.
- Install the controller as an unprivileged user-level service. Never require root for the Python controller.
- An installer must preserve existing user configuration and must not silently enable/start a service, grant lingering, or change system networking/firewall/boot settings.
- Do not bind to 0.0.0.0 or expose OSC ports to an untrusted LAN. For a container, use the measured host bridge address and exact container source IPv4 address, plus a narrow firewall rule.
- Do not assume renderD129, Zink, RADV, a GPU renderer, or any MI50 device path exists. Enumerate actual devices and measure the selected renderer.
- Never modify the user's VexRock, Carbide, or mi50-arm repositories as a side effect of changing this companion repository.

## Security, authorization, and privacy

- Use official, unmodified VRChat clients and authorized accounts. Do not implement anti-cheat bypasses, process injection, client patching, modified APKs, credential automation, device-identity spoofing, or mechanisms intended to evade platform enforcement.
- Do not expose control listeners publicly. Treat OSC as unauthenticated UDP even when source-IP filtering is present; keep the allowed network narrow.
- Do not log passwords, tokens, account identifiers, private IP details beyond what is needed for local troubleshooting, or user credentials.
- Do not add remote command execution, shell execution from OSC, arbitrary file access, or other general-purpose control channels.

## Licensing and provenance

- Preserve the existing SCP source attribution to Jacob Conwell and the SCP Wiki source article.
- SCP-derived material is marked CC BY-SA 3.0 Unported in this repository. Do not silently change the license or apply an incompatible proprietary/non-share-alike restriction to derivative material.
- Keep software dependency licenses, upstream code notices, textures, fonts, models, sounds, and other third-party assets separately inventoried.
- Do not claim authorship or licensing rights over third-party/upstream material. Do not add external assets without recording source, author, license, and redistribution terms.

## Documentation and completion reporting

For each meaningful change:
1. Update the relevant plan/progress/integration documentation.
2. Run the smallest relevant tests first, then the full CI suite.
3. Inspect logs for warnings and failures rather than relying only on a green badge.
4. Distinguish CI/synthetic tests from Unity Editor tests, real VRChat sessions, Armbian installation, and physical hardware qualification.
5. Report branch, commit, PR, CI run, exact checks passed, known limitations, and any work not performed.

A green Python CI run does not qualify the Blender model, Unity Animator, VRChat OSC client integration, Waydroid, GPU path, or Orange Pi hardware.
