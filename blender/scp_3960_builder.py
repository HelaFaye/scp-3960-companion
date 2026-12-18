"""Procedural Blender builder for a 0.310 m SCP-3960 fan-avatar adaptation.

Run in Blender 4.5 LTS from a disposable empty file or a background process using
--factory-startup. This script calls read_factory_settings(use_empty=True), replacing
the current file with an empty scene before building. Never run it in an existing
user project. See docs/blender-validation.md for the isolated build + report command.

The generated character is a stylized implementation based on the project brief. It does not
reproduce an official model or use third-party reference images. The chest door is a separate
animated object; the cavity contains only decorative rune geometry, no wires or power source.

SPDX-License-Identifier: CC-BY-SA-3.0
"""

from __future__ import annotations

import math

import bpy
import bmesh
from mathutils import Vector


MODEL_HEIGHT_M = 0.310
EYE_COLOR_HEX = "#D9F5FF"

RIGID_PART_BONES = {
    "Head_Core": "Head",
    "Eye_L": "Head",
    "Eye_R": "Head",
    "Hood_Dome": "Head",
    "Hood_Point": "Hood_Tip",
    "Neck_Rod": "Neck",
    "Chest_Back_Shell": "Chest",
    "Chest_Side_L": "Chest",
    "Chest_Side_R": "Chest",
    "Chest_Top_Rail": "Chest",
    "Chest_Bottom_Rail": "Chest",
    "Cavity_Back_Wall": "Chest",
    "Cavity_Floor": "Chest",
    "Cavity_Ceiling": "Chest",
    "Rune_Ring_1": "Chest",
    "Rune_Ring_2": "Chest",
    "Rune_Ring_3": "Chest",
    "Rune_Glyph_01": "Chest",
    "Rune_Glyph_02": "Chest",
    "Rune_Glyph_03": "Chest",
    "Rune_Glyph_04": "Chest",
    "Rune_Glyph_05": "Chest",
    "Rune_Glyph_06": "Chest",
    "Rune_Glyph_07": "Chest",
    "Rune_Glyph_08": "Chest",
    "Waist_Belt": "Hips",
    "Pelvis_Block": "Hips",
    "Shoulder_Joint_L": "Shoulder_L",
    "Shoulder_Joint_R": "Shoulder_R",
    "UpperArm_Rod_L": "UpperArm_L",
    "UpperArm_Rod_R": "UpperArm_R",
    "Elbow_Joint_L": "LowerArm_L",
    "Elbow_Joint_R": "LowerArm_R",
    "Forearm_Bracer_L": "LowerArm_L",
    "Forearm_Bracer_R": "LowerArm_R",
    "Hand_Block_L": "Hand_L",
    "Hand_Block_R": "Hand_R",
    "Hip_Joint_L": "UpperLeg_L",
    "Hip_Joint_R": "UpperLeg_R",
    "Thigh_Rod_L": "UpperLeg_L",
    "Thigh_Rod_R": "UpperLeg_R",
    "Knee_Joint_L": "LowerLeg_L",
    "Knee_Joint_R": "LowerLeg_R",
    "Shin_Greave_L": "LowerLeg_L",
    "Shin_Greave_R": "LowerLeg_R",
    "Foot_Boot_L": "Foot_L",
    "Foot_Boot_R": "Foot_R",
}


def srgb_channel_to_linear(value: float) -> float:
    value /= 255.0
    if value <= 0.04045:
        return value / 12.92
    return ((value + 0.055) / 1.055) ** 2.4


def hex_rgba(value: str, alpha: float = 1.0) -> tuple[float, float, float, float]:
    text = value.lstrip("#")
    if len(text) != 6:
        raise ValueError(f"expected six-digit RGB hex color, got {value!r}")
    channels = [int(text[index : index + 2], 16) for index in (0, 2, 4)]
    return (*[srgb_channel_to_linear(channel) for channel in channels], alpha)


