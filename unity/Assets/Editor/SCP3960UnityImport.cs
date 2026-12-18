// SPDX-License-Identifier: CC-BY-SA-3.0
#if UNITY_EDITOR
using System;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using UnityEditor;
using UnityEditor.Animations;
using UnityEngine;

namespace SCP3960.EditorTools
{
    /// <summary>
    /// Explicitly maps the SCP-3960 armature to Unity's Humanoid bone names, then
    /// validates the imported FBX without modifying the source model.
    ///
    /// Select the generated FBX in the Project window:
    ///   SCP-3960 / Prepare Selected FBX Humanoid Mapping
    ///   SCP-3960 / Validate Selected FBX Import
    /// </summary>
    public static class SCP3960UnityImport
    {
        private const float TargetHeightMeters = 0.310f;
        private const float HeightToleranceMeters = 0.002f;
        private const float TPoseVerticalToleranceMeters = 0.002f;
        private const string BodyObjectName = "SCP_3960_Mesh";
        private const string CapeObjectName = "Cape";
        private const string HatchObjectName = "Chest_Hatch_Door";

        private sealed class BoneMapping
        {
            public readonly HumanBodyBones HumanBone;
            public readonly string SourceBone;

            public BoneMapping(HumanBodyBones humanBone, string sourceBone)
            {
                HumanBone = humanBone;
                SourceBone = sourceBone;
            }
        }

        // The Blender source armature uses suffixes _L/_R. These explicit mappings
        // avoid relying on Unity's name-based auto-mapping heuristics.
        private static readonly BoneMapping[] HumanoidMappings =
        {
            new BoneMapping(HumanBodyBones.Hips, "Hips"),
            new BoneMapping(HumanBodyBones.Spine, "Spine"),
            new BoneMapping(HumanBodyBones.Chest, "Chest"),
            new BoneMapping(HumanBodyBones.Neck, "Neck"),
            new BoneMapping(HumanBodyBones.Head, "Head"),
            new BoneMapping(HumanBodyBones.LeftShoulder, "Shoulder_L"),
            new BoneMapping(HumanBodyBones.LeftUpperArm, "UpperArm_L"),
            new BoneMapping(HumanBodyBones.LeftLowerArm, "LowerArm_L"),
            new BoneMapping(HumanBodyBones.LeftHand, "Hand_L"),
            new BoneMapping(HumanBodyBones.RightShoulder, "Shoulder_R"),
            new BoneMapping(HumanBodyBones.RightUpperArm, "UpperArm_R"),
            new BoneMapping(HumanBodyBones.RightLowerArm, "LowerArm_R"),
            new BoneMapping(HumanBodyBones.RightHand, "Hand_R"),
            new BoneMapping(HumanBodyBones.LeftUpperLeg, "UpperLeg_L"),
            new BoneMapping(HumanBodyBones.LeftLowerLeg, "LowerLeg_L"),
            new BoneMapping(HumanBodyBones.LeftFoot, "Foot_L"),
            new BoneMapping(HumanBodyBones.RightUpperLeg, "UpperLeg_R"),
            new BoneMapping(HumanBodyBones.RightLowerLeg, "LowerLeg_R"),
            new BoneMapping(HumanBodyBones.RightFoot, "Foot_R"),
        };

        private static readonly string[] RequiredSecondaryBones =
        {
            "Chest_Hatch", "Cape_01", "Cape_02", "Cape_03", "Hood_Tip"
        };

        private static readonly string[] ExpectedMaterials =
        {
            "Mat_Armor_Polycarbonate",
            "Mat_Hood_Cape_Fabric",
            "Mat_Joint_Aluminum",
            "Mat_Face_Void",
            "Mat_Eye_Glow",
            "Mat_Thaumaturgic_Runes",
        };

        [Serializable]
        private sealed class CheckRecord
        {
            public string name;
            public bool passed;
            public string detail;
        }

