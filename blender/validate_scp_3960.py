"""Post-build Blender acceptance report for the SCP-3960 procedural asset.

SPDX-License-Identifier: CC-BY-SA-3.0

Run this script immediately after scp_3960_builder.py in the same Blender process.
It measures evaluated world-space mesh bounds and checks the key rig, weight, and
chest-hatch contracts. It does not modify the scene except when an explicit
--save-blend output is requested.
"""

from __future__ import annotations

import argparse
import json
import math
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import bpy
from mathutils import Vector

TARGET_HEIGHT_M = 0.310
HEIGHT_TOLERANCE_M = 0.002
REQUIRED_BONES = {
    "Hips",
    "Spine",
    "Chest",
    "Neck",
    "Head",
    "Shoulder_L",
    "UpperArm_L",
    "LowerArm_L",
    "Hand_L",
    "Shoulder_R",
    "UpperArm_R",
    "LowerArm_R",
    "Hand_R",
    "UpperLeg_L",
    "LowerLeg_L",
    "Foot_L",
    "UpperLeg_R",
    "LowerLeg_R",
    "Foot_R",
    "Hood_Tip",
    "Cape_01",
    "Cape_02",
    "Cape_03",
}


def parse_args() -> argparse.Namespace:
    argv = sys.argv
    forwarded = argv[argv.index("--") + 1 :] if "--" in argv else []
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--report-json", required=True, help="Path for the JSON validation report.")
    parser.add_argument("--save-blend", help="Optional path to save the generated .blend.")
    parser.add_argument(
        "--force",
        action="store_true",
        help="Allow replacing existing report/.blend output files.",
    )
    return parser.parse_args(forwarded)


def evaluated_world_bounds(objects: list[bpy.types.Object]) -> dict[str, Any]:
    depsgraph = bpy.context.evaluated_depsgraph_get()
    minimum = Vector((math.inf, math.inf, math.inf))
    maximum = Vector((-math.inf, -math.inf, -math.inf))
    vertex_count = 0

    for obj in objects:
        evaluated = obj.evaluated_get(depsgraph)
        mesh = evaluated.to_mesh()
        try:
            for vertex in mesh.vertices:
                world_co = evaluated.matrix_world @ vertex.co
                minimum.x = min(minimum.x, world_co.x)
                minimum.y = min(minimum.y, world_co.y)
                minimum.z = min(minimum.z, world_co.z)
                maximum.x = max(maximum.x, world_co.x)
                maximum.y = max(maximum.y, world_co.y)
                maximum.z = max(maximum.z, world_co.z)
                vertex_count += 1
        finally:
            evaluated.to_mesh_clear()

    if vertex_count == 0:
        raise RuntimeError("No evaluated mesh vertices were available for bounds measurement.")

    dimensions = maximum - minimum
    return {
        "minimum_m": [float(value) for value in minimum],
        "maximum_m": [float(value) for value in maximum],
        "dimensions_m": [float(value) for value in dimensions],
        "height_m": float(dimensions.z),
        "evaluated_vertex_count": vertex_count,
    }


