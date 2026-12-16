# SPDX-License-Identifier: GPL-3.0-or-later
# Trusted Blender adapter. Copyright (c) 2026 Video.O.T contributors.
# Runs only with Blender's bundled Python. User content is validated JSON data.

import argparse
import json
import math
import sys
from pathlib import Path

import bpy
from mathutils import Vector


def material(name, color, roughness=0.65):
    value = bpy.data.materials.new(name)
    value.diffuse_color = (*color, 1)
    value.use_nodes = True
    bsdf = value.node_tree.nodes.get("Principled BSDF")
    bsdf.inputs["Base Color"].default_value = (*color, 1)
    bsdf.inputs["Roughness"].default_value = roughness
    return value


def group(name, parent=None, location=(0, 0, 0)):
    obj = bpy.data.objects.new(name, None)
    bpy.context.collection.objects.link(obj)
    obj.parent, obj.location = parent, location
    return obj


def mesh(name, parent, location, scale, mat, kind="sphere", rotation=(0, 0, 0)):
    if kind == "cube":
        bpy.ops.mesh.primitive_cube_add(size=2)
    elif kind == "cylinder":
        bpy.ops.mesh.primitive_cylinder_add(vertices=16, radius=1, depth=2)
    elif kind == "cone":
        bpy.ops.mesh.primitive_cone_add(vertices=12, radius1=1, radius2=0, depth=2)
    else:
        bpy.ops.mesh.primitive_uv_sphere_add(segments=16, ring_count=8)
    obj = bpy.context.object
    obj.name, obj.parent, obj.location, obj.scale = name, parent, location, scale
    obj.rotation_euler = rotation
    obj.data.materials.append(mat)
    if kind == "sphere":
        for face in obj.data.polygons:
            face.use_smooth = True
    return obj


def visibility(root, shown):
    root.hide_render = not shown
    for child in root.children_recursive:
        child.hide_render = not shown


