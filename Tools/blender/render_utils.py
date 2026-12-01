"""Başsız (headless) önizleme render'ı: Cycles CPU, 50 mm kamera, yumuşak stüdyo ışığı, açık gri fon."""
import math

import bpy
from mathutils import Vector


def setup_scene(samples=48, res=(512, 512)):
    scene = bpy.context.scene
    scene.render.engine = 'CYCLES'
    scene.cycles.device = 'CPU'
    scene.cycles.samples = samples
    scene.cycles.use_denoising = True
    scene.cycles.use_adaptive_sampling = True
    scene.cycles.max_bounces = 4
    scene.render.resolution_x, scene.render.resolution_y = res
    scene.render.resolution_percentage = 100
    scene.render.film_transparent = False
    scene.render.image_settings.file_format = 'PNG'
    scene.render.image_settings.color_mode = 'RGB'
    scene.view_settings.view_transform = 'AgX'
    scene.view_settings.look = 'AgX - Base Contrast' if hasattr(scene.view_settings, 'look') else 'None'

    world = scene.world or bpy.data.worlds.new("World")
    scene.world = world
    world.use_nodes = True
    bg = world.node_tree.nodes.get("Background")
    bg.inputs[0].default_value = (0.62, 0.62, 0.63, 1.0)  # nötr açık gri
    bg.inputs[1].default_value = 0.55

    for o in [o for o in bpy.data.objects if o.name.startswith("PV_")]:
        bpy.data.objects.remove(o)

    def area(name, loc, energy, size, color=(1, 1, 1)):
        ld = bpy.data.lights.new(name, 'AREA')
        ld.energy = energy
        ld.size = size
        ld.color = color
        lo = bpy.data.objects.new(name, ld)
        scene.collection.objects.link(lo)
        lo.location = loc
        d = Vector((0, 0, 1.45)) - Vector(loc)
        lo.rotation_euler = d.to_track_quat('-Z', 'Y').to_euler()
        return lo

    area("PV_Key", (-1.2, 1.9, 2.1), 260, 1.6, (1.0, 0.97, 0.93))
    area("PV_Fill", (1.6, 1.6, 1.6), 110, 2.0, (0.93, 0.96, 1.0))
    area("PV_Rim", (0.6, -1.8, 2.2), 120, 1.0)

    cd = bpy.data.cameras.new("PV_Cam")
    cd.lens = 50
    cd.sensor_width = 36
    cam = bpy.data.objects.new("PV_Cam", cd)
    scene.collection.objects.link(cam)
    scene.camera = cam
    return cam


def aim_camera(cam, target, yaw_deg, dist, height=None, lens=50):
    """Hedefe +Y (karakterin önü Blender'da -Y) tarafından bakar. yaw 0 = tam önden."""
    yaw = math.radians(yaw_deg)
    t = Vector(target)
    h = t.z if height is None else height
    cam.location = (t.x + dist * math.sin(yaw), t.y - dist * math.cos(yaw), h)
    d = t - Vector(cam.location)
    cam.rotation_euler = d.to_track_quat('-Z', 'Y').to_euler()
    cam.data.lens = lens


def render(path):
    bpy.context.scene.render.filepath = path
    bpy.ops.render.render(write_still=True)
