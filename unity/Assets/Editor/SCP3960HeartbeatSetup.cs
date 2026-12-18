#if UNITY_EDITOR
using System;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using UnityEditor;
using UnityEditor.Animations;
using UnityEngine;
using VRC.SDK3.Avatars.Components;
using VRC.SDK3.Avatars.ScriptableObjects;
using VRC.SDKBase;

namespace SCP3960.EditorTools
{
    /// <summary>
    /// Adds a generated, isolated FX layer that alternates ControllerHeartbeat every 0.5 seconds.
    /// Run from the Unity Editor with the avatar root selected.
    /// </summary>
    public static class SCP3960HeartbeatSetup
    {
        private const string LayerName = "SCP-3960 Controller Heartbeat (generated)";
        private const string StateFalseName = "Heartbeat False";
        private const string StateTrueName = "Heartbeat True";
        private const string HeartbeatParameter = "ControllerHeartbeat";
        private const string ClockObjectName = "__SCP3960_HeartbeatClock";
        private const string GeneratedFolderName = "SCP3960_Generated";
        private const float HeartbeatPeriodSeconds = 0.5f;
        private const float ClockEndValue = 0.001f;

        [MenuItem("SCP-3960/Configure Controller Heartbeat")]
        private static void Configure()
        {
            VRCAvatarDescriptor descriptor = Selection.activeGameObject == null
                ? null
                : Selection.activeGameObject.GetComponentInParent<VRCAvatarDescriptor>();

            if (descriptor == null)
            {
                Fail(
                    "Select the avatar root or one of its children before running this command.");
                return;
            }

            Animator avatarAnimator = descriptor.GetComponentInParent<Animator>();
            if (avatarAnimator == null)
            {
                Fail(
                    "No Animator was found on the Avatar Descriptor object or one of its parents. " +
                    "The generated clock must be inside the avatar Animator hierarchy.");
                return;
            }

            VRCAvatarDescriptor.CustomAnimLayer[] descriptorLayers =
                descriptor.baseAnimationLayers;
            if (descriptorLayers == null)
            {
                Fail("The Avatar Descriptor has no playable-layer configuration.");
                return;
            }

            int fxIndex = Array.FindIndex(
                descriptorLayers,
                layer => layer.type == VRCAvatarDescriptor.AnimLayerType.FX);

            if (fxIndex < 0)
            {
                Fail("The avatar descriptor does not contain an FX animation layer.");
                return;
            }

            AnimatorController controller =
                descriptorLayers[fxIndex].animatorController as AnimatorController;

            if (controller == null)
            {
                Fail(
                    "The FX layer has no editable AnimatorController. Create/assign a custom FX " +
                    "controller in the Avatar Descriptor first. This tool will not replace the " +
                    "SDK default controller.");
                return;
            }

            string controllerPath = AssetDatabase.GetAssetPath(controller);
            if (string.IsNullOrEmpty(controllerPath) ||
                !controllerPath.StartsWith("Assets/", StringComparison.Ordinal))
            {
                Fail(
                    "The FX controller must be an editable asset inside this Unity project's " +
                    "Assets folder. The SDK default/package controller will not be modified.");
                return;
            }

            string controllerDirectory = Path.GetDirectoryName(controllerPath);
            if (controllerDirectory != null)
            {
                controllerDirectory = controllerDirectory.Replace('\\', '/');
            }
            if (string.IsNullOrEmpty(controllerDirectory))
            {
                Fail("Could not determine the FX controller's asset directory.");
                return;
            }

            GameObject clockObject = EnsureClockObject(avatarAnimator.transform);
            if (clockObject == null)
            {
                return;
            }

            if (clockObject.transform != avatarAnimator.transform &&
                !clockObject.transform.IsChildOf(avatarAnimator.transform))
            {
                Fail(
                    "The heartbeat clock is outside the avatar Animator hierarchy. Move the " +
                    "Avatar Descriptor onto the avatar root that also owns the Animator, then retry.");
                return;
            }

            string clockPath = GetRelativeAnimationPath(
                avatarAnimator.transform, clockObject.transform);
            string generatedDirectory = EnsureGeneratedFolder(controllerDirectory);
            if (string.IsNullOrEmpty(generatedDirectory))
            {
                return;
            }

            Undo.RecordObject(descriptor, "Configure SCP-3960 heartbeat");
            Undo.RecordObject(controller, "Configure SCP-3960 heartbeat");

            if (!EnsureBoolAnimatorParameter(controller, HeartbeatParameter))
            {
                return;
            }

            VRCExpressionParameters expressionParameters = EnsureExpressionParameters(
                descriptor, controllerDirectory);
            if (expressionParameters == null)
            {
                return;
            }

            if (!EnsureBoolExpressionParameter(expressionParameters, HeartbeatParameter))
            {
                return;
            }

            AnimatorControllerLayer[] layers = controller.layers;
            int heartbeatLayerIndex = Array.FindIndex(layers, layer => layer.name == LayerName);

            if (heartbeatLayerIndex < 0)
            {
                controller.AddLayer(LayerName);
                layers = controller.layers;
                heartbeatLayerIndex = Array.FindIndex(layers, layer => layer.name == LayerName);
            }

            if (heartbeatLayerIndex < 0)
            {
                Fail("Unity could not create the generated heartbeat Animator layer.");
                return;
            }

            AnimatorControllerLayer heartbeatLayer = layers[heartbeatLayerIndex];
            AnimatorStateMachine stateMachine = heartbeatLayer.stateMachine;
            if (stateMachine == null)
            {
                stateMachine = new AnimatorStateMachine { name = LayerName };
                AssetDatabase.AddObjectToAsset(stateMachine, controller);
                heartbeatLayer.stateMachine = stateMachine;
            }

            // Reuse only these namespaced states; leave other states/layers untouched.
            AnimatorState falseState = GetOrCreateState(stateMachine, StateFalseName);
            AnimatorState trueState = GetOrCreateState(stateMachine, StateTrueName);
            AddSubAssetIfNeeded(falseState, stateMachine);
            AddSubAssetIfNeeded(trueState, stateMachine);

            AnimationClip falseClip = EnsureClockClip(
                falseState, generatedDirectory, "SCP3960_Heartbeat_False.anim",
                clockPath, 0.0f, ClockEndValue);
            AnimationClip trueClip = EnsureClockClip(
                trueState, generatedDirectory, "SCP3960_Heartbeat_True.anim",
                clockPath, ClockEndValue, 0.0f);

            if (falseClip == null || trueClip == null)
            {
                Fail("Could not create the heartbeat clock animation clips.");
                return;
            }

            Undo.RecordObject(falseState, "Configure SCP-3960 false heartbeat state");
            Undo.RecordObject(trueState, "Configure SCP-3960 true heartbeat state");
            falseState.motion = falseClip;
            trueState.motion = trueClip;
            falseState.writeDefaultValues = false;
            trueState.writeDefaultValues = false;

            AddHeartbeatDriver(falseState, false);
            AddHeartbeatDriver(trueState, true);
            EnsureTimedTransition(falseState, trueState);
            EnsureTimedTransition(trueState, falseState);
            stateMachine.defaultState = falseState;

            heartbeatLayer.defaultWeight = 1.0f;
            layers[heartbeatLayerIndex] = heartbeatLayer;
            controller.layers = layers;

            // Preserve the existing FX controller and all its unrelated layers.
            descriptor.customizeAnimationLayers = true;
            descriptor.customExpressions = true;
            descriptorLayers[fxIndex].animatorController = controller;
            descriptorLayers[fxIndex].isDefault = false;
            descriptorLayers[fxIndex].isEnabled = true;
            descriptor.baseAnimationLayers = descriptorLayers;

            EditorUtility.SetDirty(controller);
            EditorUtility.SetDirty(expressionParameters);
            EditorUtility.SetDirty(descriptor);
            AssetDatabase.SaveAssets();

            EditorUtility.DisplayDialog(
                "SCP-3960 Heartbeat Configured",
                "Added the ControllerHeartbeat Bool to the Expression Parameters and FX " +
                "Animator. The generated layer alternates it every 0.5 seconds.\n\n" +
                "Next: build-test the avatar, confirm ControllerHeartbeat is emitted in OSC, " +
                "and verify it with scp3960-probe before enabling movement.",
                "OK");
        }

