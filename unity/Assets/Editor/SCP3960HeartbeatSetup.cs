#if UNITY_EDITOR
using System;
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
        private const float HeartbeatPeriodSeconds = 0.5f;
        private const float ClockEndValue = 0.000001f;

        [MenuItem("SCP-3960/Configure Controller Heartbeat")]
        private static void Configure()
        {
            VRCAvatarDescriptor descriptor = Selection.activeGameObject == null
                ? null
                : Selection.activeGameObject.GetComponentInParent<VRCAvatarDescriptor>();

            if (descriptor == null)
            {
                EditorUtility.DisplayDialog(
                    "SCP-3960 Heartbeat",
                    "Select the avatar root or one of its children before running this command.",
                    "OK");
                return;
            }

            int fxIndex = Array.FindIndex(
                descriptor.baseAnimationLayers,
                layer => layer.type == VRCAvatarDescriptor.AnimLayerType.FX);

            if (fxIndex < 0)
            {
                Fail("The avatar descriptor does not contain an FX animation layer.");
                return;
            }

            AnimatorController controller =
                descriptor.baseAnimationLayers[fxIndex].animatorController as AnimatorController;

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

            string directory = Path.GetDirectoryName(controllerPath);
            if (string.IsNullOrEmpty(directory))
            {
                Fail("Could not determine the FX controller's asset directory.");
                return;
            }

            Undo.RecordObject(descriptor, "Configure SCP-3960 heartbeat");
            Undo.RecordObject(controller, "Configure SCP-3960 heartbeat");

            VRCExpressionParameters expressionParameters = EnsureExpressionParameters(
                descriptor, directory);
            if (expressionParameters == null)
            {
                return;
            }

            if (!EnsureBoolAnimatorParameter(controller, HeartbeatParameter))
            {
                return;
            }

            if (!EnsureBoolExpressionParameter(expressionParameters, HeartbeatParameter))
            {
                return;
            }

            GameObject clockObject = EnsureClockObject(descriptor.transform);
            if (clockObject == null)
            {
                return;
            }

            AnimationClip falseClip = EnsureClockClip(
                directory, "SCP3960_Heartbeat_False.anim",
                clockObject.name, 0.0f, ClockEndValue);
            AnimationClip trueClip = EnsureClockClip(
                directory, "SCP3960_Heartbeat_True.anim",
                clockObject.name, ClockEndValue, 0.0f);

            if (falseClip == null || trueClip == null)
            {
                Fail("Could not create the heartbeat clock animation clips.");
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

            // Reuse the generated states on reruns; do not remove or replace unrelated layers.
            AnimatorState falseState = GetOrCreateState(stateMachine, StateFalseName);
            AnimatorState trueState = GetOrCreateState(stateMachine, StateTrueName);
            AddSubAssetIfNeeded(falseState, controller);
            AddSubAssetIfNeeded(trueState, controller);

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
            VRCAvatarDescriptor.CustomAnimLayer[] descriptorLayers =
                descriptor.baseAnimationLayers;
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
                "Next: publish/build-test the avatar, confirm ControllerHeartbeat is included " +
                "in the avatar's OSC output configuration, and verify it with scp3960-probe " +
                "before enabling movement.",
                "OK");
        }

        private static AnimatorState GetOrCreateState(
            AnimatorStateMachine stateMachine, string stateName)
        {
            AnimatorState existing = stateMachine.states
                .Select(child => child.state)
                .FirstOrDefault(state => state != null && state.name == stateName);
            return existing ?? stateMachine.AddState(stateName);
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

            driver.localOnly = true;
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
                directory + "/SCP3960_ExpressionParameters.asset");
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

                // The heartbeat is local controller telemetry, not a player-facing synced toggle.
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

        private static AnimationClip EnsureClockClip(
            string directory, string fileName, string markerObjectName,
            float startValue, float endValue)
        {
            string path = directory.TrimEnd('/') + "/" + fileName;
            AnimationClip clip = AssetDatabase.LoadAssetAtPath<AnimationClip>(path);

            if (clip == null)
            {
                clip = new AnimationClip { name = Path.GetFileNameWithoutExtension(fileName) };
                AssetDatabase.CreateAsset(clip, path);
            }
            else
            {
                Undo.RecordObject(clip, "Update SCP-3960 heartbeat animation");
            }

            clip.ClearCurves();
            clip.frameRate = 60.0f;
            clip.SetCurve(
                markerObjectName,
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