        [Serializable]
        private sealed class MaterialRecord
        {
            public string name;
            public string shader;
            public bool hasBaseColor;
            public string baseColorRgba;
            public bool hasMetallic;
            public float metallic;
            public bool hasSmoothness;
            public float smoothness;
            public bool hasEmission;
            public string emissionRgba;
        }

        [Serializable]
        private sealed class ImportReport
        {
            public string unityVersion;
            public string fbxPath;
            public string importerAnimationType;
            public string importerAvatarSetup;
            public bool optimizeGameObjects;
            public string avatarName;
            public bool avatarIsValid;
            public bool avatarIsHuman;
            public bool animatorComponentAddedForValidation;
            public string validationAnimatorObjectName;
            public float measuredHeightMeters;
            public float targetHeightMeters;
            public float maximumTPoseVerticalDeltaMeters;
            public int rendererCount;
            public int materialSlotCount;
            public string[] importedObjectNames;
            public string[] importedSecondaryBones;
            public string[] importedAnimationClips;
            public MaterialRecord[] materials;
            public CheckRecord[] checks;
            public int passedChecks;
            public int failedChecks;
            public string result;
        }

        [MenuItem("SCP-3960/Prepare Selected FBX Humanoid Mapping")]
        private static void PrepareSelectedFbxHumanoidMapping()
        {
            string assetPath = GetSelectedFbxPath();
            if (string.IsNullOrEmpty(assetPath))
            {
                Fail("Select the generated SCP-3960 FBX in the Project window first.");
                return;
            }

            string confirmation =
                "This changes Rig import settings on the selected FBX only. It will set the " +
                "Animation Type to Humanoid, apply the explicit SCP-3960 bone map, preserve " +
                "the full transform hierarchy (including cape and hatch bones), and reimport " +
                "the model. Existing custom mapping for this FBX will be replaced. Continue?";
            if (!EditorUtility.DisplayDialog(
                    "Prepare SCP-3960 Humanoid Import",
                    confirmation,
                    "Apply Mapping",
                    "Cancel"))
            {
                return;
            }

            if (!TryPrepareFbxImport(assetPath, out string errorMessage))
            {
                Fail(errorMessage);
                return;
            }

            Debug.Log("[SCP-3960] Applied explicit Humanoid mapping and reimported " + assetPath);
            EditorUtility.DisplayDialog(
                "SCP-3960 Humanoid Mapping Applied",
                "Unity has reimported the selected FBX. Run SCP-3960 / Validate Selected FBX " +
                "Import next. This operation does not create a VRC Avatar Descriptor or " +
                "qualify the avatar for VRChat.",
                "OK");
        }