        [MenuItem("SCP-3960/Validate Controller Heartbeat")]
        private static void Validate()
        {
            VRCAvatarDescriptor descriptor = Selection.activeGameObject == null
                ? null
                : Selection.activeGameObject.GetComponentInParent<VRCAvatarDescriptor>();

            if (descriptor == null)
            {
                Fail(
                    "Select the avatar root or one of its children before running this command.");
                return;
            }

            var passed = new List<string>();
            var failed = new List<string>();
            void Check(bool condition, string description)
            {
                (condition ? passed : failed).Add(description);
            }

            Animator avatarAnimator = descriptor.GetComponentInParent<Animator>();
            Check(avatarAnimator != null, "Avatar Animator exists on or above the descriptor.");
            if (avatarAnimator == null)
            {
                ShowValidationResult(passed, failed);
                return;
            }

            VRCAvatarDescriptor.CustomAnimLayer[] descriptorLayers =
                descriptor.baseAnimationLayers;
            Check(descriptorLayers != null, "Avatar playable-layer configuration exists.");
            if (descriptorLayers == null)
            {
                ShowValidationResult(passed, failed);
                return;
            }

            int fxIndex = Array.FindIndex(
                descriptorLayers,
                layer => layer.type == VRCAvatarDescriptor.AnimLayerType.FX);
            Check(fxIndex >= 0, "Avatar Descriptor has an FX playable layer.");
            if (fxIndex < 0)
            {
                ShowValidationResult(passed, failed);
                return;
            }

            AnimatorController controller =
                descriptorLayers[fxIndex].animatorController as AnimatorController;
            Check(controller != null, "FX layer references an editable AnimatorController.");
            if (controller == null)
            {
                ShowValidationResult(passed, failed);
                return;
            }

            string controllerPath = AssetDatabase.GetAssetPath(controller).Replace('\\', '/');
            Check(
                controllerPath.StartsWith("Assets/", StringComparison.Ordinal),
                "FX Animator Controller is an editable project asset.");
            if (!controllerPath.StartsWith("Assets/", StringComparison.Ordinal))
            {
                ShowValidationResult(passed, failed);
                return;
            }

            AnimatorControllerParameter heartbeatAnimatorParameter =
                controller.parameters.FirstOrDefault(
                    parameter => parameter.name == HeartbeatParameter);
            Check(
                heartbeatAnimatorParameter != null &&
                heartbeatAnimatorParameter.type == AnimatorControllerParameterType.Bool,
                "Animator defines ControllerHeartbeat as a Bool.");

            AnimatorControllerLayer[] layers = controller.layers;
            int layerIndex = Array.FindIndex(layers, layer => layer.name == LayerName);
            Check(layerIndex >= 0, "Generated SCP-3960 heartbeat FX layer exists.");
            if (layerIndex < 0)
            {
                ShowValidationResult(passed, failed);
                return;
            }

            AnimatorControllerLayer heartbeatLayer = layers[layerIndex];
            AnimatorStateMachine stateMachine = heartbeatLayer.stateMachine;
            Check(stateMachine != null, "Generated heartbeat state machine exists.");
            if (stateMachine == null)
            {
                ShowValidationResult(passed, failed);
                return;
            }

            AnimatorState falseState = stateMachine.states
                .Select(child => child.state)
                .FirstOrDefault(state => state != null && state.name == StateFalseName);
            AnimatorState trueState = stateMachine.states
                .Select(child => child.state)
                .FirstOrDefault(state => state != null && state.name == StateTrueName);
            Check(falseState != null, "Heartbeat False state exists.");
            Check(trueState != null, "Heartbeat True state exists.");
            Check(
                stateMachine.defaultState == falseState && falseState != null,
                "Heartbeat False is the state-machine default.");

            if (falseState != null && trueState != null)
            {
                CheckDriver(falseState, false, Check);
                CheckDriver(trueState, true, Check);
                CheckTransition(falseState, trueState, Check);
                CheckTransition(trueState, falseState, Check);
            }

            Check(
                Mathf.Abs(heartbeatLayer.defaultWeight - 1.0f) < 0.001f,
                "Generated heartbeat FX layer default weight is 1.");

            VRCExpressionParameters expressionParameters = descriptor.expressionParameters;
            Check(expressionParameters != null, "Avatar has an Expression Parameters asset.");
            if (expressionParameters != null)
            {
                VRCExpressionParameters.Parameter[] expressionParameterList =
                    expressionParameters.parameters ??
                    Array.Empty<VRCExpressionParameters.Parameter>();
                int expressionParameterIndex = Array.FindIndex(
                    expressionParameterList,
                    item => item.name == HeartbeatParameter);
                bool hasExpressionParameter = expressionParameterIndex >= 0;

                Check(
                    hasExpressionParameter &&
                    expressionParameterList[expressionParameterIndex].valueType ==
                    VRCExpressionParameters.ValueType.Bool,
                    "Expression Parameters defines ControllerHeartbeat as a Bool.");
                Check(
                    hasExpressionParameter &&
                    !expressionParameterList[expressionParameterIndex].networkSynced &&
                    !expressionParameterList[expressionParameterIndex].saved,
                    "ControllerHeartbeat is unsynced and unsaved.");
            }

            Transform marker = avatarAnimator.transform.Find(ClockObjectName);
            Check(marker != null, "Heartbeat clock marker is a direct child of the avatar Animator.");
            if (marker != null)
            {
                Check(
                    marker.GetComponents<Component>().Length == 1 && marker.childCount == 0,
                    "Heartbeat clock marker contains only its Transform and no children.");

                try
                {
                    string markerPath = GetRelativeAnimationPath(
                        avatarAnimator.transform, marker);
                    if (falseState != null)
                    {
                        CheckClockClip(falseState.motion as AnimationClip, markerPath, controllerPath, Check,
                            "Heartbeat False");
                    }
                    if (trueState != null)
                    {
                        CheckClockClip(trueState.motion as AnimationClip, markerPath, controllerPath, Check,
                            "Heartbeat True");
                    }
                }
                catch (InvalidOperationException exc)
                {
                    Check(false, "Heartbeat marker hierarchy is valid: " + exc.Message);
                }
            }

            ShowValidationResult(passed, failed);
        }