def clear_scene() -> None:
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.context.scene.unit_settings.system = "METRIC"
    bpy.context.scene.unit_settings.scale_length = 1.0
    bpy.context.scene.render.fps = 30


def create_material(
    name: str,
    base_hex: str,
    *,
    metallic: float = 0.0,
    roughness: float = 0.5,
    emission_hex: str | None = None,
    emission_strength: float = 0.0,
) -> bpy.types.Material:
    material = bpy.data.materials.new(name=name)
    material.diffuse_color = hex_rgba(base_hex)
    material.use_nodes = True
    shader = material.node_tree.nodes.get("Principled BSDF")
    shader.inputs["Base Color"].default_value = hex_rgba(base_hex)
    shader.inputs["Metallic"].default_value = metallic
    shader.inputs["Roughness"].default_value = roughness
    if emission_hex is not None and emission_strength > 0.0:
        if "Emission Color" in shader.inputs:
            shader.inputs["Emission Color"].default_value = hex_rgba(emission_hex)
            shader.inputs["Emission Strength"].default_value = emission_strength
        elif "Emission" in shader.inputs:
            shader.inputs["Emission"].default_value = hex_rgba(emission_hex)
            if "Emission Strength" in shader.inputs:
                shader.inputs["Emission Strength"].default_value = emission_strength
    return material


def add_bevel(obj: bpy.types.Object, width: float = 0.0012, segments: int = 2) -> None:
    modifier = obj.modifiers.new(name="Edge_Radius", type="BEVEL")
    modifier.width = width
    modifier.segments = segments
    modifier.limit_method = "ANGLE"


def make_box(
    name: str,
    size: tuple[float, float, float],
    location: tuple[float, float, float],
    material: bpy.types.Material,
    *,
    bevel: bool = True,
    taper_top: float = 1.0,
    taper_bottom: float = 1.0,
) -> bpy.types.Object:
    mesh = bpy.data.meshes.new(name)
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.collection.objects.link(obj)
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    sx, sy, sz = size
    for vertex in bm.verts:
        taper = taper_top if vertex.co.z > 0.0 else taper_bottom
        vertex.co.x *= sx * taper
        vertex.co.y *= sy * taper
        vertex.co.z *= sz
    bm.to_mesh(mesh)
    bm.free()
    obj.location = location
    obj.data.materials.append(material)
    if bevel:
        add_bevel(obj)
    return obj


def make_cylinder(
    name: str,
    radius_bottom: float,
    radius_top: float,
    depth: float,
    location: tuple[float, float, float],
    material: bpy.types.Material,
    *,
    rotation: tuple[float, float, float] = (0.0, 0.0, 0.0),
    vertices: int = 16,
) -> bpy.types.Object:
    mesh = bpy.data.meshes.new(name)
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.collection.objects.link(obj)
    bm = bmesh.new()
    bmesh.ops.create_cone(
        bm,
        cap_ends=True,
        cap_tris=False,
        segments=vertices,
        radius1=radius_bottom,
        radius2=radius_top,
        depth=depth,
    )
    bm.to_mesh(mesh)
    bm.free()
    obj.location = location
    obj.rotation_euler = rotation
    obj.data.materials.append(material)
    return obj


def make_sphere(
    name: str,
    radius: float,
    location: tuple[float, float, float],
    material: bpy.types.Material,
    *,
    segments: int = 20,
    rings: int = 12,
) -> bpy.types.Object:
    mesh = bpy.data.meshes.new(name)
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.collection.objects.link(obj)
    bm = bmesh.new()
    bmesh.ops.create_uvsphere(bm, u_segments=segments, v_segments=rings, radius=radius)
    bm.to_mesh(mesh)
    bm.free()
    obj.location = location
    obj.data.materials.append(material)
    for polygon in mesh.polygons:
        polygon.use_smooth = True
    return obj