def actor(name, x, colors):
    root = group(name, location=(x, 0, 0.05))
    body = colors["black"] if name in {"duck", "pig"} else colors["gold"]
    rig = {"root": root, "x": x}
    mesh(name + " body", root, (0, 0, 1.08), (0.60 if name != "pig" else 0.77, 0.44, 0.72), body)
    head = group(name + " head pivot", root, (0, 0, 2.02))
    rig["head"] = head
    head_color = colors["red"] if name == "duck" else body
    mesh(name + " head", head, (0, 0, 0), (0.53, 0.43, 0.51), head_color)
    for side, sign in (("left", -1), ("right", 1)):
        leg = group(name + " " + side + " leg", root, (sign * 0.29, 0, 0.57))
        mesh(
            "leg",
            leg,
            (0, 0, -0.24),
            (0.14, 0.15, 0.34),
            colors["gold"] if name == "duck" else body,
        )
        mesh(
            "foot",
            leg,
            (0, -0.13, -0.47),
            (0.24, 0.31, 0.11),
            colors["gold"] if name == "duck" else body,
        )
        arm = group(name + " " + side + " arm", root, (sign * 0.56, 0, 1.46))
        mesh("arm", arm, (0, 0, -0.24), (0.15, 0.16, 0.37), body)
        mesh("hand", arm, (0, -0.03, -0.52), (0.18, 0.19, 0.18), body)
        rig[side + "_leg"], rig[side + "_arm"] = leg, arm
        if name == "duck":
            mesh(
                "sunglasses",
                head,
                (sign * 0.22, -0.405, 0.12),
                (0.23, 0.11, 0.17),
                colors["glasses"],
            )
            mesh(
                "glasses highlight",
                head,
                (sign * 0.22 - 0.05, -0.506, 0.16),
                (0.07, 0.012, 0.024),
                colors["sky"],
            )
        else:
            eye = mesh(
                "eye", head, (sign * 0.21, -0.393, 0.13), (0.145, 0.088, 0.18), colors["white"]
            )
            pupil = mesh(
                "pupil", head, (sign * 0.21, -0.475, 0.12), (0.062, 0.027, 0.095), colors["ink"]
            )
            rig[side + "_eye"], rig[side + "_pupil"] = eye, pupil
    jaw = group(name + " jaw", head, (0, -0.41, -0.17))
    rig["jaw"] = jaw
    if name == "duck":
        mesh("beak", head, (0, -0.55, -0.08), (0.37, 0.34, 0.12), colors["gold"])
        mesh("lower beak", jaw, (0, -0.12, -0.035), (0.33, 0.30, 0.065), colors["gold"])
        mesh("hair", head, (0, 0.01, 0.47), (0.34, 0.25, 0.14), colors["black"])
    elif name == "pig":
        mesh("snout", head, (0, -0.50, -0.13), (0.34, 0.20, 0.22), colors["pink"])
        for sign in (-1, 1):
            mesh(
                "nostril", head, (sign * 0.12, -0.685, -0.11), (0.055, 0.025, 0.075), colors["ink"]
            )
            mesh(
                "ear",
                head,
                (sign * 0.39, 0.02, 0.47),
                (0.22, 0.17, 0.30),
                body,
                "cone",
                (0, sign * 0.3, 0),
            )
            mesh(
                "ear inside",
                head,
                (sign * 0.39, -0.125, 0.47),
                (0.11, 0.02, 0.18),
                colors["pink"],
                "cone",
                (0, sign * 0.3, 0),
            )
        mesh("mouth", jaw, (0, -0.02, -0.02), (0.19, 0.045, 0.035), colors["ink"])
        mesh("belly", root, (0, -0.38, 1.08), (0.54, 0.17, 0.50), colors["belly"])
    else:
        for sign in (-1, 1):
            mesh(
                "floppy ear",
                head,
                (sign * 0.48, 0.01, -0.08),
                (0.19, 0.19, 0.46),
                colors["brown"],
                rotation=(0, sign * 0.18, 0),
            )
        mesh("muzzle", head, (0, -0.44, -0.17), (0.33, 0.19, 0.23), colors["cream"])
        mesh("nose", head, (0, -0.60, -0.08), (0.15, 0.08, 0.10), colors["ink"])
        mesh("mouth", jaw, (0, -0.07, -0.07), (0.14, 0.04, 0.035), colors["brown"])
        mesh("tail", root, (0.62, 0.28, 0.91), (0.12, 0.15, 0.43), body, rotation=(0, 0.8, 0.4))
    return rig