        private static void CheckDriver(
            AnimatorState state,
            bool expectedValue,
            Action<bool, string> check)
        {
            VRCAvatarParameterDriver driver = state.behaviours
                .OfType<VRCAvatarParameterDriver>()
                .FirstOrDefault();
            string stateName = state.name;

            check(driver != null, stateName + " state has an Avatar Parameter Driver.");
            if (driver == null)
            {
                return;
            }

            check(driver.localOnly, stateName + " driver is Local Only.");
            if (driver.parameters == null)
            {
                check(false, stateName + " driver has a parameter operation list.");
                return;
            }

            List<VRC_AvatarParameterDriver.Parameter> operations = driver.parameters
                .Where(parameter => parameter.name == HeartbeatParameter)
                .ToList();

            check(
                operations.Count == 1 &&
                operations[0].type == VRC_AvatarParameterDriver.ChangeType.Set &&
                Mathf.Abs(operations[0].value - (expectedValue ? 1.0f : 0.0f)) < 0.001f,
                stateName + " driver sets ControllerHeartbeat to " +
                (expectedValue ? "true" : "false") + ".");
        }

        private static void CheckTransition(
            AnimatorState from,
            AnimatorState to,
            Action<bool, string> check)
        {
            AnimatorStateTransition[] outgoing = from.transitions;
            AnimatorStateTransition[] matches = outgoing
                .Where(transition => transition.destinationState == to)
                .ToArray();

            check(
                outgoing.Length == 1 && matches.Length == 1,
                from.name + " has only one outgoing transition, to " + to.name + ".");
            if (outgoing.Length != 1 || matches.Length != 1)
            {
                return;
            }

            AnimatorStateTransition transition = matches[0];
            check(
                transition.hasExitTime &&
                Mathf.Abs(transition.exitTime - 1.0f) < 0.001f &&
                transition.hasFixedDuration &&
                Mathf.Abs(transition.duration) < 0.001f &&
                transition.conditions.Length == 0,
                from.name + " -> " + to.name + " is an unconditional zero-blend exit-time transition.");
        }

