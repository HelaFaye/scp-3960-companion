from __future__ import annotations

import json
import re
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
UNITY_IMPORT_TOOL = ROOT / "unity" / "Assets" / "Editor" / "SCP3960UnityImport.cs"
BLENDER_BUILDER = ROOT / "blender" / "scp_3960_builder.py"

EXPECTED_HUMANOID_MAPPING = {
    "Hips": "Hips",
    "Spine": "Spine",
    "Chest": "Chest",
    "Neck": "Neck",
    "Head": "Head",
    "LeftShoulder": "Shoulder_L",
    "LeftUpperArm": "UpperArm_L",
    "LeftLowerArm": "LowerArm_L",
    "LeftHand": "Hand_L",
    "RightShoulder": "Shoulder_R",
    "RightUpperArm": "UpperArm_R",
    "RightLowerArm": "LowerArm_R",
    "RightHand": "Hand_R",
    "LeftUpperLeg": "UpperLeg_L",
    "LeftLowerLeg": "LowerLeg_L",
    "LeftFoot": "Foot_L",
    "RightUpperLeg": "UpperLeg_R",
    "RightLowerLeg": "LowerLeg_R",
    "RightFoot": "Foot_R",
}

EXPECTED_SECONDARY_BONES = {
    "Chest_Hatch",
    "Cape_01",
    "Cape_02",
    "Cape_03",
    "Hood_Tip",
}

EXPECTED_MATERIALS = {
    "Mat_Armor_Polycarbonate",
    "Mat_Hood_Cape_Fabric",
    "Mat_Joint_Aluminum",
    "Mat_Face_Void",
    "Mat_Eye_Glow",
    "Mat_Thaumaturgic_Runes",
}


class UnityImportContractTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.unity_source = UNITY_IMPORT_TOOL.read_text(encoding="utf-8")
        cls.blender_source = BLENDER_BUILDER.read_text(encoding="utf-8")

    def test_explicit_humanoid_mapping_matches_blender_armature(self) -> None:
        pairs = re.findall(
            r'new BoneMapping\(HumanBodyBones\.(\w+), "([^"]+)"\)',
            self.unity_source,
        )
        mapping = dict(pairs)
        self.assertEqual(mapping, EXPECTED_HUMANOID_MAPPING)
        self.assertEqual(len(pairs), len(EXPECTED_HUMANOID_MAPPING))

        for source_bone in mapping.values():
            if source_bone.endswith(("_L", "_R")):
                base = source_bone[:-2]
                self.assertIn(f"{base}_{{side}}", self.blender_source)
            else:
                self.assertIn(f'"{source_bone}"', self.blender_source)

    def test_secondary_bones_are_preserved_but_not_mapped_to_humanoid(self) -> None:
        match = re.search(
            r"RequiredSecondaryBones\s*=\s*\{(.*?)\};",
            self.unity_source,
            re.DOTALL,
        )
        self.assertIsNotNone(match)
        secondary = set(re.findall(r'"([^"]+)"', match.group(1)))
        self.assertEqual(secondary, EXPECTED_SECONDARY_BONES)

        humanoid_source_names = set(EXPECTED_HUMANOID_MAPPING.values())
        self.assertTrue(secondary.isdisjoint(humanoid_source_names))
        for bone in EXPECTED_SECONDARY_BONES:
            self.assertIn(f'"{bone}"', self.blender_source)

    def test_prepare_step_uses_confirmed_humanoid_import_settings(self) -> None:
        self.assertIn("ModelImporterAnimationType.Human", self.unity_source)
        self.assertIn("ModelImporterAvatarSetup.CreateFromThisModel", self.unity_source)
        self.assertIn("importer.optimizeGameObjects = false", self.unity_source)
        self.assertIn("importer.importAnimation = true", self.unity_source)
        self.assertIn("importer.humanDescription = description", self.unity_source)
        self.assertIn("importer.SaveAndReimport()", self.unity_source)
        self.assertIn("EditorUtility.DisplayDialog(", self.unity_source)
        self.assertIn("HumanTrait.RequiredBone", self.unity_source)

    def test_read_only_validation_contract_covers_imported_asset(self) -> None:
        required_checks = (
            "humanoid_avatar_generated",
            "required_humanoid_bones_mapped",
            "unity_required_humanoid_bone_set",
            "secondary_bones_preserved",
            "expected_mesh_nodes_preserved",
            "model_height_preserved",
            "t_pose_arm_alignment",
            "renderer_material_slots_assigned",
            "expected_materials_imported",
            "hatch_animation_curve_imported",
        )
        for check_name in required_checks:
            self.assertIn(f'"{check_name}"', self.unity_source)

        report_builder = self.unity_source.split(
            "private static ImportReport BuildReport", 1
        )[1].split("private static string[] MissingRequiredHumanNames", 1)[0]
        self.assertNotIn("SaveAndReimport", report_builder)
        self.assertIn("AnimationUtility.GetCurveBindings", report_builder)
        self.assertIn('Path.Combine(projectRoot, "Library", "SCP3960")', self.unity_source)

    def test_validator_supplies_animator_on_disposable_fbx_instance(self) -> None:
        report_builder = self.unity_source.split(
            "private static ImportReport BuildReport", 1
        )[1].split("private static string[] MissingRequiredHumanNames", 1)[0]

        self.assertIn(
            "instance.GetComponentInChildren<Animator>(true)", report_builder
        )
        self.assertRegex(
            report_builder,
            r"if\s*\(animator\s*==\s*null\)\s*"
            r"\{[^}]*instance\.AddComponent<Animator>\(\)",
        )
        self.assertIn("report.animatorComponentAddedForValidation = true;", report_builder)
        self.assertIn("animator.enabled = true;", report_builder)
        self.assertIn("animator.avatar = avatar;", report_builder)
        self.assertIn("animator.Rebind();", report_builder)
        self.assertIn("public bool animatorComponentAddedForValidation;", self.unity_source)
        self.assertIn("public string validationAnimatorObjectName;", self.unity_source)
        self.assertIn("UnityEngine.Object.DestroyImmediate(instance);", report_builder)

        self.assertLess(
            report_builder.index("instance.AddComponent<Animator>()"),
            report_builder.index("animator.avatar = avatar;"),
        )

    def test_noninteractive_import_and_json_api_are_available_for_unity_ci(self) -> None:
        self.assertIn("public static bool TryPrepareFbxImport(", self.unity_source)
        self.assertIn("public static string ValidateFbxImportJson(", self.unity_source)
        prepare = self.unity_source.split(
            "public static bool TryPrepareFbxImport", 1
        )[1].split('[MenuItem("SCP-3960/Validate Selected FBX Import")]', 1)[0]
        self.assertIn('assetPath.StartsWith("Assets/"', prepare)
        self.assertIn("importer.SaveAndReimport()", prepare)
        self.assertNotIn("EditorUtility.DisplayDialog", prepare)
        self.assertIn("JsonUtility.ToJson(BuildReport(assetPath), true)", self.unity_source)

    def test_unity_ci_project_is_pinned_and_uses_editmode_test_assembly(self) -> None:
        project_version = (ROOT / "unity-ci-project" / "ProjectSettings" / "ProjectVersion.txt")
        manifest = json.loads(
            (ROOT / "unity-ci-project" / "Packages" / "manifest.json").read_text(
                encoding="utf-8"
            )
        )
        assembly = json.loads(
            (
                ROOT
                / "unity-ci-project"
                / "Assets"
                / "Tests"
                / "Editor"
                / "SCP3960UnityImport.EditorTests.asmdef"
            ).read_text(encoding="utf-8")
        )
        editor_test_source = (
            ROOT
            / "unity-ci-project"
            / "Assets"
            / "Tests"
            / "Editor"
            / "SCP3960UnityImportEditorTests.cs"
        ).read_text(encoding="utf-8")
        self.assertIn("m_EditorVersion: 2022.3.22f1", project_version.read_text(encoding="utf-8"))
        self.assertEqual(manifest["dependencies"]["com.unity.test-framework"], "1.1.33")
        self.assertIn("TestAssemblies", assembly["optionalUnityReferences"])
        self.assertIn("Editor", assembly["includePlatforms"])
        self.assertIn("Path.Combine(", editor_test_source)
        self.assertIn(
            'Application.dataPath, "SCP3960", "scp-3960.fbx");',
            editor_test_source,
        )
        self.assertIn("Path.GetDirectoryName(Application.dataPath)", editor_test_source)
        self.assertIn('Path.Combine(projectRoot, "Library", "SCP3960")', editor_test_source)

    def test_workflow_has_secret_gated_actual_unity_editor_import_job(self) -> None:
        workflow = (ROOT / ".github" / "workflows" / "ci.yml").read_text(encoding="utf-8")
        self.assertIn("unity-license-check:", workflow)
        self.assertIn("unity-editor-import:", workflow)
        self.assertIn("needs.unity-license-check.outputs.available == 'true'", workflow)
        self.assertIn("unityVersion: 2022.3.22f1", workflow)
        self.assertIn("game-ci/unity-test-runner@v4", workflow)
        self.assertIn("name: scp3960-blender-acceptance", workflow)

    def test_material_inventory_matches_blender_material_contract(self) -> None:
        for material_name in EXPECTED_MATERIALS:
            self.assertIn(f'"{material_name}"', self.unity_source)
            self.assertIn(f'"{material_name}"', self.blender_source)


if __name__ == "__main__":
    unittest.main()
