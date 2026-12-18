# SCP-3960 Companion

An unofficial, fan-made implementation of a small SCP-3960-inspired companion avatar and its
VRChat OSC controller. The repository starts with three independently testable pieces:

1. **Blender source model** — a procedural 0.310 m character, articulated armature, fabric cape,
   pale-cyan eyes, and an animated chest hatch with an empty, rune-marked cavity.
2. **VRChat avatar setup** — SDK3 / Avatar Dynamics configuration notes and the OSC parameter
   contract needed to send proximity and interaction events to the controller.
3. **Python OSC controller** — a one-client-by-default follower state machine with bounded inputs,
   stale-sensor fail-safe, a loopback-only listener default, chatbox lines, and multi-client config.

The controller does not bypass anti-cheat, modify the VRChat client, or synthesize account
credentials. Use it only with clients and accounts you are authorized to operate and in accordance
with VRChat's current rules.

## Roadmap

See [`docs/PLAN.md`](docs/PLAN.md) for the sequenced implementation plan, dependencies, acceptance gates, and current blockers.

## Current status

**Prototype / not hardware-qualified.** The Python controller and its tests are the first executable
milestone. The Blender script is source-only in this environment because Blender is not installed
here; it has been syntax-checked but not run in Blender. Unity import, humanoid mapping, contacts,
PhysBones, avatar upload, and Waydroid/Orange Pi/MI50 performance remain unverified.

## Quick start

Python 3.10+ is required. On Linux, Windows, or macOS:

```bash
python -m venv .venv
. .venv/bin/activate                  # Windows: .venv\\Scripts\\activate
python -m pip install -e .
python -m unittest discover -s tests -v
scp3960 --config config/example.json --dry-run
```

Run the live OSC controller only after the avatar has the parameter names documented in
[`docs/avatar-setup.md`](docs/avatar-setup.md):

```bash
scp3960 --config config/example.json
```

The default config binds the incoming VRChat OSC port to `127.0.0.1`; it does not expose the
listener to the LAN. For a separate Android container, explicitly set `listen_host` to the host
interface reachable from that container and firewall the UDP port to that container only.

## Repository layout

```text
blender/                  Procedural model and rig builder
config/                   Example bot configuration
src/scp3960/              OSC state machine, config validation, CLI/runtime
tests/                    Offline tests for config and movement/fail-safe behavior
docs/                     Avatar integration and edge deployment notes
.github/workflows/        CI for the Python controller and Blender-script syntax
```

## Behavior contract

- `FollowFront`, `FollowLeft`, and `FollowRight` are outgoing avatar Float parameters with values
  in the range `0.0–1.0`.
- `HeadPat` and `ChestHatchOpen` are outgoing avatar Bool parameters.
- The controller sends movement/look axes only while contact data is fresh; stale or missing
  sensor data forces all three axes to zero.
- Turning and forward speed are clamped. The controller never sends a non-zero horizontal
  strafe command in this first milestone.
- `HoodWiggle` is an incoming Bool avatar parameter set by the controller after a head-pat event.
- Chatbox messages are text plus VRChat's optional chatbox sound flag. This is **not TTS**; a
  separate speech adapter is a later milestone.

## References

- VRChat [OSC overview](https://docs.vrchat.com/docs/osc-overview), [OSC as Input Controller](https://docs.vrchat.com/docs/osc-as-input-controller), and [OSC Avatar Parameters](https://docs.vrchat.com/docs/osc-avatar-parameters).
- VRChat Creator docs: [Contacts](https://creators.vrchat.com/common-components/contacts/) and [PhysBones](https://creators.vrchat.com/common-components/physbones/).
- Waydroid [project documentation](https://docs.waydro.id/).

## License and attribution

This is an adaptation of **“SCP-3960 - Best Friends Forever” by Jacob Conwell**. SCP-derived material
in this repository is licensed under **CC BY-SA 3.0 Unported**. See [`ATTRIBUTION.md`](ATTRIBUTION.md)
and [`LICENSE`](LICENSE). This project is unofficial and is not endorsed by the SCP Wiki or the
original author.