        private static void CheckClockClip(
            AnimationClip clip,
            string markerPath,
            string controllerPath,
            Action<bool, string> check,
            string label)
        {
            check(clip != null, label + " clock animation clip exists.");
            if (clip == null)
            {
                return;
            }

            string clipPath = AssetDatabase.GetAssetPath(clip).Replace('\\', '/');
            string expectedFolder =
                Path.GetDirectoryName(controllerPath).Replace('\\', '/') +
                "/" + GeneratedFolderName + "/";
            check(
                clipPath.StartsWith(expectedFolder, StringComparison.Ordinal),
                label + " clip is stored in the reserved generated folder.");
            check(
                Mathf.Abs(clip.length - HeartbeatPeriodSeconds) < 0.02f,
                label + " clip duration is 0.5 seconds.");

            EditorCurveBinding binding = AnimationUtility.GetCurveBindings(clip)
                .FirstOrDefault(candidate =>
                    candidate.path == markerPath &&
                    candidate.type == typeof(Transform) &&
                    candidate.propertyName == "m_LocalPosition.x");
            check(
                binding.type == typeof(Transform),
                label + " clip animates the heartbeat clock marker's local X position.");
        }

        private static void ShowValidationResult(List<string> passed, List<string> failed)
        {
            string report =
                "SCP-3960 heartbeat validation: " +
                (failed.Count == 0 ? "PASS" : "FAIL") + "\n" +
                "Passed: " + passed.Count + "\n" +
                "Failed: " + failed.Count;

            if (failed.Count > 0)
            {
                report += "\n\nFailures:\n- " + string.Join("\n- ", failed);
                Debug.LogError(report);
            }
            else
            {
                Debug.Log("[SCP-3960] " + report + "\n- " + string.Join("\n- ", passed));
            }

            EditorUtility.DisplayDialog(
                "SCP-3960 Heartbeat Validation",
                report,
                "OK");
        }

