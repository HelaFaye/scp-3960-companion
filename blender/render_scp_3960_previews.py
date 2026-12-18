"""Render deterministic QA previews of the generated SCP-3960 Blender scene.

SPDX-License-Identifier: CC-BY-SA-3.0

The script loads the CI-generated .blend, adds temporary camera/light objects in memory,
and renders neutral views, the animated hatch-open pose, and a controlled articulation pose.
It does not save or modify the source .blend file.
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


def parse_args() -> argparse.Namespace:
    argv = sys.argv
    forwarded = argv[argv.index("--") + 1:] if "--" in argv else []
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--blend-path", required=True)
    parser.add_argument("--output-dir", required=True)
    return parser.parse_args(forwarded)


def aim_at(obj: bpy.types.Object, target: tuple[float, float, float]) -> None:
    direction = Vector(target) - obj.location
    obj.rotation_euler = direction.to_track_quat("-Z", "Y").to_euler()


def add_area_light(
    name: str,
    location: tuple[float, float, float],
    energy: float,
    size: float,
) -> bpy.types.Object:
    data = bpy.data.lights.new(name=name, type="AREA")
    data.energy = energy
    data.shape = "DISK"
    data.size = size
    obj = bpy.data.objects.new(name, data)
    bpy.context.scene.collection.objects.link(obj)
    obj.location = location
    aim_at(obj, (0.0, 0.0, 0.16))
    return obj


def add_camera(
    name: str,
    location: tuple[float, float, float],
    target: tuple[float, float, float],
    *,
    ortho_scale: float = 0.39,
) -> bpy.types.Object:
    data = bpy.data.cameras.new(name=name)
    data.type = "ORTHO"
    data.ortho_scale = ortho_scale
    obj = bpy.data.objects.new(name, data)
    bpy.context.scene.collection.objects.link(obj)
    obj.location = location
    aim_at(obj, target)
    bpy.context.scene.camera = obj
    return obj


def render_view(
    scene: bpy.types.Scene,
    camera: bpy.types.Object,
    output_path: Path,
    frame: int,
    pose: dict[str, tuple[float, float, float]] | None = None,
    rig: bpy.types.Object | None = None,
) -> dict[str, Any]:
    scene.frame_set(frame)
    if pose and rig is not None:
        for name, rotation in pose.items():
            bone = rig.pose.bones.get(name)
            if bone is None:
                raise RuntimeError(f"Preview pose references missing bone {name!r}.")
            bone.rotation_mode = "XYZ"
            bone.rotation_euler = rotation
    bpy.context.view_layer.update()
    scene.camera = camera
    scene.render.filepath = str(output_path)
    bpy.ops.render.render(write_still=True)
    if not output_path.is_file() or output_path.stat().st_size == 0:
        raise RuntimeError(f"Preview render was not created: {output_path}")
    return {
        "file": output_path.name,
        "bytes": output_path.stat().st_size,
        "frame": frame,
        "pose": {name: list(value) for name, value in (pose or {}).items()},
    }


def main() -> int:
    args = parse_args()
    blend_path = Path(args.blend_path).expanduser().resolve()
    output_dir = Path(args.output_dir).expanduser().resolve()
    if not blend_path.is_file():
        raise FileNotFoundError(f"Blender project does not exist: {blend_path}")
    output_dir.mkdir(parents=True, exist_ok=True)

    bpy.ops.wm.open_mainfile(filepath=str(blend_path))
    scene = bpy.context.scene
    rig = bpy.data.objects.get("SCP_3960_Armature")
    if rig is None or rig.type != "ARMATURE":
        raise RuntimeError("Preview render requires SCP_3960_Armature.")

    scene.render.engine = "CYCLES"
    scene.cycles.device = "CPU"
    scene.cycles.samples = 16
    scene.cycles.use_denoising = True
    scene.render.resolution_x = 640
    scene.render.resolution_y = 640
    scene.render.resolution_percentage = 100
    scene.render.image_settings.file_format = "PNG"
    scene.render.image_settings.color_mode = "RGB"
    scene.render.film_transparent = False
    scene.render.image_settings.color_depth = "8"
    scene.view_settings.view_transform = "Standard"

    world = scene.world
    if world is None:
        world = bpy.data.worlds.new("SCP3960_Preview_World")
        scene.world = world
    world.use_nodes = True
    background = world.node_tree.nodes.get("Background")
    background.inputs["Color"].default_value = (0.018, 0.020, 0.026, 1.0)
    background.inputs["Strength"].default_value = 0.35

    add_area_light("SCP3960_Preview_Key", (0.35, -0.50, 0.52), 12.0, 0.34)
    add_area_light("SCP3960_Preview_Fill", (-0.42, -0.32, 0.28), 6.0, 0.40)
    add_area_light("SCP3960_Preview_Rim", (0.0, 0.42, 0.48), 10.0, 0.30)

    neutral_pose = {
        bone.name: bone.matrix_basis.copy()
        for bone in rig.pose.bones
    }
    original_frame = scene.frame_current
    views = [
        ("front-neutral.png", (0.0, -0.90, 0.18), (0.0, 0.0, 0.155), 1, None),
        ("side-neutral.png", (0.90, 0.0, 0.18), (0.0, 0.0, 0.155), 1, None),
        ("three-quarter-neutral.png", (0.66, -0.74, 0.20), (0.0, 0.0, 0.155), 1, None),
        ("front-hatch-open.png", (0.0, -0.90, 0.18), (0.0, 0.0, 0.155), 20, None),
        ("head-closeup-front.png", (0.0, -0.50, 0.277), (0.0, 0.0, 0.277), 1, None),
        (
            "three-quarter-articulated.png",
            (0.66, -0.74, 0.20),
            (0.0, 0.0, 0.155),
            1,
            {
                "UpperArm_L": (0.0, math.radians(24.0), 0.0),
                "LowerArm_R": (0.0, math.radians(-28.0), 0.0),
                "UpperLeg_L": (0.0, math.radians(12.0), 0.0),
                "Cape_01": (math.radians(18.0), 0.0, 0.0),
                "Cape_02": (math.radians(-20.0), 0.0, 0.0),
            },
        ),
    ]
    renders = []
    try:
        for filename, location, target, frame, pose in views:
            closeup = filename == "head-closeup-front.png"
            camera = add_camera(
                "SCP3960_Camera_" + filename.replace(".png", "").replace("-", "_"),
                location,
                target,
                ortho_scale=0.115 if closeup else 0.39,
            )
            renders.append(
                render_view(
                    scene,
                    camera,
                    output_dir / filename,
                    frame,
                    pose=pose,
                    rig=rig,
                )
            )
            bpy.data.objects.remove(camera, do_unlink=True)
    finally:
        for bone in rig.pose.bones:
            bone.matrix_basis = neutral_pose[bone.name]
        scene.frame_set(original_frame)
        bpy.context.view_layer.update()

    body = bpy.data.objects.get("SCP_3960_Mesh")
    material_slots = []
    material_usage: dict[str, int] = {}
    if body is not None:
        material_names = {
            index: (slot.material.name if slot.material else None)
            for index, slot in enumerate(body.material_slots)
        }
        for polygon in body.data.polygons:
            name = material_names.get(polygon.material_index)
            if name is not None:
                material_usage[name] = material_usage.get(name, 0) + 1
        for index, slot in enumerate(body.material_slots):
            material = slot.material
            shader = (
                material.node_tree.nodes.get("Principled BSDF")
                if material and material.use_nodes and material.node_tree
                else None
            )
            material_slots.append({
                "index": index,
                "name": material.name if material else None,
                "polygon_count": material_usage.get(material.name, 0) if material else 0,
                "diffuse_color": list(material.diffuse_color) if material else None,
                "principled_base_color": list(shader.inputs["Base Color"].default_value)
                    if shader and "Base Color" in shader.inputs else None,
                "metallic": float(shader.inputs["Metallic"].default_value)
                    if shader and "Metallic" in shader.inputs else None,
                "roughness": float(shader.inputs["Roughness"].default_value)
                    if shader and "Roughness" in shader.inputs else None,
            })

    report = {
        "blender_version": bpy.app.version_string,
        "source_blend": str(blend_path),
        "render_engine": scene.render.engine,
        "device": scene.cycles.device,
        "resolution": [scene.render.resolution_x, scene.render.resolution_y],
        "samples": scene.cycles.samples,
        "body_material_slots": material_slots,
        "body_material_polygon_usage": material_usage,
        "renders": renders,
        "result": "PASS" if len(renders) == len(views) else "FAIL",
    }
    report_path = output_dir / "preview-report.json"
    report_path.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(report, indent=2))
    return 0 if report["result"] == "PASS" else 1


if __name__ == "__main__":
    raise SystemExit(main())