def setup(request):
    bpy.ops.object.select_all(action="SELECT")
    bpy.ops.object.delete(use_global=False)
    scene = bpy.context.scene
    scene.render.engine = "BLENDER_EEVEE_NEXT"
    scene.render.resolution_x, scene.render.resolution_y = request["width"], request["height"]
    scene.render.resolution_percentage = 100
    scene.render.image_settings.file_format = "PNG"
    scene.render.film_transparent = False
    scene.render.fps = 30
    scene.world.color = (0.2, 0.2, 0.2)
    scene.world.use_nodes = True
    scene.world.node_tree.nodes["Background"].inputs["Color"].default_value = (0.5, 0.65, 0.85, 1)
    scene.world.node_tree.nodes["Background"].inputs["Strength"].default_value = 0.7
    if hasattr(scene, "eevee") and hasattr(scene.eevee, "taa_render_samples"):
        scene.eevee.taa_render_samples = 8
    scene.view_settings.view_transform = "AgX"
    colors = {
        name: material(name, value)
        for name, value in {
            "black": (0.07, 0.09, 0.12),
            "ink": (0.012, 0.018, 0.03),
            "belly": (0.16, 0.19, 0.22),
            "red": (0.76, 0.08, 0.06),
            "gold": (0.94, 0.55, 0.10),
            "pink": (0.75, 0.33, 0.37),
            "white": (0.98, 0.98, 0.94),
            "cream": (1, 0.80, 0.43),
            "brown": (0.36, 0.17, 0.06),
            "sky": (0.45, 0.72, 0.87),
            "glasses": (0.015, 0.03, 0.055),
            "grass": (0.28, 0.53, 0.20),
            "leaf": (0.12, 0.37, 0.18),
            "wood": (0.45, 0.25, 0.11),
            "orange": (1, 0.24, 0.025),
            "yellow": (1, 0.72, 0.04),
            "sausage": (0.69, 0.22, 0.10),
            "studio": (0.61, 0.76, 0.88),
            "moon": (0.25, 0.27, 0.40),
            "night": (0.02, 0.025, 0.10),
        }.items()
    }
    stage = request["stage"]
    ground = (
        colors["grass"]
        if stage == "garden"
        else colors["studio"]
        if stage == "studio"
        else colors["moon"]
    )
    mesh("ground", None, (0, 0, -0.13), (20, 20, 0.12), ground, "cube")
    if stage == "garden":
        for x, y, scale in ((-4, 2.5, 1), (4, 3, 1.1), (-2, 5, 0.7), (2, 6, 0.8)):
            mesh(
                "tree trunk",
                None,
                (x, y, 1.1 * scale),
                (0.18, 0.18, 1.1 * scale),
                colors["wood"],
                "cylinder",
            )
            mesh(
                "tree canopy",
                None,
                (x, y, 3.0 * scale),
                (1.1 * scale, 0.95 * scale, 1.3 * scale),
                colors["leaf"],
            )
        for i in range(8):
            mesh(
                "flower",
                None,
                (-3.3 + i * 0.95, -1.6 - 0.2 * (i % 2), 0.05),
                (0.075, 0.075, 0.06),
                colors["yellow"],
            )
    elif stage == "studio":
        mesh("backdrop", None, (0, 4, 3), (9, 0.16, 3.3), colors["sky"], "cube")
        for x in (-4, 4):
            mesh("column", None, (x, 1.7, 1.5), (0.32, 0.32, 1.5), colors["white"], "cylinder")
        for x in (-2.4, 0, 2.4):
            mesh("stage disc", None, (x, 0, -0.01), (0.95, 0.95, 0.10), colors["white"], "cylinder")
    else:
        scene.world.node_tree.nodes["Background"].inputs["Color"].default_value = (
            0.025,
            0.03,
            0.12,
            1,
        )
        mesh("moon in sky", None, (-3, 4, 5.5), (0.9, 0.8, 0.9), colors["cream"])
        for i in range(12):
            mesh(
                "star",
                None,
                (-5 + (i * 1.13) % 10, 5, 3.5 + (i % 4) * 0.75),
                (0.05, 0.06, 0.05),
                colors["white"],
            )
        for x, y in ((-3, -1), (3.7, 1), (0, 3)):
            mesh("rock", None, (x, y, 0.16), (0.55, 0.38, 0.24), colors["moon"])
    # A real 3D table, plate and individual sausages maintain story state across clips.
    mesh("table top", None, (0, -0.72, 1.0), (1.13, 0.46, 0.10), colors["wood"], "cube")
    for x in (-0.85, 0.85):
        mesh("table leg", None, (x, -0.72, 0.47), (0.09, 0.10, 0.46), colors["wood"], "cube")
    mesh("plate", None, (0, -0.76, 1.12), (0.69, 0.34, 0.04), colors["white"], "cylinder")
    food = [
        mesh("sausage", None, (-0.4 + 0.25 * i, -0.76, 1.19), (0.10, 0.23, 0.08), colors["sausage"])
        for i in range(4)
    ]
    rigs = {name: actor(name, x, colors) for name, x in (("duck", -2.4), ("pig", 0), ("dog", 2.4))}
    bottle = group("chili sauce", rigs["dog"]["root"], (-0.84, -0.12, 2.0))
    mesh("bottle", bottle, (0, 0, 0), (0.14, 0.14, 0.28), colors["red"], "cylinder")
    mesh("cap", bottle, (0, 0, 0.31), (0.10, 0.10, 0.07), colors["leaf"], "cylinder")
    mesh("label", bottle, (0, -0.135, 0), (0.12, 0.015, 0.12), colors["cream"], "cube")
    bbq = group("barbecue skewer", rigs["dog"]["root"], (-1.0, -0.38, 1.93))
    mesh(
        "skewer",
        bbq,
        (0, 0, 0),
        (0.022, 0.022, 0.70),
        colors["wood"],
        "cylinder",
        (0, math.pi / 2, 0),
    )
    for x in (-0.45, -0.10, 0.25):
        mesh("grilled meat", bbq, (x, 0, 0), (0.12, 0.14, 0.14), colors["sausage"], "cube")
    fire = group("fire")
    for i in range(6):
        mesh(
            "flame",
            fire,
            (0.15 + i * 0.23, 0.06 * math.sin(i), 0.07 * math.cos(i)),
            (0.17 - i * 0.014, 0.15 - i * 0.012, 0.30),
            colors["orange"] if i % 2 else colors["yellow"],
            "cone",
            (0, math.pi / 2, 0),
        )
    camera = bpy.data.cameras.new("Camera")
    cam = bpy.data.objects.new("Camera", camera)
    bpy.context.collection.objects.link(cam)
    cam.location = (6, -14, 6) if stage != "moon" else (8, -13, 7)
    target = Vector((0, 0, 1.3))
    cam.rotation_euler = (target - cam.location).to_track_quat("-Z", "Y").to_euler()
    camera.type, camera.ortho_scale = "ORTHO", 11.8
    if stage == "studio":
        camera.ortho_scale = 11.6
    scene.camera = cam
    light = bpy.data.lights.new("Key", "AREA")
    light.energy, light.shape, light.size = 900, "DISK", 7
    lamp = bpy.data.objects.new("Key", light)
    bpy.context.collection.objects.link(lamp)
    lamp.location = (-3, -5, 8)
    lamp.rotation_euler = (Vector((0, 0, 1)) - lamp.location).to_track_quat("-Z", "Y").to_euler()
    fill = bpy.data.lights.new("Fill", "AREA")
    fill.energy, fill.size = 400, 5
    lamp2 = bpy.data.objects.new("Fill", fill)
    bpy.context.collection.objects.link(lamp2)
    lamp2.location = (4, 1, 5)
    lamp2.rotation_euler = (Vector((0, 0, 1)) - lamp2.location).to_track_quat("-Z", "Y").to_euler()
    return scene, rigs, food, bottle, bbq, fire