        /// <summary>
        /// Applies the SCP-3960 Humanoid mapping to an FBX under Assets.
        /// This non-interactive entry point is also used by the version-pinned Unity CI test.
        /// </summary>
        public static bool TryPrepareFbxImport(string assetPath, out string errorMessage)
        {
            errorMessage = null;
            if (string.IsNullOrWhiteSpace(assetPath) ||
                !assetPath.StartsWith("Assets/", StringComparison.Ordinal) ||
                !string.Equals(Path.GetExtension(assetPath), ".fbx",
                    StringComparison.OrdinalIgnoreCase))
            {
                errorMessage = "The model path must be an FBX inside this Unity project's Assets folder.";
                return false;
            }

            var importer = AssetImporter.GetAtPath(assetPath) as ModelImporter;
            GameObject model = AssetDatabase.LoadAssetAtPath<GameObject>(assetPath);
            if (importer == null || model == null)
            {
                errorMessage = "Unity could not load " + assetPath + " as a ModelImporter asset.";
                return false;
            }

            HashSet<string> sourceNames = new HashSet<string>(
                model.GetComponentsInChildren<Transform>(true).Select(item => item.name),
                StringComparer.Ordinal);
            string[] missingSourceBones = HumanoidMappings
                .Select(item => item.SourceBone)
                .Concat(RequiredSecondaryBones)
                .Where(name => !sourceNames.Contains(name))
                .Distinct()
                .OrderBy(name => name, StringComparer.Ordinal)
                .ToArray();

            if (missingSourceBones.Length > 0)
            {
                errorMessage =
                    "The FBX does not contain the expected SCP-3960 rig nodes: " +
                    string.Join(", ", missingSourceBones) + ". No importer settings were changed.";
                return false;
            }

            string[] missingRequiredMappings = MissingRequiredHumanNames(
                HumanoidMappings.Select(item => HumanTrait.BoneName[(int)item.HumanBone]));
            if (missingRequiredMappings.Length > 0)
            {
                errorMessage =
                    "The explicit mapping does not cover Unity's required Humanoid bones: " +
                    string.Join(", ", missingRequiredMappings) + ".";
                return false;
            }

            try
            {
                HumanDescription description = importer.humanDescription;
                description.human = BuildHumanBones();
                description.skeleton = BuildSkeleton(model.transform);
                description.armStretch = 0.05f;
                description.legStretch = 0.05f;
                description.upperArmTwist = 0.5f;
                description.lowerArmTwist = 0.5f;
                description.upperLegTwist = 0.5f;
                description.lowerLegTwist = 0.5f;
                description.feetSpacing = 0.0f;
                description.hasTranslationDoF = false;

                importer.animationType = ModelImporterAnimationType.Human;
                importer.avatarSetup = ModelImporterAvatarSetup.CreateFromThisModel;
                importer.importAnimation = true;
                importer.optimizeGameObjects = false;
                importer.humanDescription = description;
                importer.SaveAndReimport();
                AssetDatabase.Refresh();
                return true;
            }
            catch (Exception exception)
            {
                Debug.LogException(exception);
                errorMessage = "Unity could not apply the Humanoid import settings: " +
                               exception.Message;
                return false;
            }
        }

        /// <summary>
        /// Runs the read-only FBX acceptance checks and returns their JSON report.
        /// </summary>
        public static string ValidateFbxImportJson(string assetPath)
        {
            return JsonUtility.ToJson(BuildReport(assetPath), true);
        }

        [MenuItem("SCP-3960/Validate Selected FBX Import")]
        private static void ValidateSelectedFbxImport()
        {
            string assetPath = GetSelectedFbxPath();
            if (string.IsNullOrEmpty(assetPath))
            {
                Fail("Select the generated SCP-3960 FBX in the Project window first.");
                return;
            }

            try
            {
                ImportReport report = BuildReport(assetPath);
                string reportPath = WriteReport(assetPath, report);
                Debug.Log(
                    "[SCP-3960] Unity FBX import validation: " + report.result +
                    " (" + report.passedChecks + " passed, " + report.failedChecks +
                    " failed). Report: " + reportPath);

                string message =
                    report.result + ": " + report.passedChecks + " passed, " +
                    report.failedChecks + " failed.\n\n" +
                    "Measured height: " + report.measuredHeightMeters.ToString("F6") + " m\n" +
                    "Unity: " + report.unityVersion + "\n\n" +
                    "JSON report: " + reportPath;
                EditorUtility.DisplayDialog("SCP-3960 Unity FBX Validation", message, "OK");
            }
            catch (Exception exception)
            {
                Debug.LogException(exception);
                Fail("Unity FBX validation could not complete: " + exception.Message);
            }
        }