def make_hood(material: bpy.types.Material) -> list[bpy.types.Object]:
    dome = make_sphere(
        "Hood_Dome",
        0.034,
        (0.0, 0.002, 0.272),
        material,
        segments=24,
        rings=16,
    )
    dome.scale = (1.0, 1.04, 1.0)

    # The original full sphere enclosed the face and hid the eyes in every
    # front view. Cut away the forward hemisphere to make a real open-front
    # hood/cowl around the face void.
    bm = bmesh.new()
    bm.from_mesh(dome.data)
    front_faces = [
        face for face in bm.faces
        if face.calc_center_median().y < -0.012
    ]
    bmesh.ops.delete(bm, geom=front_faces, context="FACES")
    bm.to_mesh(dome.data)
    bm.free()
    solidify = dome.modifiers.new(name="Hood_Shell_Thickness", type="SOLIDIFY")
    solidify.thickness = 0.0018
    solidify.offset = -1.0
    add_bevel(dome, width=0.0006, segments=2)

    point = make_cylinder(
        "Hood_Point",
        radius_bottom=0.027,
        radius_top=0.001,
        depth=0.040,
        location=(0.0, 0.006, 0.290),
        material=material,
        vertices=20,
    )
    point.rotation_euler.x = math.radians(-7.0)
    return [dome, point]


def make_cape(material: bpy.types.Material) -> bpy.types.Object:
    mesh = bpy.data.meshes.new("Cape_Mesh")
    obj = bpy.data.objects.new("Cape", mesh)
    bpy.context.collection.objects.link(obj)
    bm = bmesh.new()
    rows, columns = 12, 15
    top_z, bottom_z = 0.246, 0.045
    grid: list[list[bmesh.types.BMVert]] = []
    for row in range(rows):
        t = row / (rows - 1)
        z = top_z * (1.0 - t) + bottom_z * t
        width = 0.040 * (1.0 - t) + 0.086 * t
        depth = 0.018 * (1.0 - t) + 0.032 * t
        y_offset = 0.012 + t * 0.026
        row_vertices = []
        for column in range(columns):
            u = (column / (columns - 1)) * 2.0 - 1.0
            angle = u * (math.pi * 0.45)
            fold = 0.0040 * math.cos(u * math.pi * 4.0) * t
            x = math.sin(angle) * width
            y = y_offset + math.cos(angle) * depth - depth * 0.35 + fold
            row_vertices.append(bm.verts.new((x, y, z)))
        grid.append(row_vertices)
    for row in range(rows - 1):
        for column in range(columns - 1):
            bm.faces.new(
                (
                    grid[row][column],
                    grid[row][column + 1],
                    grid[row + 1][column + 1],
                    grid[row + 1][column],
                )
            )
    bm.to_mesh(mesh)
    bm.free()
    obj.data.materials.append(material)
    solidify = obj.modifiers.new(name="Fabric_Thickness", type="SOLIDIFY")
    solidify.thickness = 0.002
    subdiv = obj.modifiers.new(name="Fabric_Soften", type="SUBSURF")
    subdiv.levels = 1
    return obj


def make_polyline(
    name: str,
    points: list[tuple[float, float, float]],
    material: bpy.types.Material,
    *,
    radius: float = 0.00055,
) -> bpy.types.Object:
    curve = bpy.data.curves.new(name, type="CURVE")
    curve.dimensions = "3D"
    curve.resolution_u = 1
    curve.bevel_depth = radius
    curve.bevel_resolution = 2
    spline = curve.splines.new("POLY")
    spline.points.add(len(points) - 1)
    for point, coordinate in zip(spline.points, points):
        point.co = (*coordinate, 1.0)
    obj = bpy.data.objects.new(name, curve)
    bpy.context.collection.objects.link(obj)
    obj.data.materials.append(material)
    return obj


