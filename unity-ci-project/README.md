# Unity Editor import test project

This is a minimal Unity 2022.3.22f1 EditMode test harness, not the production VRChat/VCC avatar project.

The GitHub Actions workflow copies the current `unity/Assets/Editor/SCP3960UnityImport.cs` into the Editor test assembly, downloads the Blender FBX artifact from the same workflow run, and invokes the importer/validator inside Unity.

The test project intentionally does not include the VRChat SDK; it verifies the Unity ModelImporter, generated Humanoid Avatar, Mecanim mappings, imported materials, scale, and hatch animation. VRChat SDK integration and Build & Test remain separate gates.
