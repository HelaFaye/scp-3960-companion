# Unity source overlay

This folder is a source overlay for a VRChat Creator Companion avatar project, not a complete Unity project. It intentionally does not contain ProjectSettings, Packages, Library, a generated FBX, avatar credentials, or a Unity-generated scene.

## Install the editor helper

Copy:

- unity/Assets/Editor/SCP3960HeartbeatSetup.cs

into the target avatar project's:

- Assets/Editor/SCP3960HeartbeatSetup.cs

Open the project using the Unity version supported by the current VRChat SDK. Select the avatar root in the Unity Hierarchy and use **SCP-3960 → Configure Controller Heartbeat** from the menu.

The helper requires an editable custom FX Animator Controller already assigned to the Avatar Descriptor. It will not replace the SDK default controller or overwrite an FX controller asset outside the project's Assets directory.

The helper adds one namespaced FX layer, a local-only Avatar Parameter Driver loop, two 0.5-second clock clips in a reserved SCP3960_Generated subfolder, an empty marker under the avatar Animator, and the unsaved/unsynced ControllerHeartbeat Bool. It requires the Avatar Descriptor and Animator to share the same avatar hierarchy, and refuses to reuse a conflicting non-empty marker. It preserves unrelated FX layers and does not overwrite unrelated clips. See docs/osc-verification.md for the Build & Test and one-client read-only probe procedure.

## Validation boundary

The C# editor helper has not been compiled in Unity in this repository environment. CI validates the Python controller/probe and compiles the Blender Python source only. Actual Unity compilation, Avatar Descriptor integration, Animator preview, Build & Test, and real-client OSC output must be checked in the version-pinned VCC project.
