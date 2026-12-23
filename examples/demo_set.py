"""A small procedural set: a fictional speaker on a plinth with posts behind it for parallax.

Used with rig_build.py --scene. The product is in a collection called "Product".
"""
import math

import bpy


def material(name, colour, roughness=0.5, metallic=0.0):
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    bsdf = mat.node_tree.nodes["Principled BSDF"]
    bsdf.inputs["Base Color"].default_value = (*colour, 1.0)
    bsdf.inputs["Roughness"].default_value = roughness
    bsdf.inputs["Metallic"].default_value = metallic
    return mat


def mesh(name, col, mat, verts, faces):
    data = bpy.data.meshes.new(name)
    data.from_pydata(verts, [], faces)
    data.materials.append(mat)
    obj = bpy.data.objects.new(name, data)
    col.objects.link(obj)
    return obj


def cylinder(name, col, mat, radius, z0, z1, at=(0.0, 0.0), sides=48):
    ring = [(at[0] + radius * math.cos(2 * math.pi * i / sides),
             at[1] + radius * math.sin(2 * math.pi * i / sides)) for i in range(sides)]
    verts = [(x, y, z0) for x, y in ring] + [(x, y, z1) for x, y in ring]
    faces = [(i, (i + 1) % sides, (i + 1) % sides + sides, i + sides) for i in range(sides)]
    faces += [tuple(range(sides - 1, -1, -1)), tuple(range(sides, 2 * sides))]
    return mesh(name, col, mat, verts, faces)


def build():
    scene = bpy.context.scene
    product = bpy.data.collections.new("Product")
    stage = bpy.data.collections.new("Set")
    scene.collection.children.link(product)
    scene.collection.children.link(stage)

    shell = material("shell", (0.05, 0.16, 0.19), 0.35, 0.6)
    brass = material("brass", (0.72, 0.48, 0.18), 0.25, 1.0)
    stone = material("stone", (0.45, 0.42, 0.38), 0.8)
    floor = material("floor", (0.09, 0.09, 0.1), 0.7)
    post = material("post", (0.55, 0.16, 0.08), 0.6)

    cylinder("Body", product, shell, 0.10, 0.40, 0.70)
    cylinder("Band", product, brass, 0.104, 0.44, 0.47)
    cylinder("Cap", product, brass, 0.085, 0.70, 0.722)
    cylinder("Button", product, brass, 0.018, 0.722, 0.732, at=(0.0, -0.035))
    # A badge on the -Y face shows which way the camera has travelled round the product.
    mesh("Badge", product, brass, [(-0.028, -0.1045, 0.55), (0.028, -0.1045, 0.55), (0.0, -0.1045, 0.61)],
         [(0, 1, 2)])
    cylinder("Plinth", stage, stone, 0.22, 0.0, 0.40)
    mesh("Floor", stage, floor, [(-12, -12, 0), (12, -12, 0), (12, 12, 0), (-12, 12, 0)], [(0, 1, 2, 3)])
    for i, x in enumerate((-2.2, -1.1, -0.2, 0.9, 2.1)):
        cylinder(f"Post{i}", stage, post if i % 2 else stone, 0.09, 0.0, 0.9 + 0.25 * (i % 3),
                 at=(x, 2.2 + 0.5 * (i % 2)))

    for name, location, energy, size, colour in (
            ("Key", (-1.6, -1.4, 2.0), 55.0, 0.9, (1.0, 0.93, 0.85)),
            ("Rim", (1.5, 0.9, 1.5), 45.0, 0.5, (0.75, 0.85, 1.0)),
            ("Fill", (1.8, -1.6, 0.9), 14.0, 1.4, (0.9, 0.92, 1.0))):
        light = bpy.data.lights.new(name, "AREA")
        light.energy, light.size, light.color = energy, size, colour
        obj = bpy.data.objects.new(name, light)
        stage.objects.link(obj)
        obj.location = location
        obj.rotation_mode = "QUATERNION"
        direction = -obj.location.copy()
        direction.z += 0.55
        obj.rotation_quaternion = direction.to_track_quat("-Z", "Y")

    world = bpy.data.worlds.new("world")
    world.use_nodes = True
    background = world.node_tree.nodes["Background"]
    background.inputs["Color"].default_value = (0.035, 0.04, 0.05, 1.0)
    background.inputs["Strength"].default_value = 1.0
    scene.world = world
