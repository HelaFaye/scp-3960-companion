# One-client VRChat OSC verification

This guide validates the avatar-to-controller parameter path before any movement is enabled. The probe is **listen-only**: it never sends movement inputs, chatbox messages, or avatar parameter commands.

## 1. Configure the avatar heartbeat in Unity

1. Create/open the avatar project with VRChat Creator Companion and the currently supported Unity version. The verified project baseline at this review is Unity 2022.3.22f1 with VRChat SDK 3.10.7. Do not upgrade to Unity 6; confirm versions against the official VRChat pages linked below before a future upgrade.
2. Import the approved FBX and configure the Avatar Descriptor as described in avatar-setup.md.
3. Assign an editable custom FX Animator Controller in the Avatar Descriptor. The setup tool deliberately refuses to modify a package/default FX controller and will not replace one.
4. Copy unity/Assets/Editor/SCP3960HeartbeatSetup.cs into the Unity project's Assets/Editor directory.
5. Select the avatar root (or one of its children) and run **SCP-3960 → Configure Controller Heartbeat**.
6. Inspect the generated FX layer named SCP-3960 Controller Heartbeat (generated). It has two states whose entry behaviors set ControllerHeartbeat to false and true, respectively; each state has a 0.5-second clock clip and timed transition.
7. Confirm ControllerHeartbeat exists as a Bool in the FX Animator and the avatar's Expression Parameters asset. The generator marks it unsaved and not network-synced; it is local controller telemetry, not a player-facing expression control.
8. Inspect the avatar hierarchy for the empty __SCP3960_HeartbeatClock marker. Its tiny animation movement is only a timing curve, not a visible character motion.

The script is additive and namespaced. It preserves other FX layers, states, and parameters. Run it again to refresh its generated states/clips; do not rename its generated layer or states unless you also update the generator.

VRChat's Avatar Parameter Driver applies parameter operations on state entry. The generated two-state Animator loop uses that behavior to alternate a Bool. The avatar parameter OSC interface sends output values as they change, so a static Bool is not a heartbeat.

References:
- VRChat [State Behaviors / Avatar Parameter Driver](https://creators.vrchat.com/avatars/state-behaviors/)
- VRChat [Animator Parameters](https://creators.vrchat.com/avatars/animator-parameters/)
- VRChat [OSC Avatar Parameters](https://docs.vrchat.com/docs/osc-avatar-parameters)
- VRChat [Current Unity Version](https://creators.vrchat.com/sdk/upgrade/current-unity-version/)
- VRChat [SDK Releases](https://creators.vrchat.com/releases/)

## 2. Build & Test and check OSC output settings

Use one official, unmodified client and a controlled/private environment. Confirm the avatar's OSC output config includes these six messages under /avatar/parameters/:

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