        private static ImportReport BuildReport(string assetPath)
        {
            var report = new ImportReport
            {
                unityVersion = Application.unityVersion,
                fbxPath = assetPath,
                targetHeightMeters = TargetHeightMeters,
                importedObjectNames = Array.Empty<string>(),
                importedSecondaryBones = Array.Empty<string>(),
                importedAnimationClips = Array.Empty<string>(),
                materials = Array.Empty<MaterialRecord>(),
                checks = Array.Empty<CheckRecord>(),
            };
            var checks = new List<CheckRecord>();

            void Check(string name, bool passed, string detail)
            {
                checks.Add(new CheckRecord { name = name, passed = passed, detail = detail });
            }

            var importer = AssetImporter.GetAtPath(assetPath) as ModelImporter;
            GameObject model = AssetDatabase.LoadAssetAtPath<GameObject>(assetPath);
            Check("fbx_model_imported", importer != null && model != null,
                "The selected path resolves to a ModelImporter and model prefab.");
            if (importer == null || model == null)
            {
                return FinalizeReport(report, checks);
            }

            report.importerAnimationType = importer.animationType.ToString();
            report.importerAvatarSetup = importer.avatarSetup.ToString();
            report.optimizeGameObjects = importer.optimizeGameObjects;
            Check("humanoid_import_settings",
                importer.animationType == ModelImporterAnimationType.Human &&
                importer.avatarSetup == ModelImporterAvatarSetup.CreateFromThisModel,
                "Animation Type is " + importer.animationType + "; Avatar Setup is " +
                importer.avatarSetup + ".");

            Check("full_transform_hierarchy_preserved", !importer.optimizeGameObjects,
                "Optimize Game Objects is " + importer.optimizeGameObjects +
                "; custom hatch, cape, and hood bones must remain addressable.");

            var assets = AssetDatabase.LoadAllAssetsAtPath(assetPath);
            Avatar avatar = assets.OfType<Avatar>().FirstOrDefault(item => item.isHuman) ??
                            assets.OfType<Avatar>().FirstOrDefault();
            report.avatarName = avatar != null ? avatar.name : null;
            report.avatarIsValid = avatar != null && avatar.isValid;
            report.avatarIsHuman = avatar != null && avatar.isHuman;
            Check("humanoid_avatar_generated",
                report.avatarIsValid && report.avatarIsHuman,
                avatar == null
                    ? "No Avatar sub-asset was imported."
                    : "Avatar " + avatar.name + ": isValid=" + avatar.isValid +
                      ", isHuman=" + avatar.isHuman + ".");

            GameObject instance = null;
            try
            {
                instance = PrefabUtility.InstantiatePrefab(model) as GameObject;
                if (instance == null)
                {
                    instance = UnityEngine.Object.Instantiate(model);
                }
                instance.hideFlags = HideFlags.HideAndDontSave;

                Transform[] transforms = instance.GetComponentsInChildren<Transform>(true);
                HashSet<string> objectNames = new HashSet<string>(
                    transforms.Select(item => item.name), StringComparer.Ordinal);
                report.importedObjectNames = objectNames.OrderBy(
                    name => name, StringComparer.Ordinal).ToArray();

                report.importedSecondaryBones = RequiredSecondaryBones
                    .Where(objectNames.Contains)
                    .OrderBy(name => name, StringComparer.Ordinal)
                    .ToArray();
                string[] missingSecondary = RequiredSecondaryBones
                    .Where(name => !objectNames.Contains(name)).ToArray();
                Check("secondary_bones_preserved", missingSecondary.Length == 0,
                    missingSecondary.Length == 0
                        ? "Chest_Hatch, Cape_01..03, and Hood_Tip remain in the imported hierarchy."
                        : "Missing hierarchy nodes: " + string.Join(", ", missingSecondary) + ".");

                Check("expected_mesh_nodes_preserved",
                    objectNames.Contains(BodyObjectName) &&
                    objectNames.Contains(CapeObjectName) &&
                    objectNames.Contains(HatchObjectName),
                    "Body=" + objectNames.Contains(BodyObjectName) +
                    ", cape=" + objectNames.Contains(CapeObjectName) +
                    ", hatch door=" + objectNames.Contains(HatchObjectName) + ".");

                // An imported FBX prefab can contain a rig and Avatar sub-asset without
                // containing an Animator component. GetBoneTransform is an Animator API,
                // so attach one only to this disposable instance when the prefab has none.
                // Never add components to the imported model asset or a user scene object.
                Animator animator = instance.GetComponentInChildren<Animator>(true);
                if (animator == null)
                {
                    animator = instance.AddComponent<Animator>();
                    report.animatorComponentAddedForValidation = true;
                }
                report.validationAnimatorObjectName = animator.gameObject.name;

                bool canQueryHumanoid = avatar != null && avatar.isValid && avatar.isHuman;
                if (canQueryHumanoid)
                {
                    // Configure and rebind the temporary Animator before querying Mecanim bones.
                    animator.enabled = true;
                    animator.avatar = avatar;
                    animator.Rebind();
                }
                var missingHumanoidBones = new List<string>();
                if (canQueryHumanoid)
                {
                    foreach (BoneMapping mapping in HumanoidMappings)
                    {
                        Transform bone = animator.GetBoneTransform(mapping.HumanBone);
                        if (bone == null)
                        {
                            missingHumanoidBones.Add(mapping.HumanBone.ToString());
                        }
                    }
                }
                else
                {
                    missingHumanoidBones.Add("Animator or valid Humanoid Avatar unavailable");
                }
                Check("required_humanoid_bones_mapped",
                    missingHumanoidBones.Count == 0,
                    missingHumanoidBones.Count == 0
                        ? "All 19 configured Mecanim bone mappings resolve to imported transforms."
                        : "Missing mappings: " + string.Join(", ", missingHumanoidBones) + ".");

                var requiredHumanBonesMissing = new List<string>();
                if (canQueryHumanoid)
                {
                    for (int boneIndex = 0; boneIndex < HumanTrait.BoneCount; boneIndex++)
                    {
                        if (!HumanTrait.RequiredBone(boneIndex))
                        {
                            continue;
                        }

                        Transform requiredBone = animator.GetBoneTransform(
                            (HumanBodyBones)boneIndex);
                        if (requiredBone == null)
                        {
                            requiredHumanBonesMissing.Add(HumanTrait.BoneName[boneIndex]);
                        }
                    }
                }
                Check("unity_required_humanoid_bone_set",
                    canQueryHumanoid && requiredHumanBonesMissing.Count == 0,
                    requiredHumanBonesMissing.Count == 0
                        ? "Unity's complete required Mecanim bone set resolves."
                        : "Missing Unity-required bones: " +
                          string.Join(", ", requiredHumanBonesMissing) + ".");

                report.maximumTPoseVerticalDeltaMeters = float.PositiveInfinity;
                if (canQueryHumanoid)
                {
                    report.maximumTPoseVerticalDeltaMeters = MeasureTPoseVerticalDelta(animator);
                }
                Check("t_pose_arm_alignment",
                    canQueryHumanoid &&
                    report.maximumTPoseVerticalDeltaMeters <= TPoseVerticalToleranceMeters,
                    "Maximum shoulder/arm/elbow/hand vertical delta is " +
                    report.maximumTPoseVerticalDeltaMeters.ToString("F6") +
                    " m; tolerance is " + TPoseVerticalToleranceMeters.ToString("F3") + " m.");

                Renderer[] renderers = instance.GetComponentsInChildren<Renderer>(true);
                report.rendererCount = renderers.Length;
                Bounds bounds = new Bounds(instance.transform.position, Vector3.zero);
                bool hasBounds = false;
                var foundMaterials = new Dictionary<string, Material>(StringComparer.Ordinal);
                int materialSlots = 0;
                bool allSlotsAssigned = true;
                foreach (Renderer renderer in renderers)
                {
                    if (!hasBounds)
                    {
                        bounds = renderer.bounds;
                        hasBounds = true;
                    }
                    else
                    {
                        bounds.Encapsulate(renderer.bounds);
                    }

                    foreach (Material material in renderer.sharedMaterials)
                    {
                        materialSlots++;
                        if (material == null)
                        {
                            allSlotsAssigned = false;
                            continue;
                        }
                        foundMaterials[material.name] = material;
                    }
                }

                report.materialSlotCount = materialSlots;
                report.measuredHeightMeters = hasBounds ? bounds.size.y : 0.0f;
                Check("renderer_geometry_present", renderers.Length > 0 && hasBounds,
                    "Imported Renderer count=" + renderers.Length + ".");
                Check("model_height_preserved",
                    hasBounds &&
                    Mathf.Abs(report.measuredHeightMeters - TargetHeightMeters) <=
                    HeightToleranceMeters,
                    "Imported bounds height=" + report.measuredHeightMeters.ToString("F6") +
                    " m; target=" + TargetHeightMeters.ToString("F3") +
                    " m ±" + HeightToleranceMeters.ToString("F3") + " m.");
                Check("renderer_material_slots_assigned",
                    materialSlots > 0 && allSlotsAssigned,
                    "Material slots=" + materialSlots + "; all slots assigned=" +
                    allSlotsAssigned + ".");

                report.materials = foundMaterials.Values
                    .OrderBy(item => item.name, StringComparer.Ordinal)
                    .Select(CreateMaterialRecord)
                    .ToArray();
                string[] missingMaterials = ExpectedMaterials
                    .Where(expected => !foundMaterials.Keys.Any(
                        actual => actual.IndexOf(expected, StringComparison.OrdinalIgnoreCase) >= 0))
                    .ToArray();
                Check("expected_materials_imported",
                    missingMaterials.Length == 0,
                    missingMaterials.Length == 0
                        ? "All six source material families were imported."
                        : "Missing material names: " + string.Join(", ", missingMaterials) + ".");
            }
            finally
            {
                if (instance != null)
                {
                    UnityEngine.Object.DestroyImmediate(instance);
                }
            }

            AnimationClip[] clips = assets.OfType<AnimationClip>()
                .Where(clip => clip != null && clip.length > 0.05f &&
                               !clip.name.StartsWith("__preview__", StringComparison.OrdinalIgnoreCase))
                .ToArray();
            report.importedAnimationClips = clips.Select(clip => clip.name)
                .OrderBy(name => name, StringComparer.Ordinal).ToArray();
            bool hatchCurveFound = clips.Any(clip =>
                AnimationUtility.GetCurveBindings(clip).Any(binding =>
                    binding.path.IndexOf("Chest_Hatch", StringComparison.OrdinalIgnoreCase) >= 0 &&
                    binding.propertyName.IndexOf("rotation", StringComparison.OrdinalIgnoreCase) >= 0));
            Check("hatch_animation_curve_imported", hatchCurveFound,
                "Imported clips=" + string.Join(", ", report.importedAnimationClips) +
                "; Chest_Hatch rotation curve found=" + hatchCurveFound + ".");

            return FinalizeReport(report, checks);
        }