def make_rune_cavity(
    armor_material: bpy.types.Material,
    rune_material: bpy.types.Material,
) -> list[bpy.types.Object]:
    parts = [
        make_box("Cavity_Back_Wall", (0.048, 0.003, 0.044), (0.0, 0.009, 0.210), armor_material),
        make_box("Cavity_Floor", (0.048, 0.027, 0.003), (0.0, -0.004, 0.188), armor_material),
        make_box("Cavity_Ceiling", (0.048, 0.027, 0.003), (0.0, -0.004, 0.232), armor_material),
    ]

    # The circles face toward the front (-Y); these are decorative etched glyph paths.
    for index, radius in enumerate((0.014, 0.010, 0.006)):
        circle_points = []
        for step in range(65):
            angle = (step / 64.0) * math.tau
            circle_points.append(
                (math.cos(angle) * radius, 0.0068, 0.210 + math.sin(angle) * radius)
            )
        parts.append(make_polyline(f"Rune_Ring_{index + 1}", circle_points, rune_material))

    glyph_paths = [
        [(-0.020, 0.0067, 0.220), (-0.012, 0.0067, 0.214), (-0.020, 0.0067, 0.202)],
        [(0.020, 0.0067, 0.220), (0.012, 0.0067, 0.214), (0.020, 0.0067, 0.202)],
        [(-0.021, 0.0067, 0.210), (-0.014, 0.0067, 0.210), (-0.010, 0.0067, 0.216)],
        [(0.021, 0.0067, 0.210), (0.014, 0.0067, 0.210), (0.010, 0.0067, 0.216)],
        [(-0.007, 0.0067, 0.224), (0.0, 0.0067, 0.229), (0.007, 0.0067, 0.224)],
        [(-0.007, 0.0067, 0.196), (0.0, 0.0067, 0.191), (0.007, 0.0067, 0.196)],
        [(-0.018, 0.0067, 0.226), (0.0, 0.0067, 0.219), (0.018, 0.0067, 0.226)],
        [(-0.018, 0.0067, 0.194), (0.0, 0.0067, 0.201), (0.018, 0.0067, 0.194)],
    ]
    for index, points in enumerate(glyph_paths):
        parts.append(make_polyline(f"Rune_Glyph_{index + 1:02d}", points, rune_material))
    return parts


def make_chest_shell(armor: bpy.types.Material) -> list[bpy.types.Object]:
    # A hollow frame leaves a real opening behind the separate hatch door.
    return [
        make_box("Chest_Back_Shell", (0.068, 0.008, 0.058), (0.0, 0.018, 0.210), armor),
        make_box("Chest_Side_L", (0.008, 0.040, 0.058), (-0.030, -0.001, 0.210), armor),
        make_box("Chest_Side_R", (0.008, 0.040, 0.058), (0.030, -0.001, 0.210), armor),
        make_box("Chest_Top_Rail", (0.055, 0.040, 0.007), (0.0, -0.001, 0.235), armor),
        make_box("Chest_Bottom_Rail", (0.055, 0.040, 0.007), (0.0, -0.001, 0.185), armor),
    ]


def make_chest_door(armor: bpy.types.Material, rig: bpy.types.Object) -> bpy.types.Object:
    door = make_box(
        "Chest_Hatch_Door",
        (0.052, 0.004, 0.046),
        (0.0, -0.0235, 0.210),
        armor,
        bevel=True,
    )
    # Preserve the closed pose while making the left edge the hinge pivot.
    hinge_world = Vector((-0.026, -0.0235, 0.210))
    bpy.context.scene.cursor.location = hinge_world
    bpy.ops.object.select_all(action="DESELECT")
    door.select_set(True)
    bpy.context.view_layer.objects.active = door
    bpy.ops.object.origin_set(type="ORIGIN_CURSOR")
    world_matrix = door.matrix_world.copy()
    door.parent = rig
    door.parent_type = "BONE"
    door.parent_bone = "Chest_Hatch"
    door.matrix_world = world_matrix

    # Animate a dedicated hinge bone, not the mesh object's transform. This keeps
    # the rotation on the armature action channel so FBX/Unity can preserve it.
    hinge = rig.pose.bones["Chest_Hatch"]
    hinge.rotation_mode = "XYZ"
    # A Blender bone's local Y axis follows its head-to-tail direction. The
    # hinge bone is vertical, so rotate about local Y to swing the door sideways
    # around its vertical hinge rather than pitching it down over the cavity.
    hinge.rotation_euler.y = 0.0
    hinge.keyframe_insert(data_path="rotation_euler", index=1, frame=1, group="Chest Hatch")
    hinge.rotation_euler.y = math.radians(-82.0)
    hinge.keyframe_insert(data_path="rotation_euler", index=1, frame=20, group="Chest Hatch")
    hinge.rotation_euler.y = 0.0
    hinge.keyframe_insert(data_path="rotation_euler", index=1, frame=40, group="Chest Hatch")
    return door


