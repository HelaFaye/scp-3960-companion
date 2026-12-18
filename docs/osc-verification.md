# One-client VRChat OSC verification

This guide validates the avatar-to-controller parameter path before any movement is enabled. The probe is **listen-only**: it never sends movement inputs, chatbox messages, or avatar parameter commands.

## 1. Configure the avatar heartbeat in Unity

1. Create/open the avatar project with VRChat Creator Companion and the currently supported Unity version. The verified project baseline at this review is Unity 2022.3.22f1 with VRChat SDK 3.10.7. Do not upgrade to Unity 6; confirm versions against the official VRChat pages linked below before a future upgrade.
2. Import the approved FBX and configure the Avatar Descriptor as described in avatar-setup.md.
3. Assign an editable custom FX Animator Controller in the Avatar Descriptor. The setup tool deliberately refuses to modify a package/default FX controller and will not replace one.
4. Copy unity/Assets/Editor/SCP3960HeartbeatSetup.cs into the Unity project's Assets/Editor directory.
5. Select the avatar root (or one of its children) and run **SCP-3960 → Configure Controller Heartbeat**.
6. Select the same avatar and run **SCP-3960 → Validate Controller Heartbeat**. It reports whether the Animator layer, states, local-only drivers, Bool parameter settings, transitions, clock marker, and clips satisfy the generated contract. This validator is read-only; a successful result checks the generated asset graph but does not prove VRChat runtime output.
7. Inspect the generated FX layer named SCP-3960 Controller Heartbeat (generated). It has two states whose entry behaviors set ControllerHeartbeat to false and true, respectively; each state has a 0.5-second clock clip and timed transition. VRChat documents state behaviors as running on the first frame entering a state and recommends at least 0.02 seconds across the state and adjacent transitions; this loop uses 0.5-second states.
8. Confirm ControllerHeartbeat exists as a Bool in the FX Animator and the avatar's Expression Parameters asset. The generator marks it unsaved and not network-synced; it is local controller telemetry, not a player-facing expression control.
9. Inspect the avatar hierarchy for the empty __SCP3960_HeartbeatClock marker under the avatar Animator. It is moved by a 1 mm timing curve; it is not visible character motion.

The script is additive and namespaced. It preserves other FX layers, states, and parameters. It creates a reserved SCP3960_Generated folder beside the assigned FX controller and does not overwrite unrelated clips/assets that happen to have matching filenames. An existing heartbeat marker that is not an empty generated object is treated as a conflict and left untouched. Run the helper again to refresh its own states/clips; do not rename its generated layer/states or move the generated clips without updating the tool.

VRChat's Avatar Parameter Driver applies parameter operations on state entry. The generated two-state Animator loop uses that behavior to alternate a Bool. The avatar parameter OSC interface sends output values as they change, so a static Bool is not a heartbeat.

References:
- VRChat [State Behaviors / Avatar Parameter Driver](https://creators.vrchat.com/avatars/state-behaviors/) (state-entry execution and minimum-duration guidance)
- VRChat [Animator Parameters](https://creators.vrchat.com/avatars/animator-parameters/)
- VRChat [OSC Avatar Parameters](https://docs.vrchat.com/docs/osc-avatar-parameters)
- VRChat [Current Unity Version](https://creators.vrchat.com/sdk/upgrade/current-unity-version/)
- VRChat [SDK Releases](https://creators.vrchat.com/releases/)

## 2. Build & Test and check OSC output settings

Use one official, unmodified client and a controlled/private environment. For the first local check, use Unity's VRChat SDK **Build & Test** flow. Build & Test supports OSC, but VRChat does not persist generated OSC config files to disk for Build & Test avatars. When no per-avatar OSC config exists, VRChat generates a default config; this is sufficient to check the six default parameter output addresses/types. A published avatar uses a per-avatar local OSC config if one exists, and that is the path to validate persistent custom output settings. Do not upload publicly for this test; use a private test avatar/account as appropriate. See the [official OSC config documentation](https://docs.vrchat.com/docs/osc-avatar-parameters).

Confirm the avatar's OSC output config includes these six messages under /avatar/parameters/:

| Parameter | Expected OSC type |
|---|---|
| FollowFront | Float |
| FollowLeft | Float |
| FollowRight | Float |
| HeadPat | Bool |
| ChestHatchOpen | Bool |
| ControllerHeartbeat | Bool |

The client must emit the ControllerHeartbeat value repeatedly, alternating approximately every 0.5 seconds. Confirm the head-pat and hatch parameters by intentionally exercising those interactions. Proximity parameters require a sender avatar to enter the corresponding Contact Receiver volumes.

The Proximity receivers must be calibrated to the actual 0.310 m avatar. The original handoff's 1.8–2.0 m radii are not valid starting values for this character and must not be copied unchanged.

## 3. Run the read-only OSC probe

Install the Python package in the controller environment:

~~~bash
python -m pip install -e .
scp3960-probe --help
~~~

For a desktop client on the same host, stop the live controller first (both it and the probe need to bind UDP port 9001), then run:

~~~bash
scp3960-probe --listen-host 127.0.0.1 --port 9001 --allowed-sender 127.0.0.1 --duration 15
~~~

While it is listening, load the test avatar and exercise each Contact Receiver. The probe verifies:
- at least one valid Float for each of FollowFront/FollowLeft/FollowRight;
- at least one valid Bool for HeadPat and ChestHatchOpen;
- at least two distinct ControllerHeartbeat values (one actual transition);
- an active heartbeat within the configured timeout at the end of the probe;
- no malformed values or unexpected sender IPs.

The command exits 0 only when all required conditions are met. It exits 1 when the sample is incomplete or invalid, and 2 for invalid arguments or socket setup errors.

For a container client, replace the bind address and allowed sender with the measured host-side bridge IPv4 and exact client source IPv4. Also configure the client to send its OSC output to the host. Do not guess bridge addresses, bind to 0.0.0.0, or expose the port to an untrusted network.

## 4. Start the controller only after the probe passes

After the probe exits, start the controller in dry-run mode:

~~~bash
scp3960 --config config/example.json --dry-run
~~~

Then start one live instance with the avatar visible and movement disabled/neutral until the operator is ready to test:

~~~bash
scp3960 --config config/example.json
~~~

Verify the heartbeat timeout by stopping the avatar's heartbeat output and confirming that all owned movement axes return to zero. Verify head-pat, hatch, and proximity behavior separately, then test shutdown. Keep the first integration supervised and low-speed.

## 5. Known protocol limitation

The heartbeat proves that avatar parameter output is still active. It does not acknowledge each Contact state-change packet. If one UDP contact-exit packet is lost while heartbeat packets continue, the last proximity value remains latched and the controller cannot infer that this individual Contact update was missed. This is not a safety-certified or unattended control channel. Keep movement bounded and supervised.

The probe verifies the avatar-output transport and parameter types only. It does not prove that the movement semantics are correct, that a Contact volume is calibrated correctly, or that the actual VRC client accepts controller inputs.
