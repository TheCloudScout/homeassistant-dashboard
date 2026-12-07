"""Install the saved camera poses."""

import json
from pathlib import Path

import bpy


def install_viewpoints(scene):
    """Reuse existing camera objects so a saved Blender framing edit survives a render."""
    settings = json.loads(Path(__file__).with_suffix('.json').read_text())
    collection = scene.collection.children.get('Saved viewpoints')
    if collection is None:
        collection = bpy.data.collections.new('Saved viewpoints')
        scene.collection.children.link(collection)
    existing = {obj.get('Viewpoint'): obj for obj in collection.objects if obj.type == 'CAMERA'}
    cameras = {}
    for slug, pose in settings['views'].items():
        obj = existing.get(slug)
        if obj is None:
            data = bpy.data.cameras.new(pose['label'])
            data.lens = pose.get('lens_mm', settings['lens_mm'])
            data.sensor_width = settings['sensor_width_mm']
            data.clip_start, data.clip_end = settings['clip_start'], settings['clip_end']
            if 'f_stop' in pose:
                data.dof.use_dof = True
                data.dof.aperture_fstop = pose['f_stop']
                data.dof.focus_distance = pose['focus_distance']
                data.dof.aperture_blades = 9
            obj = bpy.data.objects.new(pose['label'], data)
            obj['Viewpoint'] = slug
            collection.objects.link(obj)
            obj.location = pose['position']
            obj.rotation_mode = 'QUATERNION'
            obj.rotation_quaternion = pose['rotation_wxyz']
        cameras[slug] = obj
    bpy.context.view_layer.update()
    return cameras