def build_armature() -> bpy.types.Object:
    armature_data = bpy.data.armatures.new("SCP_3960_Armature")
    armature = bpy.data.objects.new("SCP_3960_Armature", armature_data)
    bpy.context.collection.objects.link(armature)
    bpy.context.view_layer.objects.active = armature
    armature.select_set(True)
    bpy.ops.object.mode_set(mode="EDIT")

    bones = [
        ("Hips", None, (0.0, 0.0, 0.145), (0.0, 0.0, 0.168)),
        ("Spine", "Hips", (0.0, 0.0, 0.168), (0.0, 0.0, 0.195)),
        ("Chest", "Spine", (0.0, 0.0, 0.195), (0.0, 0.0, 0.235)),
        ("Chest_Hatch", "Chest", (-0.026, -0.0235, 0.210), (-0.026, -0.0235, 0.230)),
        ("Neck", "Chest", (0.0, 0.0, 0.235), (0.0, 0.0, 0.252)),
        ("Head", "Neck", (0.0, 0.0, 0.252), (0.0, 0.0, 0.298)),
        ("Hood_Tip", "Head", (0.0, 0.004, 0.286), (0.0, 0.018, 0.309)),
        ("Cape_01", "Chest", (0.0, 0.020, 0.235), (0.0, 0.027, 0.175)),
        ("Cape_02", "Cape_01", (0.0, 0.027, 0.175), (0.0, 0.034, 0.110)),
        ("Cape_03", "Cape_02", (0.0, 0.034, 0.110), (0.0, 0.043, 0.045)),
    ]
    for side, sign in (("L", 1), ("R", -1)):
        bones.extend(
            [
                (f"Shoulder_{side}", "Chest", (sign * 0.015, 0.0, 0.230), (sign * 0.043, 0.0, 0.230)),
                (f"UpperArm_{side}", f"Shoulder_{side}", (sign * 0.043, 0.0, 0.230), (sign * 0.078, 0.0, 0.230)),
                (f"LowerArm_{side}", f"UpperArm_{side}", (sign * 0.078, 0.0, 0.230), (sign * 0.121, -0.002, 0.230)),
                (f"Hand_{side}", f"LowerArm_{side}", (sign * 0.121, -0.002, 0.230), (sign * 0.141, -0.003, 0.230)),
                (f"UpperLeg_{side}", "Hips", (sign * 0.020, 0.0, 0.140), (sign * 0.021, 0.0, 0.083)),
                (f"LowerLeg_{side}", f"UpperLeg_{side}", (sign * 0.021, 0.0, 0.083), (sign * 0.021, 0.001, 0.014)),
                (f"Foot_{side}", f"LowerLeg_{side}", (sign * 0.021, 0.001, 0.014), (sign * 0.021, -0.025, 0.007)),
            ]
        )

    created: dict[str, bpy.types.EditBone] = {}
    for name, parent_name, head, tail in bones:
        bone = armature_data.edit_bones.new(name)
        bone.head = Vector(head)
        bone.tail = Vector(tail)
        if parent_name and parent_name in created:
            bone.parent = created[parent_name]
        created[name] = bone

    bpy.ops.object.mode_set(mode="OBJECT")
    armature.show_in_front = True
    return armature