        private static AnimatorState GetOrCreateState(
            AnimatorStateMachine stateMachine, string stateName)
        {
            AnimatorState existing = stateMachine.states
                .Select(child => child.state)
                .FirstOrDefault(state => state != null && state.name == stateName);

            if (existing != null)
            {
                return existing;
            }

            Undo.RecordObject(stateMachine, "Create SCP-3960 heartbeat Animator state");
            return stateMachine.AddState(stateName);
        }

        private static void AddHeartbeatDriver(AnimatorState state, bool value)
        {
            VRCAvatarParameterDriver driver = state.behaviours
                .OfType<VRCAvatarParameterDriver>()
                .FirstOrDefault();

            if (driver == null)
            {
                driver = state.AddStateMachineBehaviour<VRCAvatarParameterDriver>();
            }

            Undo.RecordObject(driver, "Configure SCP-3960 heartbeat parameter driver");
            driver.localOnly = true;
            if (driver.parameters == null)
            {
                driver.parameters = new List<VRC_AvatarParameterDriver.Parameter>();
            }
            driver.parameters.RemoveAll(parameter => parameter.name == HeartbeatParameter);
            driver.parameters.Add(new VRC_AvatarParameterDriver.Parameter
            {
                name = HeartbeatParameter,
                type = VRC_AvatarParameterDriver.ChangeType.Set,
                value = value ? 1.0f : 0.0f
            });
        }