def armature_weight_report(obj: bpy.types.Object, rig: bpy.types.Object) -> dict[str, Any]:
    armature_modifiers = [
        modifier
        for modifier in obj.modifiers
        if modifier.type == "ARMATURE" and modifier.object == rig
    ]
    group_names = {group.name for group in obj.vertex_groups}
    assigned_vertices = 0
    unweighted_vertices = 0
    weight_sum_min = math.inf
    weight_sum_max = 0.0
    group_weight_totals: dict[str, float] = {name: 0.0 for name in group_names}

    for vertex in obj.data.vertices:
        total = 0.0
        for assignment in vertex.groups:
            if assignment.group >= len(obj.vertex_groups):
                continue
            group_name = obj.vertex_groups[assignment.group].name
            total += assignment.weight
            group_weight_totals[group_name] = (
                group_weight_totals.get(group_name, 0.0) + assignment.weight
            )
        if total > 1e-6:
            assigned_vertices += 1
            weight_sum_min = min(weight_sum_min, total)
            weight_sum_max = max(weight_sum_max, total)
        else:
            unweighted_vertices += 1

    if assigned_vertices == 0:
        weight_sum_min = 0.0

    weighted_group_names = sorted(
        name for name, total in group_weight_totals.items() if total > 1e-6
    )
    return {
        "parent_is_rig": obj.parent == rig,
        "armature_modifier_count": len(armature_modifiers),
        "vertex_group_count": len(group_names),
        "assigned_vertices": assigned_vertices,
        "unweighted_vertices": unweighted_vertices,
        "minimum_assigned_weight_sum": float(weight_sum_min),
        "maximum_assigned_weight_sum": float(weight_sum_max),
        "cape_chain_groups": sorted(group_names.intersection({"Cape_01", "Cape_02", "Cape_03"})),
        "weighted_bone_groups": weighted_group_names,
        "cape_chain_weight_totals": {
            name: group_weight_totals.get(name, 0.0)
            for name in ("Cape_01", "Cape_02", "Cape_03")
        },
    }


