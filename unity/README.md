# Unity source overlay

This folder is a source overlay for a VRChat Creator Companion avatar project, not a complete Unity project. It intentionally does not contain ProjectSettings, Packages, Library, a generated FBX, avatar credentials, or a Unity-generated scene.

## Install the editor helper

Copy:

- unity/Assets/Editor/SCP3960HeartbeatSetup.cs

into the target avatar project's:

- Assets/Editor/SCP3960HeartbeatSetup.cs

Open the project using the Unity version supported by the current VRChat SDK. Select the avatar root in the Unity Hierarchy and use **SCP-3960 → Configure Controller Heartbeat** from the menu. When it completes, select the same avatar and run **SCP-3960 → Validate Controller Heartbeat**. The validator is read-only and checks the generated layer, both local-only parameter-driver operations, the alternating state transitions, Expression Parameter flags, marker hierarchy, clip path, and clip duration.

The helper requires an editable custom FX Animator Controller already assigned to the Avatar Descriptor. It will not replace the SDK default controller or overwrite an FX controller asset outside the project's Assets directory.

The helper adds one namespaced FX layer, a local-only Avatar Parameter Driver loop, two 0.5-second clock clips in a reserved SCP3960_Generated subfolder, an empty marker under the avatar Animator, and the unsaved/unsynced ControllerHeartbeat Bool. It requires the Avatar Descriptor and Animator to share the same avatar hierarchy, and refuses to reuse a conflicting non-empty marker. It preserves unrelated FX layers and does not overwrite unrelated clips. See docs/osc-verification.md for the Build & Test and one-client read-only probe procedure.

## Prepare and validate the generated FBX

Copy both Editor tools into the target project's `Assets/Editor/` folder: `SCP3960HeartbeatSetup.cs` and `SCP3960UnityImport.cs`. Copy the approved `scp-3960.fbx` from the Blender CI artifact into the project's `Assets/` folder.

Select the FBX in the Unity Project window and run **SCP-3960 → Prepare Selected FBX Humanoid Mapping**. The tool verifies the expected source bones, then asks for confirmation before changing that selected FBX's ModelImporter settings. It applies an explicit 19-bone HumanDescription mapping from the Blender suffix-based names to Mecanim bones, chooses Humanoid / Create From This Model, enables animation import, and disables Optimize Game Objects to preserve auxiliary transforms.

The tool leaves `Chest_Hatch`, `Cape_01`, `Cape_02`, `Cape_03`, and `Hood_Tip` outside the Humanoid map while retaining them in the transform hierarchy. It does not create a VRC Avatar Descriptor, Expression Parameters asset, FX controller, or complete Unity project.

After reimport, select the FBX again and run **SCP-3960 → Validate Selected FBX Import**. This read-only validator checks Avatar validity, the complete required Mecanim bone set, auxiliary bones and mesh nodes, 0.310 m bounds, T-pose arm alignment, assigned renderer slots, six expected material families, and the imported Chest_Hatch rotation curve. It writes JSON under `Library/SCP3960/` and does not modify the FBX or scene.

An imported FBX model prefab may have a Humanoid Avatar sub-asset without an Animator component. The validator adds an Animator to its hidden, temporary model instance only when needed, assigns the imported valid Humanoid Avatar, enables and rebinds it, then queries Mecanim bones. The temporary instance is destroyed in a `finally` block; the imported model asset and user scene are not changed. The JSON report records whether this fallback was needed.

Open the FBX Rig **Configure** view and inspect Avatar Definition, T-pose, mapped bones, and auxiliary hierarchy manually. Material values in the JSON are an inventory, not proof of visual fidelity in Unity shaders.

## Validation boundary

The C# Editor tools have not been compiled or run in Unity in this repository environment. Python CI includes source-contract tests for the 19-bone mapping and validator coverage, but those tests are not C# compilation or Unity import tests. Actual ModelImporter reimport, Avatar validity, T-pose verification, material inspection, Avatar Descriptor integration, heartbeat Animator preview, Build & Test, and real-client OSC output must be checked in the version-pinned VCC project.


## Unity FBX import tooling

`SCP3960UnityImport.cs` explicitly maps the Blender armature to the 19 available Unity Humanoid bones and offers a read-only imported-FBX validator. Its prepare command requires confirmation and changes only the selected FBX's ModelImporter settings. `SCP3960HeartbeatSetup.cs` separately adds the local-only ControllerHeartbeat FX loop and requires the VRChat SDK packages.

Python source-contract tests compare the mapping with the Blender rig contract. They do not compile C# or execute Unity's ModelImporter/AvatarBuilder.