        private static void EnsureTimedTransition(AnimatorState from, AnimatorState to)
        {
            Undo.RecordObject(from, "Configure SCP-3960 heartbeat transition");

            foreach (AnimatorStateTransition existing in from.transitions
                         .Where(transition => transition.destinationState == to).ToArray())
            {
                from.RemoveTransition(existing);
            }

            AnimatorStateTransition transition = from.AddTransition(to);
            transition.hasExitTime = true;
            transition.exitTime = 1.0f;
            transition.hasFixedDuration = true;
            transition.duration = 0.0f;
            transition.offset = 0.0f;
            transition.canTransitionToSelf = false;
        }

        private static VRCExpressionParameters EnsureExpressionParameters(
            VRCAvatarDescriptor descriptor, string directory)
        {
            VRCExpressionParameters parameters = descriptor.expressionParameters;
            if (parameters != null)
            {
                return parameters;
            }

            string path = AssetDatabase.GenerateUniqueAssetPath(
                directory.TrimEnd('/') + "/SCP3960_ExpressionParameters.asset");
            parameters = ScriptableObject.CreateInstance<VRCExpressionParameters>();
            AssetDatabase.CreateAsset(parameters, path);
            descriptor.expressionParameters = parameters;
            return parameters;
        }

        private static bool EnsureBoolAnimatorParameter(
            AnimatorController controller, string name)
        {
            AnimatorControllerParameter existing =
                controller.parameters.FirstOrDefault(parameter => parameter.name == name);

            if (existing != null)
            {
                if (existing.type != AnimatorControllerParameterType.Bool)
                {
                    Fail("Animator parameter '" + name + "' already exists with a non-Bool type.");
                    return false;
                }

                return true;
            }

            controller.AddParameter(name, AnimatorControllerParameterType.Bool);
            return true;
        }

        private static bool EnsureBoolExpressionParameter(
            VRCExpressionParameters expressionParameters, string name)
        {
            VRCExpressionParameters.Parameter[] existingParameters =
                expressionParameters.parameters ?? Array.Empty<VRCExpressionParameters.Parameter>();

            int existingIndex = Array.FindIndex(
                existingParameters, parameter => parameter.name == name);

            if (existingIndex >= 0)
            {
                VRCExpressionParameters.Parameter existing = existingParameters[existingIndex];
                if (existing.valueType != VRCExpressionParameters.ValueType.Bool)
                {
                    Fail("Expression parameter '" + name + "' already exists with a non-Bool type.");
                    return false;
                }

                // This is local controller telemetry, not a player-facing synced toggle.
                existing.networkSynced = false;
                existing.saved = false;
                existingParameters[existingIndex] = existing;
                expressionParameters.parameters = existingParameters;
                EditorUtility.SetDirty(expressionParameters);
                return true;
            }

            var parameterList = existingParameters.ToList();
            parameterList.Add(new VRCExpressionParameters.Parameter
            {
                name = name,
                valueType = VRCExpressionParameters.ValueType.Bool,
                defaultValue = 0.0f,
                saved = false,
                networkSynced = false
            });
            expressionParameters.parameters = parameterList.ToArray();
            EditorUtility.SetDirty(expressionParameters);
            return true;
        }

        private static GameObject EnsureClockObject(Transform avatarRoot)
        {
            Transform existing = avatarRoot.Find(ClockObjectName);
            if (existing != null)
            {
                Component[] components = existing.GetComponents<Component>();
                if (components.Length != 1 || existing.childCount != 0)
                {
                    Fail(
                        "The existing " + ClockObjectName + " object is not an empty generated " +
                        "marker. Rename that object before running the heartbeat setup.");
                    return null;
                }

                return existing.gameObject;
            }

            var clockObject = new GameObject(ClockObjectName);
            Undo.RegisterCreatedObjectUndo(clockObject, "Create SCP-3960 heartbeat clock");
            clockObject.transform.SetParent(avatarRoot, false);
            clockObject.transform.localPosition = Vector3.zero;
            clockObject.transform.localRotation = Quaternion.identity;
            clockObject.transform.localScale = Vector3.one;
            return clockObject;
        }