def run_validation() -> dict[str, Any]:
    checks: list[dict[str, Any]] = []

    def check(name: str, condition: bool, detail: str) -> None:
        checks.append({"name": name, "passed": bool(condition), "detail": detail})

    rig = bpy.data.objects.get("SCP_3960_Armature")
    body = bpy.data.objects.get("SCP_3960_Mesh")
    cape = bpy.data.objects.get("Cape")
    door = bpy.data.objects.get("Chest_Hatch_Door")

    check("armature_exists", rig is not None and rig.type == "ARMATURE", "SCP_3960_Armature exists.")
    check("body_mesh_exists", body is not None and body.type == "MESH", "SCP_3960_Mesh exists.")
    check("cape_mesh_exists", cape is not None and cape.type == "MESH", "Cape exists as a separate mesh.")
    check("hatch_mesh_exists", door is not None and door.type == "MESH", "Chest_Hatch_Door exists as a separate mesh.")

    meshes = [obj for obj in (body, cape, door) if obj is not None and obj.type == "MESH"]
    if meshes:
        bounds = evaluated_world_bounds(meshes)
        height = bounds["height_m"]
        check(
            "evaluated_height",
            abs(height - TARGET_HEIGHT_M) <= HEIGHT_TOLERANCE_M,
            f"Measured {height:.6f} m; target {TARGET_HEIGHT_M:.3f} m ± {HEIGHT_TOLERANCE_M:.3f} m.",
        )
        check(
            "metric_scene_units",
            bpy.context.scene.unit_settings.system == "METRIC"
            and abs(bpy.context.scene.unit_settings.scale_length - 1.0) < 1e-6,
            "Scene unit system is Metric with scale_length 1.0.",
        )
    else:
        bounds = None
        check("evaluated_height", False, "No character mesh objects were available.")

    bone_names: set[str] = set()
    if rig is not None and rig.type == "ARMATURE":
        bone_names = {bone.name for bone in rig.data.bones}
    missing_bones = sorted(REQUIRED_BONES - bone_names)
    check(
        "humanoid_and_secondary_bones",
        not missing_bones,
        "Missing bones: " + (", ".join(missing_bones) if missing_bones else "none."),
    )

    weights: dict[str, Any] = {}
    if rig is not None and rig.type == "ARMATURE":
        for label, obj in (("body", body), ("cape", cape)):
            if obj is None or obj.type != "MESH":
                continue
            report = armature_weight_report(obj, rig)
            weights[label] = report
            check(
                f"{label}_armature_deformation",
                report["parent_is_rig"]
                and report["armature_modifier_count"] >= 1
                and report["assigned_vertices"] > 0,
                (
                    f"Parent={report['parent_is_rig']}; armature modifiers="
                    f"{report['armature_modifier_count']}; weighted vertices="
                    f"{report['assigned_vertices']}; unweighted vertices="
                    f"{report['unweighted_vertices']}."
                ),
            )

        cape_report = weights.get("cape", {})
        cape_groups = set(cape_report.get("weighted_bone_groups", []))
        required_cape_groups = {"Cape_01", "Cape_02", "Cape_03"}
        weighted_cape_groups = cape_groups.intersection(required_cape_groups)
        check(
            "cape_chain_weights",
            weighted_cape_groups == required_cape_groups,
            "Cape chain groups with nonzero assigned weights: " +
            (", ".join(sorted(weighted_cape_groups)) or "none."),
        )

    hatch: dict[str, Any] = {}
    if door is not None and door.type == "MESH":
        parent_ok = (
            rig is not None
            and door.parent == rig
            and door.parent_type == "BONE"
            and door.parent_bone == "Chest"
        )
        check(
            "hatch_hinge_parent",
            parent_ok,
            f"Bone-parented to Chest: {parent_ok}; parent type={door.parent_type}; parent bone={door.parent_bone!r}.",
        )

        scene = bpy.context.scene
        original_frame = scene.frame_current
        angles: dict[str, float] = {}
        for label, frame in (("closed_start", 1), ("open_mid", 20), ("closed_end", 40)):
            scene.frame_set(frame)
            angles[label] = float(door.rotation_euler.z)

        scene.frame_set(original_frame)
        hatch = {
            "action": door.animation_data.action.name if door.animation_data and door.animation_data.action else None,
            "rotation_z_radians": angles,
        }
        hatch_ok = (
            abs(angles["closed_start"]) <= 0.05
            and abs(angles["closed_end"]) <= 0.05
            and abs(angles["open_mid"]) >= math.radians(45.0)
        )
        check(
            "hatch_animation",
            hatch_ok,
            (
                f"Z rotation at frames 1/20/40: {angles['closed_start']:.4f}, "
                f"{angles['open_mid']:.4f}, {angles['closed_end']:.4f} rad."
            ),
        )

    object_names = sorted(obj.name for obj in bpy.context.scene.objects)
    check(
        "no_conventional_power_or_cables",
        not any(
            token in name.lower()
            for name in object_names
            for token in ("wire", "cable", "battery", "power_supply")
        ),
        "No object names indicate conventional wires, cables, batteries, or power supplies.",
    )

    passed = sum(1 for item in checks if item["passed"])
    failed = len(checks) - passed
    return {
        "generated_at_utc": datetime.now(timezone.utc).isoformat(),
        "blender_version": bpy.app.version_string,
        "scene_name": bpy.context.scene.name,
        "target_height_m": TARGET_HEIGHT_M,
        "height_tolerance_m": HEIGHT_TOLERANCE_M,
        "bounds": bounds,
        "armature_weights": weights,
        "hatch": hatch,
        "mesh_object_names": sorted(obj.name for obj in meshes),
        "checks": checks,
        "passed_checks": passed,
        "failed_checks": failed,
        "result": "PASS" if failed == 0 else "FAIL",
    }


def main() -> int:
    args = parse_args()
    report_path = Path(args.report_json).expanduser().resolve()
    blend_path = Path(args.save_blend).expanduser().resolve() if args.save_blend else None

    if blend_path is not None and blend_path == report_path:
        print("The JSON report and .blend output must use different paths.", file=sys.stderr)
        return 2

    output_paths = [report_path] + ([blend_path] if blend_path else [])
    existing = [str(path) for path in output_paths if path.exists()]
    if existing and not args.force:
        print(
            "Refusing to overwrite existing output(s): " + ", ".join(existing) +
            ". Choose new paths or pass --force.",
            file=sys.stderr,
        )
        return 2

    report = run_validation()
    report_path.parent.mkdir(parents=True, exist_ok=True)
    report_path.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(report, indent=2))

    if blend_path is not None:
        blend_path.parent.mkdir(parents=True, exist_ok=True)
        bpy.ops.wm.save_as_mainfile(filepath=str(blend_path))
        print("Saved Blender project: " + str(blend_path))

    return 0 if report["result"] == "PASS" else 1


if __name__ == "__main__":
    raise SystemExit(main())
