# Unity / VRChat SDK3 avatar setup

This is an integration checklist, not a generated Unity project. It assumes the Blender builder has been run in an isolated Blender 4.5 LTS process and its evaluated-bounds/rig/hatch report and visual inspection have been reviewed first. See [blender-validation.md](blender-validation.md).

## 1. Export and import

1. Prefer the FBX produced by the successful Blender 4.5.18 / 5.2.5 CI artifact. For a manual export, select the armature and intended child objects (SCP_3960_Mesh, Cape, Chest_Hatch_Door), then export with **Selected Objects**, **Apply Transform**, **Apply Scalings: FBX All**, and **Add Leaf Bones** disabled.
2. Export at scale 1.00 with metric scene units. Blender CI measures 0.309973 m; Unity must independently report 0.310 m ±0.002 m after import.
3. Copy the FBX under the Unity project's `Assets/` directory. Select it in the Project window and run **SCP-3960 → Prepare Selected FBX Humanoid Mapping**. This applies an explicit 19-bone mapping for Hips, Spine, Chest, Neck, Head, left/right shoulder-arm-hand, and left/right upper-leg-lower-leg-foot bones. Chest_Hatch, Cape_01–03, and Hood_Tip remain auxiliary transforms.
4. After reimport, run **SCP-3960 → Validate Selected FBX Import**. Review its JSON report under `Library/SCP3960/`: Avatar validity, mapped Mecanim transforms, Unity-required Humanoid bones, scale, T-pose arm alignment, mesh nodes, materials, and hatch animation.
5. Open the FBX Rig **Configure** view and inspect the Humanoid mapping and T-pose manually. The Blender rest pose is level-arm aligned, but Unity's Avatar Definition must independently pass.
6. Set the VRC Avatar Descriptor View Position to (0.0, 0.270, -0.028) only after confirming imported axis orientation and actual head position. Blender is Z-up; Unity is Y-up.