        private static string EnsureGeneratedFolder(string parentDirectory)
        {
            parentDirectory = parentDirectory.Replace('\\', '/');
            string path = parentDirectory.TrimEnd('/') + "/" + GeneratedFolderName;
            if (AssetDatabase.IsValidFolder(path))
            {
                return path;
            }

            if (AssetDatabase.LoadAssetAtPath<UnityEngine.Object>(path) != null)
            {
                Fail(
                    "An asset already occupies the reserved generated folder path: " + path +
                    ". Rename that asset and retry.");
                return null;
            }

            string guid = AssetDatabase.CreateFolder(parentDirectory, GeneratedFolderName);
            if (string.IsNullOrEmpty(guid) || !AssetDatabase.IsValidFolder(path))
            {
                Fail("Unity could not create the generated animation folder: " + path);
                return null;
            }

            return path;
        }

        private static string GetRelativeAnimationPath(Transform root, Transform target)
        {
            var segments = new List<string>();
            Transform current = target;

            while (current != null && current != root)
            {
                segments.Add(current.name);
                current = current.parent;
            }

            if (current != root)
            {
                throw new InvalidOperationException(
                    "The heartbeat marker is not beneath the avatar Animator transform.");
            }

            segments.Reverse();
            return string.Join("/", segments);
        }

        private static AnimationClip EnsureClockClip(
            AnimatorState state,
            string generatedDirectory,
            string fileName,
            string markerPath,
            float startValue,
            float endValue)
        {
            string expectedStem = Path.GetFileNameWithoutExtension(fileName);
            AnimationClip clip = state.motion as AnimationClip;

            // Reuse only a clip previously assigned to this generated state and stored in our
            // reserved folder. Never overwrite an unrelated AnimationClip with a matching name.
            if (clip != null)
            {
                string clipPath = AssetDatabase.GetAssetPath(clip).Replace('\\', '/');
                string clipDirectory = Path.GetDirectoryName(clipPath)?.Replace('\\', '/');
                string clipStem = Path.GetFileNameWithoutExtension(clipPath);
                if (!string.Equals(
                        clipDirectory, generatedDirectory, StringComparison.Ordinal) ||
                    !clipStem.StartsWith(expectedStem, StringComparison.Ordinal))
                {
                    clip = null;
                }
            }

            if (clip == null)
            {
                string path = generatedDirectory.TrimEnd('/') + "/" + fileName;
                if (AssetDatabase.LoadAssetAtPath<UnityEngine.Object>(path) != null)
                {
                    path = AssetDatabase.GenerateUniqueAssetPath(path);
                }

                clip = new AnimationClip { name = Path.GetFileNameWithoutExtension(path) };
                AssetDatabase.CreateAsset(clip, path);
            }
            else
            {
                Undo.RecordObject(clip, "Update SCP-3960 heartbeat animation");
            }

            clip.ClearCurves();
            clip.frameRate = 60.0f;
            clip.SetCurve(
                markerPath,
                typeof(Transform),
                "m_LocalPosition.x",
                new AnimationCurve(
                    new Keyframe(0.0f, startValue),
                    new Keyframe(HeartbeatPeriodSeconds, endValue)));

            AnimationClipSettings settings = AnimationUtility.GetAnimationClipSettings(clip);
            settings.startTime = 0.0f;
            settings.stopTime = HeartbeatPeriodSeconds;
            settings.loopTime = false;
            AnimationUtility.SetAnimationClipSettings(clip, settings);
            EditorUtility.SetDirty(clip);
            state.motion = clip;
            return clip;
        }

        private static void AddSubAssetIfNeeded(UnityEngine.Object asset, UnityEngine.Object owner)
        {
            if (string.IsNullOrEmpty(AssetDatabase.GetAssetPath(asset)))
            {
                AssetDatabase.AddObjectToAsset(asset, owner);
            }
        }

        private static void Fail(string message)
        {
            EditorUtility.DisplayDialog("SCP-3960 Heartbeat Setup", message, "OK");
            Debug.LogError("[SCP-3960] " + message);
        }
    }
}
#endif
