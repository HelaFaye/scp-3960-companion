"""Re-import smoke test for the generated SCP-3960 FBX candidate.

SPDX-License-Identifier: CC-BY-SA-3.0

Run in a fresh Blender process after export. This verifies the interchange file can be
parsed and retains essential dimensions, armature, one-hot rigid weights, cape weights,
and hatch animation. It is not a Unity Humanoid import or VRChat acceptance test.
"""
from __future__ import annotations

import argparse
import json
import math
import sys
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
REQUIRED_BONES = {
    "Hips", "Spine", "Chest", "Chest_Hatch", "Neck", "Head",
    "Shoulder_L", "UpperArm_L", "LowerArm_L", "Hand_L",
    "Shoulder_R", "UpperArm_R", "LowerArm_R", "Hand_R",
    "UpperLeg_L", "LowerLeg_L", "Foot_L",
    "UpperLeg_R", "LowerLeg_R", "Foot_R",
    "Hood_Tip", "Cape_01", "Cape_02", "Cape_03",
}


def parse_args() -> argparse.Namespace:
    argv = sys.argv
    forwarded = argv[argv.index("--") + 1:] if "--" in argv else []
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--fbx-path", required=True)
    parser.add_argument("--report-json", required=True)
    return parser.parse_args(forwarded)


def find_named(objects: list[bpy.types.Object], name: str) -> bpy.types.Object | None:
    return next((obj for obj in objects if obj.name == name), None)


def world_bounds(meshes: list[bpy.types.Object]) -> dict[str, Any]:
    minimum = Vector((math.inf, math.inf, math.inf))
    maximum = Vector((-math.inf, -math.inf, -math.inf))
    count = 0
    depsgraph = bpy.context.evaluated_depsgraph_get()
    for obj in meshes:
        evaluated = obj.evaluated_get(depsgraph)
        mesh = evaluated.to_mesh()
        try:
            for vertex in mesh.vertices:
                point = evaluated.matrix_world @ vertex.co
                minimum.x = min(minimum.x, point.x)
                minimum.y = min(minimum.y, point.y)
                minimum.z = min(minimum.z, point.z)
                maximum.x = max(maximum.x, point.x)
                maximum.y = max(maximum.y, point.y)
                maximum.z = max(maximum.z, point.z)
                count += 1
        finally:
            evaluated.to_mesh_clear()
    dimensions = maximum - minimum
    return {
        "minimum_m": list(minimum),
        "maximum_m": list(maximum),
        "dimensions_m": list(dimensions),
        "height_m": float(dimensions.z),
        "vertex_count": count,
    }


def action_fcurves(action: bpy.types.Action | None) -> list[Any]:
    """Return F-curves from legacy actions or Blender 5.x layered action slots."""
    if action is None:
        return []

    legacy_curves = getattr(action, "fcurves", None)
    if legacy_curves is not None:
        return list(legacy_curves)

    curves: list[Any] = []
    slots = getattr(action, "slots", ())
    layers = getattr(action, "layers", ())
    for slot in slots:
        for layer in layers:
            for strip in layer.strips:
                channelbag_lookup = getattr(strip, "channelbag", None)
                if channelbag_lookup is None:
                    continue
                try:
                    channelbag = channelbag_lookup(slot)
                except (TypeError, RuntimeError):
                    channelbag = None
                if channelbag is not None:
                    curves.extend(list(channelbag.fcurves))
    return curves


def action_group_names(action: bpy.types.Action | None) -> list[str]:
    return sorted({
        curve.group.name
        for curve in action_fcurves(action)
        if curve.group is not None
    })


def rigid_weights(body: bpy.types.Object) -> dict[str, Any]:
    group_counts = {name: 0 for name in RIGID_BONES}
    unweighted = multi = invalid = full = 0
    for vertex in body.data.vertices:
        assignments = [item for item in vertex.groups if item.weight > 1e-6]
        if not assignments:
            unweighted += 1
            continue
        if len(assignments) != 1:
            multi += 1
            continue
        item = assignments[0]
        name = body.vertex_groups[item.group].name
        if name not in RIGID_BONES or abs(item.weight - 1.0) > 1e-5:
            invalid += 1
            continue
        group_counts[name] += 1
        full += 1
    missing = sorted(name for name, count in group_counts.items() if count == 0)
    return {
        "group_vertex_counts": group_counts,
        "missing_groups": missing,
        "vertex_count": len(body.data.vertices),
        "one_hot_full_weight_vertices": full,
        "unweighted_vertices": unweighted,
        "multi_weighted_vertices": multi,
        "invalid_vertices": invalid,
        "pass": (
            full == len(body.data.vertices)
            and not unweighted and not multi and not invalid and not missing
        ),
    }