        private static string[] MissingRequiredHumanNames(IEnumerable<string> mappedNames)
        {
            var mapped = new HashSet<string>(mappedNames, StringComparer.Ordinal);
            return Enumerable.Range(0, HumanTrait.BoneCount)
                .Where(index => HumanTrait.RequiredBone(index))
                .Select(index => HumanTrait.BoneName[index])
                .Where(name => !mapped.Contains(name))
                .ToArray();
        }

        private static HumanBone[] BuildHumanBones()
        {
            return HumanoidMappings.Select(mapping => new HumanBone
            {
                humanName = HumanTrait.BoneName[(int)mapping.HumanBone],
                boneName = mapping.SourceBone,
                limit = new HumanLimit { useDefaultValues = true },
            }).ToArray();
        }

        private static SkeletonBone[] BuildSkeleton(Transform root)
        {
            return root.GetComponentsInChildren<Transform>(true)
                .Select(transform => new SkeletonBone
                {
                    name = transform.name,
                    position = transform.localPosition,
                    rotation = transform.localRotation,
                    scale = transform.localScale,
                })
                .ToArray();
        }

        private static float MeasureTPoseVerticalDelta(Animator animator)
        {
            HumanBodyBones[,] chains =
            {
                {
                    HumanBodyBones.LeftShoulder,
                    HumanBodyBones.LeftUpperArm,
                    HumanBodyBones.LeftLowerArm,
                    HumanBodyBones.LeftHand,
                },
                {
                    HumanBodyBones.RightShoulder,
                    HumanBodyBones.RightUpperArm,
                    HumanBodyBones.RightLowerArm,
                    HumanBodyBones.RightHand,
                },
            };

            float maximum = 0.0f;
            for (int side = 0; side < chains.GetLength(0); side++)
            {
                for (int joint = 0; joint < chains.GetLength(1) - 1; joint++)
                {
                    Transform first = animator.GetBoneTransform(chains[side, joint]);
                    Transform second = animator.GetBoneTransform(chains[side, joint + 1]);
                    if (first == null || second == null)
                    {
                        return float.PositiveInfinity;
                    }
                    maximum = Mathf.Max(maximum, Mathf.Abs(first.position.y - second.position.y));
                }
            }
            return maximum;
        }

