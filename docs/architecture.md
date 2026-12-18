# Architecture and milestones

## Current data flow

\`\`\`text
VRChat Contact Receivers
        │ OSC output: FollowFront / FollowLeft / FollowRight / HeadPat / ChestHatchOpen
        ▼
python-osc UDP listener ──► validated sensor state ──► bounded follower state machine
                                                        │
                                                        ▼
                                    /input/Vertical, /input/Horizontal,
                                    /input/LookHorizontal, /chatbox/input,
                                    /avatar/parameters/HoodWiggle
                                                        │
                                                        ▼
                                                   VRChat client
\`\`\`

## Safety and control boundaries

- Single-client config is the default.
- OSC listeners bind to \`127.0.0.1\` unless the operator explicitly changes \`listen_host\`.
- Proximity is clamped to \`0.0–1.0\`; turn and speed outputs are clamped.
- Missing/stale sensor data returns all owned movement axes to zero.
- \`set_following(False)\` immediately sends neutral axes.
- The controller uses official OSC input endpoints and does not patch or inject into the VRChat
  process.

## Milestones

### M0 — Repository and executable controller

- [x] Private repository created.
- [x] Strict JSON configuration with unique ports and unit IDs.
- [x] Pure movement controller and injectable sender for tests.
- [x] OSC transport, CLI, example config, offline tests, and CI workflow.
- [x] Procedural Blender source for model, rig, cape, rune cavity, and hatch action.
- [x] Attribution and CC BY-SA 3.0 license recorded.

### M1 — Blender / Unity integration

- [ ] Run builder in Blender 3.6+ and verify evaluated dimensions are 0.310 m.
- [ ] Inspect automatic weights and correct any cross-joint deformation.
- [ ] Verify chest-door hinge action and export to FBX.
- [ ] Validate Humanoid mapping, T-pose, PhysBones, Contact Receivers, and FX parameters in Unity.
- [ ] Confirm VRChat OSC output parameter values and control path end-to-end.

### M2 — Controller qualification

- [ ] Test with one official VRChat client in a private world.
- [ ] Tune contact bounds using the actual imported avatar scale.
- [ ] Verify stale-data stop and shutdown neutralization under packet loss / process termination.
- [ ] Add a hardware/local integration test that does not require public sessions.

### M3 — Edge experiments

- [ ] Confirm current Android app availability/requirements and Waydroid compatibility.
- [ ] Measure GPU renderer and DRM device selection on RK3588 + MI50.
- [ ] Establish one-client RAM/VRAM/CPU/thermal baseline.
- [ ] Increase concurrency only after previous gate passes.
- [ ] Evaluate LLM/TTS as a separate process and memory budget.

## Known gaps

- Blender is not installed in the authoring environment; the builder is syntax-checked only.
- No Unity project, generated Animator Controller, or VRChat SDK package is included.
- No TTS engine or local LLM adapter is implemented; chatbox text is the only voice-adjacent output.
- Contact geometry from the handoff is not scaled consistently with the 0.310 m character and must
  be recalibrated before any live movement test.
- Waydroid, ARM64 Android client support, multi-instance operation, and MI50 graphics acceleration
  remain unqualified.
