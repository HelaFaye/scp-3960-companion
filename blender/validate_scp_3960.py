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
RIGID_BONES = {
    "Head", "Hood_Tip", "Neck", "Chest", "Hips",
    "Shoulder_L", "UpperArm_L", "LowerArm_L", "Hand_L",
    "Shoulder_R", "UpperArm_R", "LowerArm_R", "Hand_R",
    "UpperLeg_L", "LowerLeg_L", "Foot_L",
    "UpperLeg_R", "LowerLeg_R", "Foot_R",
}
POSE_SAMPLE_LIMIT = 12
RIGID_DISTANCE_TOLERANCE_M = 1e-5
REQUIRED_BONES = {
    "Hips",
    "Spine",
    "Chest",
    "Chest_Hatch",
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
    parser.add_argument("--export-fbx", help="Optional path for a selected-rig FBX export.")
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




def rigid_weight_report(obj: bpy.types.Object) -> dict[str, Any]:
    group_vertex_counts = {name: 0 for name in RIGID_BONES}
    unweighted_vertices = 0
    multi_weighted_vertices = 0
    non_unit_vertices = 0
    single_full_weight_vertices = 0

    for vertex in obj.data.vertices:
        assignments = [
            assignment for assignment in vertex.groups
            if assignment.weight > 1e-6
        ]
        if not assignments:
            unweighted_vertices += 1
            continue
        if len(assignments) > 1:
            multi_weighted_vertices += 1
            continue
        assignment = assignments[0]
        group_name = obj.vertex_groups[assignment.group].name
        if group_name not in RIGID_BONES:
            non_unit_vertices += 1
            continue
        group_vertex_counts[group_name] += 1
        if abs(assignment.weight - 1.0) <= 1e-5:
            single_full_weight_vertices += 1
        else:
            non_unit_vertices += 1

    missing_groups = sorted(
        name for name, count in group_vertex_counts.items() if count == 0
    )
    expected_vertices = len(obj.data.vertices)
    all_vertices_rigid = (
        single_full_weight_vertices == expected_vertices
        and unweighted_vertices == 0
        and multi_weighted_vertices == 0
        and non_unit_vertices == 0
        and not missing_groups
    )
    return {
        "expected_rigid_bones": sorted(RIGID_BONES),
        "group_vertex_counts": {
            name: count for name, count in sorted(group_vertex_counts.items())
        },
        "missing_groups": missing_groups,
        "vertex_count": expected_vertices,
        "single_full_weight_vertices": single_full_weight_vertices,
        "unweighted_vertices": unweighted_vertices,
        "multi_weighted_vertices": multi_weighted_vertices,
        "non_unit_or_non_rigid_vertices": non_unit_vertices,
        "all_vertices_have_one_full_weight": all_vertices_rigid,
    }


def evaluated_world_positions(obj: bpy.types.Object) -> list[Vector]:
    depsgraph = bpy.context.evaluated_depsgraph_get()
    evaluated = obj.evaluated_get(depsgraph)
    mesh = evaluated.to_mesh()
    try:
        return [evaluated.matrix_world @ vertex.co for vertex in mesh.vertices]
    finally:
        evaluated.to_mesh_clear()


def evenly_sample(indices: list[int], limit: int = POSE_SAMPLE_LIMIT) -> list[int]:
    if len(indices) <= limit:
        return indices
    return sorted({
        indices[round(index * (len(indices) - 1) / (limit - 1))]
        for index in range(limit)
    })


def run_pose_deformation_tests(
    body: bpy.types.Object,
    cape: bpy.types.Object,
    rig: bpy.types.Object,
) -> dict[str, Any]:
    """Exercise articulated bones and prove each rigid component preserves shape."""
    scene = bpy.context.scene
    original_frame = scene.frame_current
    scene.frame_set(1)
    original_basis = {
        bone.name: bone.matrix_basis.copy()
        for bone in rig.pose.bones
    }
    original_modes = {bone.name: bone.rotation_mode for bone in rig.pose.bones}
    for bone in rig.pose.bones:
        bone.rotation_mode = "XYZ"
        bone.rotation_euler = (0.0, 0.0, 0.0)

    rigid_rest = evaluated_world_positions(body)
    cape_rest = evaluated_world_positions(cape)

    pose_angles = {
        "UpperArm_L": (0.0, math.radians(28.0), 0.0),
        "LowerArm_R": (0.0, math.radians(-34.0), 0.0),
        "UpperLeg_L": (0.0, math.radians(18.0), 0.0),
        "LowerLeg_R": (0.0, math.radians(-16.0), 0.0),
        "Hood_Tip": (math.radians(18.0), 0.0, 0.0),
        "Cape_01": (math.radians(22.0), 0.0, 0.0),
        "Cape_02": (math.radians(-28.0), 0.0, 0.0),
    }
    for bone_name, rotation in pose_angles.items():
        bone = rig.pose.bones.get(bone_name)
        if bone is None:
            raise RuntimeError(f"Pose validation is missing bone {bone_name!r}.")
        bone.rotation_euler = rotation

    bpy.context.view_layer.update()
    rigid_posed = evaluated_world_positions(body)
    cape_posed = evaluated_world_positions(cape)

    group_index_to_name = {
        group.index: group.name
        for group in body.vertex_groups
        if group.name in RIGID_BONES
    }
    group_vertices: dict[str, list[int]] = {name: [] for name in RIGID_BONES}
    for vertex in body.data.vertices:
        for assignment in vertex.groups:
            name = group_index_to_name.get(assignment.group)
            if name is not None and assignment.weight > 1e-6:
                group_vertices[name].append(vertex.index)

    rigid_errors: dict[str, float] = {}
    rigid_displacements: dict[str, float] = {}
    for bone_name, indices in group_vertices.items():
        samples = evenly_sample(indices)
        max_distance_error = 0.0
        for left_index in range(len(samples)):
            for right_index in range(left_index + 1, len(samples)):
                first = samples[left_index]
                second = samples[right_index]
                rest_distance = (rigid_rest[first] - rigid_rest[second]).length
                posed_distance = (rigid_posed[first] - rigid_posed[second]).length
                max_distance_error = max(
                    max_distance_error, abs(rest_distance - posed_distance)
                )
        rigid_errors[bone_name] = float(max_distance_error)
        rigid_displacements[bone_name] = float(max(
            ((rigid_posed[index] - rigid_rest[index]).length for index in indices),
            default=0.0,
        ))

    cape_max_displacement = max(
        ((posed - rest).length for rest, posed in zip(cape_rest, cape_posed)),
        default=0.0,
    )

    for bone in rig.pose.bones:
        bone.matrix_basis = original_basis[bone.name]
        bone.rotation_mode = original_modes[bone.name]
    scene.frame_set(original_frame)
    bpy.context.view_layer.update()

    max_rigid_error = max(rigid_errors.values(), default=0.0)
    required_pose_bones = ("UpperArm_L", "LowerArm_R", "UpperLeg_L", "LowerLeg_R", "Hood_Tip")
    moved_pose_bones = sorted(
        bone_name for bone_name in required_pose_bones
        if rigid_displacements.get(bone_name, 0.0) > 1e-4
    )
    return {
        "pose_angles_radians": {
            name: list(rotation) for name, rotation in pose_angles.items()
        },
        "rigid_group_max_pair_distance_error_m": rigid_errors,
        "rigid_group_max_displacement_m": rigid_displacements,
        "maximum_rigid_pair_distance_error_m": float(max_rigid_error),
        "required_articulated_groups": list(required_pose_bones),
        "groups_with_measurable_displacement": moved_pose_bones,
        "cape_max_displacement_m": float(cape_max_displacement),
        "rigid_geometry_preserved": max_rigid_error <= RIGID_DISTANCE_TOLERANCE_M,
        "cape_deformed": cape_max_displacement > 1e-4,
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
    arm_rest_bones = [
        f"{segment}_{side}"
        for side in ("L", "R")
        for segment in ("Shoulder", "UpperArm", "LowerArm", "Hand")
    ]
    arm_vertical_deviations = {
        name: float(abs(rig.data.bones[name].head_local.z - rig.data.bones[name].tail_local.z))
        for name in arm_rest_bones
        if rig is not None and rig.type == "ARMATURE" and name in rig.data.bones
    }
    max_arm_vertical_deviation = max(arm_vertical_deviations.values(), default=math.inf)
    check(
        "humanoid_t_pose_alignment",
        len(arm_vertical_deviations) == len(arm_rest_bones)
        and max_arm_vertical_deviation <= 0.001,
        (
            "Maximum rest-pose arm-bone vertical delta: "
            f"{max_arm_vertical_deviation:.6f} m (limit 0.001 m)."
        ),
    )

    weights: dict[str, Any] = {}
    rigid_binding: dict[str, Any] = {}
    pose_report: dict[str, Any] = {}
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
                and report["assigned_vertices"] > 0
                and report["unweighted_vertices"] == 0,
                (
                    f"Parent={report['parent_is_rig']}; armature modifiers="
                    f"{report['armature_modifier_count']}; weighted vertices="
                    f"{report['assigned_vertices']}; unweighted vertices="
                    f"{report['unweighted_vertices']}."
                ),
            )

        if body is not None and body.type == "MESH":
            rigid_binding = rigid_weight_report(body)
            check(
                "rigid_body_one_hot_weights",
                rigid_binding["all_vertices_have_one_full_weight"],
                (
                    f"One full-weight bone per vertex: "
                    f"{rigid_binding['single_full_weight_vertices']}/{rigid_binding['vertex_count']}; "
                    f"unweighted={rigid_binding['unweighted_vertices']}; "
                    f"multi-weighted={rigid_binding['multi_weighted_vertices']}; "
                    f"non-unit/non-rigid={rigid_binding['non_unit_or_non_rigid_vertices']}; "
                    f"missing bone groups={rigid_binding['missing_groups']}."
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

        if body is not None and cape is not None and body.type == "MESH" and cape.type == "MESH":
            pose_report = run_pose_deformation_tests(body, cape, rig)
            check(
                "rigid_parts_preserve_shape_under_pose",
                pose_report["rigid_geometry_preserved"],
                (
                    "Maximum sampled intra-group pair-distance error: "
                    f"{pose_report['maximum_rigid_pair_distance_error_m']:.9f} m; "
                    f"tolerance={RIGID_DISTANCE_TOLERANCE_M:.9f} m."
                ),
            )
            check(
                "limb_and_hood_pose_changes",
                set(pose_report["groups_with_measurable_displacement"])
                == set(pose_report["required_articulated_groups"]),
                (
                    "Groups with measurable pose displacement: "
                    + ", ".join(pose_report["groups_with_measurable_displacement"])
                ),
            )
            check(
                "cape_pose_deformation",
                pose_report["cape_deformed"],
                f"Maximum cape vertex displacement under Cape_01/02 pose: "
                f"{pose_report['cape_max_displacement_m']:.6f} m.",
            )

    hatch: dict[str, Any] = {}
    if door is not None and door.type == "MESH":
        hinge = rig.pose.bones.get("Chest_Hatch") if rig is not None else None
        chest_bone = rig.data.bones.get("Chest") if rig is not None else None
        hinge_data = rig.data.bones.get("Chest_Hatch") if rig is not None else None
        parent_ok = (
            rig is not None
            and door.parent == rig
            and door.parent_type == "BONE"
            and door.parent_bone == "Chest_Hatch"
            and hinge_data is not None
            and hinge_data.parent == chest_bone
        )
        check(
            "hatch_hinge_parent",
            parent_ok,
            (
                f"Door parent type={door.parent_type}; parent bone={door.parent_bone!r}; "
                f"Chest_Hatch is a child of Chest: {hinge_data is not None and hinge_data.parent == chest_bone}."
            ),
        )

        scene = bpy.context.scene
        original_frame = scene.frame_current
        angles: dict[str, float] = {}
        for label, frame in (("closed_start", 1), ("open_mid", 20), ("closed_end", 40)):
            scene.frame_set(frame)
            angles[label] = float(hinge.rotation_euler.y) if hinge is not None else 0.0

        scene.frame_set(original_frame)
        hatch = {
            "action": rig.animation_data.action.name if rig is not None and rig.animation_data and rig.animation_data.action else None,
            "hinge_bone": "Chest_Hatch",
            "rotation_y_radians": angles,
            "hinge_axis": "Chest_Hatch local Y (vertical bone axis)",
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
                f"Vertical hinge Y rotation at frames 1/20/40: {angles['closed_start']:.4f}, "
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
        "arm_rest_pose": {
            "arm_bone_vertical_deviations_m": arm_vertical_deviations,
            "maximum_vertical_deviation_m": float(max_arm_vertical_deviation),
        },
        "rigid_binding": rigid_binding,
        "pose_deformation": pose_report,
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
    fbx_path = Path(args.export_fbx).expanduser().resolve() if args.export_fbx else None

    non_null_paths = [path for path in (report_path, blend_path, fbx_path) if path is not None]
    if len(set(non_null_paths)) != len(non_null_paths):
        print("The JSON, .blend, and FBX outputs must use different paths.", file=sys.stderr)
        return 2

    output_paths = non_null_paths
    existing = [str(path) for path in output_paths if path.exists()]
    if existing and not args.force:
        print(
            "Refusing to overwrite existing output(s): " + ", ".join(existing) +
            ". Choose new paths or pass --force.",
            file=sys.stderr,
        )
        return 2

    report = run_validation()
    report["fbx_export"] = {
        "requested": fbx_path is not None,
        "path": str(fbx_path) if fbx_path is not None else None,
    }
    if fbx_path is not None and report["result"] == "PASS":
        rig = bpy.data.objects.get("SCP_3960_Armature")
        body = bpy.data.objects.get("SCP_3960_Mesh")
        cape = bpy.data.objects.get("Cape")
        door = bpy.data.objects.get("Chest_Hatch_Door")
        if not all(obj is not None for obj in (rig, body, cape, door)):
            raise RuntimeError("FBX export requires the rig, body, cape, and chest hatch objects.")
        fbx_path.parent.mkdir(parents=True, exist_ok=True)
        bpy.ops.object.select_all(action="DESELECT")
        for obj in (rig, body, cape, door):
            obj.select_set(True)
        bpy.context.view_layer.objects.active = rig
        bpy.ops.export_scene.fbx(
            filepath=str(fbx_path),
            use_selection=True,
            object_types={"ARMATURE", "MESH"},
            apply_unit_scale=True,
            apply_scale_options="FBX_SCALE_ALL",
            use_mesh_modifiers=True,
            add_leaf_bones=False,
            use_armature_deform_only=False,
            axis_forward="-Z",
            axis_up="Y",
            bake_anim=True,
            bake_anim_use_all_bones=True,
            bake_anim_use_nla_strips=False,
            bake_anim_use_all_actions=False,
            bake_anim_force_startend_keying=True,
            bake_anim_step=1.0,
            bake_anim_simplify_factor=0.0,
        )
        if not fbx_path.is_file() or fbx_path.stat().st_size == 0:
            raise RuntimeError("Blender FBX exporter did not create a non-empty file.")
        report["fbx_export"]["size_bytes"] = fbx_path.stat().st_size
        print(f"Exported candidate FBX: {fbx_path}")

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