The importer helper uses Unity 2022.3 ModelImporter / HumanDescription APIs. It preserves the full transform skeleton rather than optimizing out cape and hatch bones. See the [ModelImporter humanDescription](https://docs.unity3d.com/2022.3/Documentation/ScriptReference/ModelImporter-humanDescription.html), [HumanTrait.BoneName](https://docs.unity3d.com/2022.3/Documentation/ScriptReference/HumanTrait.BoneName.html), [HumanTrait.RequiredBone](https://docs.unity3d.com/2022.3/Documentation/ScriptReference/HumanTrait.RequiredBone.html), and [Animator.GetBoneTransform](https://docs.unity3d.com/2022.3/Documentation/ScriptReference/Animator.GetBoneTransform.html) APIs. VRChat's [supported Unity version](https://creators.vrchat.com/sdk/upgrade/current-unity-version/) remains 2022.3.22f1; SDK [3.10.7](https://creators.vrchat.com/releases/release-3-10-7/) explicitly remains on Unity 2022.3 and warns against upgrading to Unity 6.

This report is a preflight, not a replacement for the Configure Avatar view, material appearance review, VRC Avatar Descriptor setup, or SDK Build & Test. The C# tools have not yet been compiled or executed in the pinned VCC project.

## 2. PhysBones

Add a VRC PhysBone to the cape chain rooted at Cape_01, using Cape_02 and Cape_03 as children. The handoff's starting values are:

| Property | Starting value |
|---|---:|
| Pull | 0.25 |
| Spring | 0.45 |
| Gravity | 0.15 |

Add a second VRC PhysBone to Hood_Tip:

| Property | Starting value |
|---|---:|
| Pull | 0.40 |
| Spring | 0.60 |

These values are tuning starting points, not performance-qualified settings. Test locally with PhysBone grab/pose preview and check that the cape does not clip through the pelvis, greaves, or floor. VRChat Creator docs: https://creators.vrchat.com/common-components/physbones/.

## 3. Contact receivers and parameters

Create the following receivers under the avatar root:

| GameObject | Parameter | Receiver type | Shape | Collision tags |
|---|---|---|---|---|
| Sensor_Front | FollowFront | Proximity | Sphere | Torso |
| Sensor_Left | FollowLeft | Proximity | Sphere | Torso |
| Sensor_Right | FollowRight | Proximity | Sphere | Torso |
| Sensor_HeadPat | HeadPat | Constant | Sphere | Hand, Finger |

The handoff proposed these raw front/side offsets and radii:

| GameObject | Offset | Radius |
|---|---|---:|
| Sensor_Front | (0, 0.20, 1.60) | 2.0 |
| Sensor_Left | (-1.20, 0.20, 1.10) | 1.8 |
| Sensor_Right | (1.20, 0.20, 1.10) | 1.8 |
| Sensor_HeadPat | (0, 0.29, 0.00) | 0.08 |

**Do not apply the front/left/right values unchanged without calibration.** Those meter-scale positions/radii are far larger than a character whose stated height is only 0.310 m. Calibrate the contact volumes in Unity against real sender avatars and verify the output ranges before enabling movement. VRChat Contact Receivers use the closest contact to produce a 0.0–1.0 Proximity float; Constant receivers set a parameter while a matching contact is present:
https://creators.vrchat.com/common-components/contacts/.

The chest hatch animation should be exposed as an Animator Bool parameter named ChestHatchOpen. This repository provides the Blender door object and a simple closed-open-closed action; it does not generate a Unity Animator Controller.

## 4. OSC parameters

Configure the avatar's OSC output parameters and one input parameter:

| Parameter | Type | Direction | Meaning |
|---|---|---|---|
| FollowFront | Float | VRChat → controller | Front proximity 0.0–1.0 |
| FollowLeft | Float | VRChat → controller | Left proximity 0.0–1.0 |
| FollowRight | Float | VRChat → controller | Right proximity 0.0–1.0 |
| HeadPat | Bool | VRChat → controller | Head-pat contact state |
| ChestHatchOpen | Bool | VRChat → controller | Hatch Animator state |
| ControllerHeartbeat | Bool | VRChat → controller | Alternating liveness value |
| HoodWiggle | Bool | controller → VRChat | Hood-wiggle animation trigger |

All six parameters other than HoodWiggle must be set up as avatar parameters emitted to OSC. HoodWiggle is an incoming parameter controlled by the bot; add it to the FX Animator.

### ControllerHeartbeat Animator

VRChat's avatar-parameter OSC output is change-driven. A Bool that stays true does not act as a periodic keepalive. The avatar needs to alternate ControllerHeartbeat between false and true.

This repository now includes an optional Unity Editor helper at unity/Assets/Editor/SCP3960HeartbeatSetup.cs. Copy it into the target VCC project's Assets/Editor directory, open the avatar project, select the avatar root, and run **SCP-3960 → Configure Controller Heartbeat**.

The helper:
- requires an editable custom FX Animator Controller assigned in the Avatar Descriptor;
- preserves other FX layers, states, and parameters;
- creates a namespaced FX layer with two states and local-only Avatar Parameter Driver behaviors;
- alternates ControllerHeartbeat every 0.5 seconds using two clock clips;
- adds ControllerHeartbeat to the Expression Parameters asset as a Bool with saved=false and networkSynced=false;
- does not generate an upload credential, replace the avatar FX controller, or create a complete Unity project.

The generated state behaviors set ControllerHeartbeat on state entry. VRChat documents Avatar Parameter Driver as a state behavior that sets Animator parameters when entering a state:
https://creators.vrchat.com/avatars/state-behaviors/.

After running the helper, inspect the generated FX layer and confirm the avatar's OSC output config includes ControllerHeartbeat. The helper is source-only here and has not yet been compiled or run inside Unity.

The controller's default heartbeat timeout is 2.0 seconds. If the avatar/Animator is culled, paused, or stops sending updates, movement axes are neutralized. This heartbeat is an application-level liveness signal, not a UDP acknowledgement. The controller cannot know whether an individual contact-exit/change packet was lost while heartbeats continued.

Avatar parameter OSC configuration documentation:
https://docs.vrchat.com/docs/osc-avatar-parameters.

## 5. OSC ports

Desktop loopback defaults:

- VRChat receives controller input on UDP 9000.
- VRChat sends configured OSC output to UDP 9001.
- Desktop launch example: --osc=9000:127.0.0.1:9001.

VRChat's OSC overview: https://docs.vrchat.com/docs/osc-overview.

## 6. Verification sequence

1. Load the avatar in a private test instance with OSC enabled.
2. Confirm all six output parameters emit the expected types and addresses.
3. Verify ControllerHeartbeat alternates at least twice per second for a continuous period.
4. Use scp3960-probe as documented in docs/osc-verification.md; stop the live controller first because both listen on port 9001.
5. Start in --dry-run; then use one live controller and keep the VRChat window visible.
6. Verify HeadPat rising/falling edge behavior: one rising event sends HoodWiggle=true, and release sends HoodWiggle=false.
7. Verify loss of the heartbeat makes the controller send zero to all owned axes within the configured heartbeat_timeout_s.
8. Verify the chest hatch Animator and chatbox message separately.
9. Check avatar performance rank, Contact counts, PhysBone collision behavior, and viewpoint.

The controller's chatbox output is text with the optional VRChat sound flag. There is no speech synthesis implementation in this milestone.