        private static MaterialRecord CreateMaterialRecord(Material material)
        {
            var record = new MaterialRecord
            {
                name = material.name,
                shader = material.shader != null ? material.shader.name : null,
                hasBaseColor = false,
                hasMetallic = material.HasProperty("_Metallic"),
                hasSmoothness = material.HasProperty("_Glossiness") ||
                                material.HasProperty("_Smoothness"),
                hasEmission = material.HasProperty("_EmissionColor"),
            };

            if (material.HasProperty("_BaseColor"))
            {
                record.hasBaseColor = true;
                record.baseColorRgba = ColorUtility.ToHtmlStringRGBA(
                    material.GetColor("_BaseColor"));
            }
            else if (material.HasProperty("_Color"))
            {
                record.hasBaseColor = true;
                record.baseColorRgba = ColorUtility.ToHtmlStringRGBA(
                    material.GetColor("_Color"));
            }

            if (record.hasMetallic)
            {
                record.metallic = material.GetFloat("_Metallic");
            }
            if (record.hasSmoothness)
            {
                string property = material.HasProperty("_Glossiness")
                    ? "_Glossiness"
                    : "_Smoothness";
                record.smoothness = material.GetFloat(property);
            }
            if (record.hasEmission)
            {
                record.emissionRgba = ColorUtility.ToHtmlStringRGBA(
                    material.GetColor("_EmissionColor"));
            }
            return record;
        }

