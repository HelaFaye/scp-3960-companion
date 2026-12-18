# Unity / VRChat SDK3 avatar setup

This is an integration checklist, not a generated Unity project. It assumes the Blender builder has
been run and the mesh, rig, and chest hatch action have been inspected in Blender first.

## 1. Export and import

1. In Blender, select the model root and its children, then export FBX with **Selected Objects**,
   **Apply Transform**, **Apply Scalings: FBX All**, and **Add Leaf Bones** disabled.
2. Export at scale \`1.00\`. Keep the scene unit system metric. The target assembled height is
   \`0.310 m\`; measure the evaluated armature/mesh bounds after modifiers before export.
3. In Unity, set the model's Rig **Animation Type** to \`Humanoid\`. Open **Configure** and inspect
   every mapped bone. The source armature's cape and hood-tip bones should remain unmapped.
4. Confirm a valid humanoid T-pose in the Avatar Definition workflow. The generated pose is an
   A-pose; correct it in Unity if the humanoid checker requires it.
5. Set the VRC Avatar Descriptor View Position to \`(0.0, 0.270, -0.028)\` only after confirming the
   imported axis orientation and actual head position. Blender is Z-up; Unity is Y-up.

## 2. PhysBones

Add a \`VRC PhysBone\` to the cape chain rooted at \`Cape_01\`, using \`Cape_02\` and \`Cape_03\` as
children. The handoff's starting values are:

| Property | Starting value |
|---|---:|
| Pull | \`0.25\` |
| Spring | \`0.45\` |
| Gravity | \`0.15\` |

Add a second \`VRC PhysBone\` to \`Hood_Tip\`:

| Property | Starting value |
|---|---:|
| Pull | \`0.40\` |
| Spring | \`0.60\` |

These values are tuning starting points, not performance-qualified settings. Test locally with
PhysBone grab/pose preview and check that the cape does not clip through the pelvis, greaves, or
floor. VRChat's current Creator documentation describes PhysBones as secondary motion for avatar
bones and recommends testing in the SDK sample workflow:
<https://creators.vrchat.com/common-components/physbones/>.

## 3. Contact receivers and parameters

Create four receiver GameObjects under the avatar root, then add \`VRC Contact Receiver\` components.
The names and OSC parameter identifiers are part of the Python controller's public contract:

| GameObject | Parameter | Receiver type | Shape | Collision tags |
|---|---|---|---|---|
| \`Sensor_Front\` | \`FollowFront\` | Proximity | Sphere | \`Torso\` |
| \`Sensor_Left\` | \`FollowLeft\` | Proximity | Sphere | \`Torso\` |
| \`Sensor_Right\` | \`FollowRight\` | Proximity | Sphere | \`Torso\` |
| \`Sensor_HeadPat\` | \`HeadPat\` | Constant | Sphere | \`Hand\`, \`Finger\` |

The handoff proposed the following raw local offsets and radii:

| GameObject | Offset | Radius |
|---|---|---:|
| \`Sensor_Front\` | \`(0, 0.20, 1.60)\` | \`2.0\` |
| \`Sensor_Left\` | \`(-1.20, 0.20, 1.10)\` | \`1.8\` |
| \`Sensor_Right\` | \`(1.20, 0.20, 1.10)\` | \`1.8\` |
| \`Sensor_HeadPat\` | \`(0, 0.29, 0.00)\` | \`0.08\` |

**Do not apply the front/left/right values unchanged without calibration.** Those positions and
radii are meter-scale values, while the character's stated full height is only \`0.310 m\`. They
would place very large contact volumes far outside the mesh. The head-pat sphere is on a
character-relative scale. Calibrate the three proximity receivers in Unity against real sender
avatars and verify that the output ranges behave as intended before enabling movement. VRChat
Contact Receivers use the closest contact to produce a \`0.0–1.0\` Proximity float; Constant receivers
set a parameter while a matching contact is present:
<https://creators.vrchat.com/common-components/contacts/>.

The chest hatch animation should be exposed as an Animator bool or equivalent FX layer parameter
named \`ChestHatchOpen\`. Trigger the closed/open animation states from this parameter. This repository
provides the Blender door object and a simple closed-open-closed action; it does not yet generate a
Unity Animator Controller.

## 4. OSC parameter output

The controller listens for the following values on VRChat's OSC **outgoing** port:

| Avatar parameter | Type | Direction | Meaning |
|---|---|---|---|
| \`FollowFront\` | Float | VRChat → controller | Front proximity \`0.0–1.0\` |
| \`FollowLeft\` | Float | VRChat → controller | Left proximity \`0.0–1.0\` |
| \`FollowRight\` | Float | VRChat → controller | Right proximity \`0.0–1.0\` |
| \`HeadPat\` | Bool | VRChat → controller | Head-pat contact state |
| \`ChestHatchOpen\` | Bool | VRChat → controller | Hatch animation state |
| \`HoodWiggle\` | Bool | controller → VRChat | Brief hood-wiggle animation trigger |

VRChat generates an OSC config for a published avatar. Confirm that the five sensor parameters
are configured for **output** and are sent to \`/avatar/parameters/<name>\`. \`HoodWiggle\` is an
incoming avatar parameter controlled by the bot. Add it to the FX Animator and expose it as a Bool
parameter. Avatar parameter OSC config files support input and output addresses/types:
<https://docs.vrchat.com/docs/osc-avatar-parameters>.

Default ports are \`9000\` (VRChat receives from the controller) and \`9001\` (controller receives
from VRChat). VRChat's command-line option is \`--osc=9000:127.0.0.1:9001\`:
<https://docs.vrchat.com/docs/osc-overview>.

## 5. Verification sequence

1. Load the avatar in a private test instance with OSC enabled.
2. Confirm the OSC output values change when the corresponding sender enters each contact volume.
3. Start the controller in dry-run mode first; then use the live controller with one bot and keep
   the VRChat window visible.
4. Verify head-pat edge handling: one rising event sends \`HoodWiggle=true\`, and release sends
   \`HoodWiggle=false\`.
5. Verify proximity timeout: when sensor output stops, the controller sends zero to all axes
   within \`sensor_timeout_s\`.
6. Verify the chest hatch Animator state and chatbox message separately.
7. Check avatar performance rank, contact counts, PhysBone collision behavior, and first-person
   viewpoint before publishing.

The controller's chatbox output is text with the optional VRChat sound flag. There is no speech
synthesis implementation in this milestone.