def pose(t, request, rigs, food, bottle, bbq, fire):
    actions = {a["actor"]: a["action"] for a in request["actions"]}
    p = max(0, min(1, t / request["duration"]))

    def ease(value):
        value = max(0, min(1, value))
        return value * value * (3 - 2 * value)

    for name, rig in rigs.items():
        root = rig["root"]
        root.location, root.rotation_euler = (rig["x"], 0, 0.05), (0, 0, 0)
        root.scale = (1, 1, 1)
        rig["head"].rotation_euler = (0, 0, 0)
        for part in ("left_arm", "right_arm", "left_leg", "right_leg"):
            rig[part].rotation_euler = (0, 0, 0)
        rig["jaw"].location.z = -0.17 - 0.045 * abs(math.sin(t * 11))
        if name != "duck":
            for side in ("left", "right"):
                rig[side + "_eye"].scale.z = 0.18
                rig[side + "_pupil"].scale.z = 0.095
        action = actions.get(name, "idle")
        if action == "point":
            rig["right_arm"].rotation_euler.y = -1.3 + 0.12 * math.sin(t * 6)
        elif action == "faint":
            root.location.x = -1.0
            root.rotation_euler.y = -1.45 * ease(t / 0.8)
        elif action == "complain":
            root.location.z += 0.055 * abs(math.sin(t * 6))
            rig["right_arm"].rotation_euler.y = -0.9 + 0.35 * math.sin(t * 7)
        elif action == "run_loop":
            root.location.x += 0.5 * math.sin(t * 7)
            root.location.y = -0.15 + 0.40 * math.cos(t * 7)
            root.location.z += 0.10 * abs(math.sin(t * 15))
            for side, sign in (("left", -1), ("right", 1)):
                rig[side + "_leg"].rotation_euler.x = sign * 0.65 * math.sin(t * 15)
                rig[side + "_arm"].rotation_euler.x = -sign * 0.55 * math.sin(t * 15)
        elif action == "sneak":
            root.location.y = 0.6 - 0.6 * ease(p)
            root.location.z += 0.04 * abs(math.sin(t * 9))
            rig["left_leg"].rotation_euler.x = 0.3 * math.sin(t * 9)
            rig["right_leg"].rotation_euler.x = -0.3 * math.sin(t * 9)
        elif action == "eat":
            root.rotation_euler.x = 0.25 + 0.06 * math.sin(t * 12)
            rig["head"].rotation_euler.x = 0.2
            rig["jaw"].location.z -= 0.05 * abs(math.sin(t * 16))
        elif action == "gloat":
            root.scale = (1.03 + 0.015 * math.sin(t * 4), 1, 1)
            rig["left_arm"].rotation_euler.x = -0.6
            rig["right_arm"].rotation_euler.x = -0.6
        elif action == "breathe_fire":
            root.rotation_euler.z = -0.25
            root.location.z += 0.03 * math.sin(t * 19)
            rig["jaw"].location.z = -0.32
        elif action == "sleep":
            for side in ("left", "right"):
                rig[side + "_eye"].scale.z = 0.025
                rig[side + "_pupil"].scale.z = 0.015
            rig["head"].rotation_euler.x = 0.13 * math.sin(t * 2)
        elif action == "wake":
            root.location.z += 0.30 * math.sin(min(1, t / 1.2) * math.pi)
        elif action == "approach":
            root.location.x = 2.4 - 2.5 * ease(t / 2)
            root.location.y = 0.35
            rig["left_leg"].rotation_euler.x = 0.3 * math.sin(t * 9)
            rig["right_leg"].rotation_euler.x = -0.3 * math.sin(t * 9)
        elif action in {"reveal_sauce", "bbq"}:
            rig["left_arm"].rotation_euler.y = 1.25
    visibility(bottle, actions.get("dog") == "reveal_sauce")
    visibility(bbq, actions.get("dog") == "bbq")
    burning = actions.get("pig") == "breathe_fire"
    visibility(fire, burning)
    fire.location = (0.30, -0.58, 1.96)
    fire.scale = (0.85 + 0.12 * math.sin(t * 19), 0.8 + 0.12 * math.sin(t * 15), 0.8)
    remaining = request["initial_food"]
    if actions.get("pig") == "eat":
        remaining -= math.floor(remaining * p)
    for i, sausage in enumerate(food):
        sausage.hide_render = i >= remaining


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--request", required=True)
    args = parser.parse_args(sys.argv[sys.argv.index("--") + 1 :])
    request = json.loads(Path(args.request).read_text(encoding="utf8"))
    allowed = {
        "duck": {"idle", "point", "faint", "complain", "run_loop"},
        "pig": {"idle", "sneak", "eat", "gloat", "breathe_fire"},
        "dog": {"idle", "sleep", "wake", "approach", "reveal_sauce", "bbq"},
    }
    assert request["stage"] in {"garden", "studio", "moon"}
    assert type(request["width"]) is int and 64 <= request["width"] <= 1080
    assert type(request["height"]) is int and 64 <= request["height"] <= 1920
    assert 0 < request["duration"] <= 60 and 0 < len(request["times"]) <= 1800
    assert all(
        type(t) in {float, int} and math.isfinite(t) and 0 <= t <= request["duration"]
        for t in request["times"]
    )
    assert len(request["actions"]) <= 3 and len({a["actor"] for a in request["actions"]}) == len(
        request["actions"]
    )
    assert all(
        a["actor"] in allowed and a["action"] in allowed[a["actor"]] for a in request["actions"]
    )
    assert type(request["initial_food"]) is int and 0 <= request["initial_food"] <= 4
    output = Path(request["output"]).resolve()
    assert output == Path(args.request).resolve().parent
    scene, rigs, food, bottle, bbq, fire = setup(request)
    for i, t in enumerate(request["times"]):
        pose(t, request, rigs, food, bottle, bbq, fire)
        bpy.context.view_layer.update()
        scene.render.filepath = str(output / ("frame-%06d.png" % (i + 1)))
        bpy.ops.render.render(write_still=True)
        print("render %d%%" % round((i + 1) * 100 / len(request["times"])), flush=True)


if __name__ == "__main__":
    main()