def main() -> int:
    args = parse_args()
    fbx_path = Path(args.fbx_path).expanduser().resolve()
    report_path = Path(args.report_json).expanduser().resolve()
    if not fbx_path.is_file():
        raise FileNotFoundError(f"FBX input does not exist: {fbx_path}")
    if report_path.exists():
        raise FileExistsError(f"Refusing to overwrite FBX import report: {report_path}")

    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.fbx(filepath=str(fbx_path), use_anim=True)

    objects = list(bpy.context.scene.objects)
    meshes = [obj for obj in objects if obj.type == "MESH"]
    rigs = [obj for obj in objects if obj.type == "ARMATURE"]
    body = find_named(meshes, "SCP_3960_Mesh")
    cape = find_named(meshes, "Cape")
    door = find_named(meshes, "Chest_Hatch_Door")
    rig = rigs[0] if rigs else None

    checks: list[dict[str, Any]] = []

    def check(name: str, passed: bool, detail: str) -> None:
        checks.append({"name": name, "passed": bool(passed), "detail": detail})

    check("armature_imported", rig is not None, f"Imported armatures: {len(rigs)}.")
    check("body_mesh_imported", body is not None, "SCP_3960_Mesh imported.")
    check("cape_mesh_imported", cape is not None, "Cape imported as a separate mesh.")
    check("hatch_mesh_imported", door is not None, "Chest_Hatch_Door imported separately.")

    bone_names = {bone.name for bone in rig.data.bones} if rig is not None else set()
    missing_bones = sorted(REQUIRED_BONES - bone_names)
    check(
        "required_bones_preserved",
        not missing_bones,
        "Missing imported bones: " + (", ".join(missing_bones) if missing_bones else "none."),
    )

    bounds = world_bounds(meshes) if meshes else None
    height = bounds["height_m"] if bounds else 0.0
    check(
        "fbx_height_preserved",
        bounds is not None and abs(height - TARGET_HEIGHT_M) <= HEIGHT_TOLERANCE_M,
        f"Imported evaluated height {height:.6f} m; expected 0.310 m ±0.002 m.",
    )

    rigid_report: dict[str, Any] = {}
    if body is not None:
        rigid_report = rigid_weights(body)
        check(
            "fbx_rigid_one_hot_weights_preserved",
            rigid_report["pass"],
            (
                f"One-hot vertices={rigid_report['one_hot_full_weight_vertices']}/"
                f"{rigid_report['vertex_count']}; missing groups={rigid_report['missing_groups']}; "
                f"unweighted={rigid_report['unweighted_vertices']}; "
                f"multi-weighted={rigid_report['multi_weighted_vertices']}; "
                f"invalid={rigid_report['invalid_vertices']}."
            ),
        )
        body_modifiers = [
            modifier for modifier in body.modifiers
            if modifier.type == "ARMATURE" and (rig is None or modifier.object == rig)
        ]
        check(
            "fbx_body_armature_modifier",
            len(body_modifiers) >= 1,
            f"Body armature modifiers targeting imported rig: {len(body_modifiers)}.",
        )

    cape_weight_totals: dict[str, float] = {}
    if cape is not None:
        cape_weight_totals = {name: 0.0 for name in ("Cape_01", "Cape_02", "Cape_03")}
        for vertex in cape.data.vertices:
            for assignment in vertex.groups:
                name = cape.vertex_groups[assignment.group].name
                if name in cape_weight_totals:
                    cape_weight_totals[name] += assignment.weight
        cape_modifiers = [
            modifier for modifier in cape.modifiers
            if modifier.type == "ARMATURE" and (rig is None or modifier.object == rig)
        ]
        check(
            "fbx_cape_deformation_contract",
            len(cape_modifiers) >= 1 and all(value > 1e-6 for value in cape_weight_totals.values()),
            f"Cape chain totals={cape_weight_totals}; armature modifiers={len(cape_modifiers)}.",
        )

    imported_hinge = rig.data.bones.get("Chest_Hatch") if rig is not None else None
    imported_chest = rig.data.bones.get("Chest") if rig is not None else None
    door_parent_ok = (
        door is not None
        and rig is not None
        and door.parent == rig
        and door.parent_type == "BONE"
        and door.parent_bone == "Chest_Hatch"
        and imported_hinge is not None
        and imported_hinge.parent == imported_chest
    )
    check(
        "fbx_hatch_bone_parent",
        door_parent_ok,
        (
            f"Door parent type={door.parent_type if door else None}; "
            f"parent bone={door.parent_bone if door else None}; "
            f"Chest_Hatch child of Chest={imported_hinge is not None and imported_hinge.parent == imported_chest}."
        ),
    )
    action_inventory = []
    for imported_action in bpy.data.actions:
        action_inventory.append({
            "name": imported_action.name,
            "groups": action_group_names(imported_action),
            "fcurves": [
                {
                    "data_path": curve.data_path,
                    "array_index": curve.array_index,
                    "keyframe_count": len(curve.keyframe_points),
                    "group": curve.group.name if curve.group else None,
                }
                for curve in action_fcurves(imported_action)
            ],
        })

    object_animation_inventory = []
    for obj in objects:
        animation_data = obj.animation_data
        if animation_data is None:
            continue
        object_animation_inventory.append({
            "object": obj.name,
            "active_action": animation_data.action.name if animation_data.action else None,
            "nla_tracks": [
                {
                    "name": track.name,
                    "strips": [
                        {
                            "name": strip.name,
                            "action": strip.action.name if strip.action else None,
                        }
                        for strip in track.strips
                    ],
                }
                for track in animation_data.nla_tracks
            ],
        })

    rig_animation = rig.animation_data if rig else None
    rig_action = rig_animation.action if rig_animation else None
    rig_nla_actions = [
        strip.action
        for track in (rig_animation.nla_tracks if rig_animation else [])
        for strip in track.strips
        if strip.action is not None
    ]
    hatch_actions = ([rig_action] if rig_action is not None else []) + rig_nla_actions
    hatch_rotation_curves = [
        {
            "action": imported_action.name,
            "data_path": curve.data_path,
            "array_index": curve.array_index,
            "keyframe_count": len(curve.keyframe_points),
        }
        for imported_action in hatch_actions
        for curve in action_fcurves(imported_action)
        if "Chest_Hatch" in curve.data_path and curve.data_path.startswith("pose.bones")
        and "rotation" in curve.data_path
    ]
    animated_rotation = bool(hatch_rotation_curves)
    check(
        "fbx_hatch_animation_imported",
        animated_rotation,
        (
            f"Armature action={rig_action.name if rig_action else None}; "
            f"armature NLA action count={len(rig_nla_actions)}; "
            f"Chest_Hatch rotation curves={len(hatch_rotation_curves)}."
        ),
    )

    passed = sum(item["passed"] for item in checks)
    report = {
        "blender_version": bpy.app.version_string,
        "fbx_path": str(fbx_path),
        "fbx_size_bytes": fbx_path.stat().st_size,
        "imported_object_names": sorted(obj.name for obj in objects),
        "bounds": bounds,
        "rigid_weights": rigid_report,
        "cape_chain_weight_totals": cape_weight_totals,
        "actions": action_inventory,
        "object_animation": object_animation_inventory,
        "hatch_rotation_curves": hatch_rotation_curves,
        "checks": checks,
        "passed_checks": passed,
        "failed_checks": len(checks) - passed,
        "result": "PASS" if passed == len(checks) else "FAIL",
    }
    report_path.parent.mkdir(parents=True, exist_ok=True)
    report_path.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(report, indent=2))
    return 0 if report["result"] == "PASS" else 1


if __name__ == "__main__":
    raise SystemExit(main())
