# SCP-3960 Companion

An unofficial, fan-made implementation of a small SCP-3960-inspired companion avatar and its VRChat OSC controller.

1. **Blender source model** — a procedural 0.310 m character, articulated armature, fabric cape, pale-cyan eyes, and animated chest hatch.
2. **VRChat avatar setup** — SDK3 / Avatar Dynamics configuration notes and the OSC parameter contract.
3. **Python OSC controller** — bounded contact-reactive movement, a separate avatar heartbeat, exact-source IPv4 filtering, chatbox lines, and per-client configuration.
4. **VexRock deployment** — native AArch64 installation as an unprivileged systemd user service, with read-only host preflight and explicit operator-controlled activation.
5. **Unity heartbeat tooling** — a source-only Editor utility that adds a generated, local-only heartbeat FX layer without replacing unrelated avatar layers.
6. **OSC verification** — a listen-only probe for the six avatar output parameters and alternating ControllerHeartbeat.

The controller provides **near-field contact-reactive steering** from the avatar's three proximity receivers. It does not receive player world coordinates and is not a long-range player-tracking system. It does not bypass anti-cheat, modify the VRChat client, automate credentials, or bypass platform controls. Use only authorized official clients and accounts in accordance with VRChat's current rules.

## Status and qualification

**Prototype; deployment files are present, but no Orange Pi / MI50 / Waydroid / live VRChat qualification is claimed.**

The Python package and tests are green in the CI matrix. Dedicated headless Blender 4.5.18 LTS and 5.2.5 LTS jobs now run the builder, structural/pose checks, FBX export and clean-process re-import, and six CPU-rendered preview views. Exact PR-head run [50232843748](https://github.com/HelaFaye/scp-3960-companion/actions/runs/50232843748) and push run [50232835826](https://github.com/HelaFaye/scp-3960-companion/actions/runs/50232835826) both passed. On both versions, the scene passed 18/18 checks, FBX re-import passed 11/11, and previews passed 6/6. The measured height was 0.309973 m. The body has 5,232 vertices each assigned to one full-weight rigid bone; the cape deforms on its three-bone chain; the hatch rotates around a dedicated vertical Chest_Hatch hinge bone and remains animated after FBX re-import. The generated .blend, .fbx, reports, previews, and logs are available in the [4.5.18 artifact](https://github.com/HelaFaye/scp-3960-companion/actions/runs/50232835826/artifacts/17198506695) and [5.2.5 artifact](https://github.com/HelaFaye/scp-3960-companion/actions/runs/50232835826/artifacts/17197628953). The Unity source overlay now includes explicit selected-FBX Humanoid mapping and a read-only importer validator (`SCP3960UnityImport.cs`), plus the existing heartbeat FX helper. Python CI has source-contract tests for the 19-bone mapping and validator coverage, but the C# tools have not been compiled or executed in Unity because this repository is not a full VCC project and no licensed Unity Editor runner is configured. Unity FBX import, Avatar Definition, material appearance, Contacts, PhysBones, avatar Build & Test, upload, live OSC, and physical Orange Pi/MI50 operation remain unverified.

VexRock (HelaFaye/OrangePi5P-Gaming-Armbian) currently has diagnostics and Armbian build work in progress. The pinned desktop/kernel baseline and image customization are in open, stacked PRs #10 and #9; the VexRock main branch does not yet contain a bootable image build. The service described here is intended for a provisioned AArch64 Armbian system and does not assume those PRs have merged.

## Quick start: desktop loopback test

Python 3.10+ is required:

~~~bash
python -m venv .venv
. .venv/bin/activate
python -m pip install -e .
python -m unittest discover -s tests -v
scp3960 --config config/example.json --dry-run
~~~

Run the read-only avatar output probe after publishing/building the avatar and configuring the expected OSC output parameters. Stop the live controller first because both listen on UDP 9001:

~~~bash
scp3960-probe --listen-host 127.0.0.1 --port 9001 --allowed-sender 127.0.0.1 --duration 15
~~~

Then run live only after the probe passes and the avatar OSC contract is configured and verified:

~~~bash
scp3960 --config config/example.json
~~~

The default listener binds only to 127.0.0.1 and accepts packets only from 127.0.0.1.

## VexRock / Orange Pi 5 Plus deployment

See [docs/vexrock-deployment.md](docs/vexrock-deployment.md). The intended deployment is a native AArch64 Python process, not an Android app inside Waydroid. It does not require the MI50, ROCm, HIP, Vulkan, or a DRM render node; those are separate graphics/compute workstreams.

~~~bash
scripts/check-vexrock-platform.sh
scripts/install-vexrock-user-service.sh
~~~

The installer creates a per-user virtual environment, preserves an existing config, installs a systemd user unit, and reloads the user manager. It does **not** enable or start the service. Review the generated config and complete the dry-run and avatar/OSC checks before explicitly enabling it.

## Behavior contract

- FollowFront, FollowLeft, and FollowRight are outgoing avatar Float parameters in the range 0.0–1.0.
- HeadPat, ChestHatchOpen, and ControllerHeartbeat are outgoing avatar Bool parameters.
- ControllerHeartbeat must alternate at a short, regular interval (default timeout: 2 seconds). Missing heartbeat stops all three movement axes. The controller does not assume unchanged proximity values are retransmitted periodically.
- Contact values are latched until their next explicit change. This is necessary because avatar parameter output is change-driven, but it means a lost single contact-exit UDP message cannot be distinguished from a still-active contact while heartbeat messages continue. Keep early tests supervised; this is not a safety-certified control channel.
- Movement speed and turn are clamped. The controller never sends a non-zero horizontal strafe command in this first milestone.
- HoodWiggle is an incoming Bool avatar parameter set after a head-pat event.
- Chatbox output is text plus VRChat's optional sound flag. It is **not TTS**; no speech adapter or local LLM is implemented.

## Repository layout

~~~text
blender/                  Procedural model builder and acceptance reporter
unity/                    Unity Editor source overlay (not a full Unity project)
config/                   Desktop and VexRock example configurations
deploy/vexrock/           systemd user service
scripts/                  Host preflight and user-service installer
src/scp3960/              OSC state machine, config validation, CLI/runtime, read-only probe
tests/                    Config, controller, UDP protocol and deployment tests
docs/                     Avatar, OSC, Blender validation, architecture and edge deployment
AGENTS.md                 Repository-wide contributor/agent instructions
.github/workflows/        Python matrix, Blender 4.5/5.2 rig + FBX + visual acceptance, deployment CI
~~~

## References

- VRChat [OSC overview](https://docs.vrchat.com/docs/osc-overview), [OSC as Input Controller](https://docs.vrchat.com/docs/osc-as-input-controller), and [OSC Avatar Parameters](https://docs.vrchat.com/docs/osc-avatar-parameters).
- VRChat Creator docs: [Contacts](https://creators.vrchat.com/common-components/contacts/) and [PhysBones](https://creators.vrchat.com/common-components/physbones/).
- Waydroid [project documentation](https://docs.waydro.id/).
- VexRock platform: [OrangePi5P-Gaming-Armbian](https://github.com/HelaFaye/OrangePi5P-Gaming-Armbian).

## License and attribution

This is an adaptation of **“SCP-3960 - Best Friends Forever” by Jacob Conwell**. SCP-derived material in this repository is licensed under **CC BY-SA 3.0 Unported**. See [ATTRIBUTION.md](ATTRIBUTION.md) and [LICENSE](LICENSE). This project is unofficial and is not endorsed by the SCP Wiki or the original author.