        private static ImportReport FinalizeReport(
            ImportReport report,
            List<CheckRecord> checks)
        {
            report.checks = checks.ToArray();
            report.passedChecks = checks.Count(item => item.passed);
            report.failedChecks = checks.Count - report.passedChecks;
            report.result = report.failedChecks == 0 ? "PASS" : "FAIL";
            return report;
        }

        private static string GetSelectedFbxPath()
        {
            if (Selection.activeObject == null)
            {
                return null;
            }

            string path = AssetDatabase.GetAssetPath(Selection.activeObject);
            return !string.IsNullOrEmpty(path) &&
                   string.Equals(Path.GetExtension(path), ".fbx",
                       StringComparison.OrdinalIgnoreCase)
                ? path
                : null;
        }

        private static string WriteReport(string assetPath, ImportReport report)
        {
            string projectRoot = Directory.GetParent(Application.dataPath).FullName;
            string outputDirectory = Path.Combine(projectRoot, "Library", "SCP3960");
            Directory.CreateDirectory(outputDirectory);
            string fileName = Path.GetFileNameWithoutExtension(assetPath) +
                              "-unity-import-report.json";
            string outputPath = Path.Combine(outputDirectory, fileName);
            File.WriteAllText(outputPath, JsonUtility.ToJson(report, true));
            return outputPath.Replace('\\', '/');
        }

        private static void Fail(string message)
        {
            Debug.LogError("[SCP-3960] " + message);
            EditorUtility.DisplayDialog("SCP-3960 Unity Import", message, "OK");
        }
    }
}
#endif