def join_mesh_parts(parts: list[bpy.types.Object]) -> bpy.types.Object:
    converted: list[bpy.types.Object] = []
    for obj in parts:
        if obj.type == "CURVE":
            bpy.ops.object.select_all(action="DESELECT")
            obj.select_set(True)
            bpy.context.view_layer.objects.active = obj
            bpy.ops.object.convert(target="MESH")
            obj = bpy.context.view_layer.objects.active
        converted.append(obj)

    bpy.ops.object.select_all(action="DESELECT")
    for obj in converted:
        obj.select_set(True)
        for modifier in list(obj.modifiers):
            bpy.context.view_layer.objects.active = obj
            bpy.ops.object.modifier_apply(modifier=modifier.name)

        bone_name = RIGID_PART_BONES.get(obj.name)
        if bone_name is None:
            raise RuntimeError(f"No rigid armature bone mapping is defined for mesh part {obj.name!r}.")
        group = obj.vertex_groups.new(name=bone_name)
        if obj.data.vertices:
            group.add([vertex.index for vertex in obj.data.vertices], 1.0, "REPLACE")
        obj["SCP3960_Rigid_Bone"] = bone_name

    bpy.context.view_layer.objects.active = converted[0]
    bpy.ops.object.join()
    body = bpy.context.view_layer.objects.active
    body.name = "SCP_3960_Mesh"
    body["Binding_Method"] = "Rigid one-hot vertex groups; no automatic weights on mechanical parts."
    body["Rigid_Bone_Groups"] = sorted(set(RIGID_PART_BONES.values()))
    for polygon in body.data.polygons:
        polygon.use_smooth = True
    return body


def bind_rigid_body(body: bpy.types.Object, rig: bpy.types.Object) -> None:
    """Bind mechanical geometry with one full-weight bone group per source component."""
    world_matrix = body.matrix_world.copy()
    body.parent = rig
    body.parent_type = "OBJECT"
    body.matrix_world = world_matrix
    modifier = body.modifiers.new(name="SCP3960_Rigid_Armature", type="ARMATURE")
    modifier.object = rig
    modifier.use_deform_preserve_volume = False


