# Architecture and milestones

## Data flow

~~~text
Avatar Contact Receivers + ControllerHeartbeat
  OSC output: FollowFront / FollowLeft / FollowRight / HeadPat /
              ChestHatchOpen / ControllerHeartbeat
        |
        v
IP-allowlisted python-osc UDP listener
        |
        v
bounded contact-reactive state machine
        |
        +-- /input/Vertical
        +-- /input/Horizontal
        +-- /input/LookHorizontal
        +-- /chatbox/input
        +-- /avatar/parameters/HoodWiggle
                 |
                 v
              VRChat
~~~

## Safety and control boundaries

- The default is one client, UDP loopback, and exact source allowlist 127.0.0.1.
- Non-loopback listeners require exact, explicit IPv4 source addresses; wildcard bind addresses, CIDRs, and hostnames are rejected. Also restrict the UDP port at the host/container firewall.
- Proximity values are clamped to 0.0–1.0; forward and turn outputs are bounded.
- VRChat avatar-parameter output is change-driven. Contact values are latched until changed; a separate alternating Bool heartbeat (default timeout two seconds) detects a silent avatar output stream and sends neutral axes.
- A heartbeat does not acknowledge every Contact packet. If one UDP contact-exit packet is lost while heartbeat packets continue, the old value may persist. This remains a limitation requiring supervised testing.
- set_following(False) and stale heartbeat send neutral values to all owned axes.
- Shutdown attempts to zero every axis independently even if one send fails.
- The controller uses official OSC input endpoints. It does not patch, inject into, or modify VRChat.

## Platform deployment

The VexRock integration is a native AArch64 Python process installed in a systemd **user** service. The controller itself does not use the MI50 or require ROCm/HIP, Vulkan, or a DRM render node. The Android/Waydroid client, graphics path, and cross-container networking are separate tests.

## Milestones

### M0 — Source prototype

- [x] Procedural Blender source for the character and hatch action.
- [x] OSC config, bounded movement controller, CLI, dry-run, and initial unit tests.
- [x] Attribution and CC BY-SA 3.0 notice.

### M1 — Controller and native VexRock packaging

- [x] Exact IPv4 sender allowlist and loopback-only defaults.
- [x] Alternating avatar heartbeat liveness model and neutralization.
- [x] Local UDP protocol test scaffolding.
- [x] Native AArch64 host preflight and per-user systemd unit/installer.
- [ ] CI validation of all new tests and deployment scripts.
- [ ] Test the installer and systemd unit on actual VexRock/Armbian.

### M2 — Blender / Unity integration

- [ ] Run builder in Blender 4.5 LTS and verify evaluated size.
- [ ] Inspect rigid armor weights, cape deformation, and hatch hinge.
- [ ] Export/import FBX and validate Humanoid mapping.
- [ ] Create FX Animator with heartbeat, HoodWiggle and ChestHatchOpen.
- [ ] Validate all six OSC output parameters and the HoodWiggle input in a real client.

### M3 — One-client desktop integration

- [ ] Test one official VRChat desktop client in a private test environment.
- [ ] Calibrate contact volumes to the actual 0.310 m avatar scale.
- [ ] Test heartbeat loss, packet loss, process termination, and shutdown with visible logs.
- [ ] Keep movement at low bounded speed; do not test unattended.

### M4 — Waydroid and VexRock platform

- [ ] Build/boot the pinned Armbian baseline or another recorded VexRock-compatible image.
- [ ] Verify official client support in the actual Android environment without modifying the client.
- [ ] Measure the actual Waydroid↔host IPv4 addresses and configure exact host bind/source allowlist.
- [ ] Validate bidirectional OSC routing, one client, 30-minute baseline, CPU/memory/thermal behavior.
- [ ] Keep GPU rendering qualification independent of the Python controller.

### M5 — Scaling / optional intelligence

- [ ] Add more clients only after single-client stability and isolation are verified.
- [ ] Profile each client count; no capacity claims until measured.
- [ ] Implement local LLM/TTS only as separate processes after CPU/RAM/VRAM budgets are recorded.

## Known gaps

- Blender source has not yet been run inside Blender; no generated .blend or FBX is supplied.
- No Unity project or generated FX Animator is included.
- The heartbeat depends on an Animator that has not yet been built/tested.
- A lost individual Contact parameter change cannot be recovered from the heartbeat alone.
- No official VRChat client/OSC session or Orange Pi/MI50 hardware qualification has been performed.
- The movement input is local proximity, not player world position; it cannot track a distant target.


## Avatar heartbeat and output probe

The optional Unity Editor helper adds a namespaced, two-state heartbeat FX layer to an editable custom FX Animator Controller. Each state entry sets the local ControllerHeartbeat Bool using an Avatar Parameter Driver. The controller receives this Bool via OSC output. The helper is source-only until compiled and inspected in the actual VCC project.

`scp3960-probe` is a listen-only check of the avatar-to-host leg. It does not send movement or mutate avatar parameters. It verifies the three Proximity Floats, two interaction Bools, and alternating ControllerHeartbeat Bool from the expected sender IPv4 address. Run it before live controller operation; both listener tools use UDP 9001, so they cannot be run simultaneously on the same bind address.
