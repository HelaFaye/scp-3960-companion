using System;
using System.IO;
using System.Linq;
using NUnit.Framework;
using UnityEditor;
using UnityEngine;
using SCP3960.EditorTools;

namespace SCP3960.UnityImport.EditorTests
{
    public sealed class SCP3960UnityImportEditorTests
    {
        private const string FbxAssetPath = "Assets/SCP3960/scp-3960.fbx";

        [Serializable]
        private sealed class ImportCheck
        {
            public string name;
            public bool passed;
            public string detail;
        }

        [Serializable]
        private sealed class ImportReport
        {
            public string unityVersion;
            public string fbxPath;
            public string avatarName;
            public bool avatarIsValid;
            public bool avatarIsHuman;
            public bool animatorComponentAddedForValidation;
            public string validationAnimatorObjectName;
            public float measuredHeightMeters;
            public int passedChecks;
            public int failedChecks;
            public string result;
            public ImportCheck[] checks;
        }

        [Test]
        public void BlenderFbxImportsAsValidHumanoidAndPassesAcceptance()
        {
            string absoluteFbxPath = Path.Combine(
                Application.dataPath, "SCP3960", "scp-3960.fbx");
            Assert.That(File.Exists(absoluteFbxPath), Is.True,
                "The Blender CI artifact must be copied to " + absoluteFbxPath);

            AssetDatabase.ImportAsset(FbxAssetPath, ImportAssetOptions.ForceUpdate);

            Assert.That(
                SCP3960UnityImport.TryPrepareFbxImport(FbxAssetPath, out string errorMessage),
                Is.True,
                errorMessage);

            // SaveAndReimport is part of TryPrepareFbxImport. Import once more to ensure the
            // report inspects Unity's actual generated Avatar and imported model hierarchy.
            AssetDatabase.ImportAsset(FbxAssetPath, ImportAssetOptions.ForceUpdate);
            string reportJson = SCP3960UnityImport.ValidateFbxImportJson(FbxAssetPath);
            ImportReport report = JsonUtility.FromJson<ImportReport>(reportJson);

            string projectRoot = Path.GetDirectoryName(Application.dataPath);
            string reportDirectory = Path.Combine(projectRoot, "Library", "SCP3960");
            Directory.CreateDirectory(reportDirectory);
            File.WriteAllText(
                Path.Combine(reportDirectory, "unity-ci-import-report.json"),
                reportJson);

            Assert.That(report, Is.Not.Null, "Unity importer returned an empty JSON report.");
            Assert.That(report.unityVersion, Is.EqualTo("2022.3.22f1"));
            Assert.That(report.avatarIsValid, Is.True,
                "Unity did not generate a valid Avatar. Report: " + reportJson);
            Assert.That(report.avatarIsHuman, Is.True,
                "Unity did not generate a Humanoid Avatar. Report: " + reportJson);
            Assert.That(report.validationAnimatorObjectName, Is.Not.Null.And.Not.Empty,
                "The validation Animator was not available. Report: " + reportJson);
            Assert.That(report.measuredHeightMeters, Is.InRange(0.308f, 0.312f),
                "The imported FBX height is outside 0.310 m ±0.002 m. Report: " + reportJson);
            Assert.That(report.failedChecks, Is.EqualTo(0), BuildFailureSummary(report));
            Assert.That(report.result, Is.EqualTo("PASS"), BuildFailureSummary(report));
        }

        private static string BuildFailureSummary(ImportReport report)
        {
            if (report == null || report.checks == null)
            {
                return "Unity import report is missing.";
            }

            string[] failures = report.checks
                .Where(check => check != null && !check.passed)
                .Select(check => check.name + ": " + check.detail)
                .ToArray();
            return failures.Length == 0
                ? "Unity import report result: " + report.result
                : string.Join(Environment.NewLine, failures);
        }
    }
}