def build_character() -> None:
    clear_scene()
    armor = create_material(
        "Mat_Armor_Polycarbonate",
        "#0B0C0E",
        metallic=0.15,
        roughness=0.45,
    )
    fabric = create_material(
        "Mat_Hood_Cape_Fabric",
        "#16171B",
        metallic=0.0,
        roughness=0.88,
    )
    joint = create_material(
        "Mat_Joint_Aluminum",
        "#2E3036",
        metallic=0.85,
        roughness=0.35,
    )
    void = create_material(
        "Mat_Face_Void",
        "#010102",
        metallic=0.0,
        roughness=0.95,
    )
    void_shader = void.node_tree.nodes.get("Principled BSDF")
    if void_shader is not None and "Specular IOR Level" in void_shader.inputs:
        # Suppress broad specular reflection so the face remains a true void,
        # rather than washing to grey under the preview/key lights.
        void_shader.inputs["Specular IOR Level"].default_value = 0.015
    eye = create_material(
        "Mat_Eye_Glow",
        EYE_COLOR_HEX,
        metallic=0.0,
        roughness=0.20,
        emission_hex=EYE_COLOR_HEX,
        emission_strength=0.85,
    )
    rune = create_material(
        "Mat_Thaumaturgic_Runes",
        EYE_COLOR_HEX,
        metallic=0.0,
        roughness=0.25,
        emission_hex=EYE_COLOR_HEX,
        emission_strength=0.90,
    )

    body_parts: list[bpy.types.Object] = [
        make_sphere("Head_Core", 0.027, (0.0, -0.002, 0.270), void),
        make_sphere("Eye_L", 0.0030, (0.0090, -0.0300, 0.270), eye, segments=16, rings=10),
        make_sphere("Eye_R", 0.0030, (-0.0090, -0.0300, 0.270), eye, segments=16, rings=10),
        *make_hood(fabric),
        make_cylinder("Neck_Rod", 0.008, 0.008, 0.018, (0.0, 0.0, 0.242), joint),
        *make_chest_shell(armor),
        *make_rune_cavity(armor, rune),
        make_box("Waist_Belt", (0.054, 0.038, 0.016), (0.0, 0.0, 0.172), fabric),
        make_box("Pelvis_Block", (0.056, 0.040, 0.024), (0.0, 0.0, 0.151), armor, taper_bottom=0.78),
    ]
    cape = make_cape(fabric)

    for side, sign in (("L", 1), ("R", -1)):
        body_parts.extend(
            [
                make_sphere(f"Shoulder_Joint_{side}", 0.010, (sign * 0.042, 0.0, 0.230), joint, segments=14, rings=10),
                make_cylinder(
                    f"UpperArm_Rod_{side}",
                    0.006,
                    0.006,
                    0.036,
                    (sign * 0.060, 0.0, 0.230),
                    joint,
                    rotation=(0.0, math.radians(90.0), 0.0),
                ),
                make_sphere(f"Elbow_Joint_{side}", 0.008, (sign * 0.078, 0.0, 0.230), joint, segments=12, rings=8),
                make_box(
                    f"Forearm_Bracer_{side}",
                    (0.046, 0.022, 0.022),
                    (sign * 0.101, -0.002, 0.230),
                    armor,
                    taper_top=0.85,
                    taper_bottom=1.05,
                ),
                make_box(
                    f"Hand_Block_{side}",
                    (0.020, 0.018, 0.020),
                    (sign * 0.132, -0.003, 0.230),
                    joint,
                ),
                make_sphere(f"Hip_Joint_{side}", 0.009, (sign * 0.020, 0.0, 0.140), joint, segments=14, rings=10),
                make_cylinder(f"Thigh_Rod_{side}", 0.007, 0.007, 0.054, (sign * 0.021, 0.0, 0.112), joint),
                make_sphere(f"Knee_Joint_{side}", 0.0085, (sign * 0.021, 0.0, 0.083), joint, segments=12, rings=8),
                make_box(
                    f"Shin_Greave_{side}",
                    (0.026, 0.028, 0.064),
                    (sign * 0.021, 0.001, 0.048),
                    armor,
                    taper_top=0.78,
                    taper_bottom=1.12,
                ),
                make_box(
                    f"Foot_Boot_{side}",
                    (0.024, 0.042, 0.014),
                    (sign * 0.021, -0.007, 0.007),
                    armor,
                ),
            ]
        )

    body = join_mesh_parts(body_parts)
    rig = build_armature()
    bind_rigid_body(body, rig)

    # Keep the cape as its own flexible mesh so Cape_01..03 can drive secondary motion.
    bpy.ops.object.select_all(action="DESELECT")
    cape.select_set(True)
    rig.select_set(True)
    bpy.context.view_layer.objects.active = rig
    bpy.ops.object.parent_set(type="ARMATURE_AUTO")

    door = make_chest_door(armor, rig)
    door["SCP3960_Hatch"] = "Closed at frame 1; open at frame 20; closed at frame 40."

    # Keep the hatch parented to the Chest bone. Reparenting it to a scene
    # grouping empty here would silently destroy the articulated hinge.
    rig["Canonical_Height_m"] = MODEL_HEIGHT_M
    rig["Design_Note"] = "31 cm target; verify evaluated bounds before Unity upload."
    body["Character_Rig"] = rig.name
    cape["Character_Rig"] = rig.name

    bpy.context.scene.frame_start = 1
    bpy.context.scene.frame_end = 40
    bpy.context.scene.frame_set(1)
    bpy.context.scene.render.resolution_x = 1024
    bpy.context.scene.render.resolution_y = 1024
    bpy.context.scene.render.resolution_percentage = 100

    print("SCP-3960 model built. Verify the evaluated height, weights, and hatch action before export.")


build_character()
