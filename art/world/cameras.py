"""Camera stops and a level-horizon dolly. Distances are metres, lens lengths mm."""

import bpy
from mathutils import Vector
from viewpoints import install_viewpoints
from camera_motion import install_moves


DRIVEWAY = ((-18.26, -32.20, 19.05), (-1.51, 3.50, 2.47), 66.7)
CANAL = ((8.4, 42.0, 16.0), (-1.45, 11.25, 2.15), 43)
PERGOLA = ((3.96, 7.02, 1.57), (4.53, 2.70, 1.24), 24)
# Approach the pergola from the lawn. Clear the fence before dropping below the rafters.
SHOT = [
    (1, DRIVEWAY),
    (34, ((-11, -27, 18.1), (-.8, 5.0, 2.7), 51)),
    (66, ((10.2, -17.5, 13.5), (.6, 5.8, 2.45), 47)),
    (94, ((15.2, 1.8, 9.5), (2.1, 6.2, 2.1), 35)),
    (116, ((10.9, 12.4, 5.8), (3.5, 6.0, 1.65), 31)),
    (134, ((5.2, 13.5, 3.0), (4.45, 4.9, 1.3), 28)),
    (151, ((4.55, 9.7, 1.77), (4.48, 3.45, 1.22), 26)),
    (174, PERGOLA),
]


def camera(name, pose, collection):
    eye, target, lens = pose
    data = bpy.data.cameras.new(name)
    data.lens = lens
    data.clip_start = .035
    obj = bpy.data.objects.new(name, data)
    collection.objects.link(obj)
    obj.location = eye
    obj.rotation_euler = (Vector(target) - obj.location).to_track_quat('-Z', 'Y').to_euler()
    return obj


def make_cameras(scene, collection):
    install_moves(scene, install_viewpoints(scene))
    for name, pose in [('Driveway', DRIVEWAY), ('Canal', CANAL), ('Pergola', PERGOLA)]:
        stop = camera(name, pose, collection)
        if name == 'Canal':
            # Centre the silhouette of the raised bank and leave water below the dock.
            stop.data.shift_x = .067
            stop.data.shift_y = -.055
    # Frame both columnar crowns and the timber water steps at the end of the landing.
    camera('Waterfront detail', ((1.70,32.80,5.20),(-2.10,20.15,.96),39), collection)
    camera('Cube detail', ((.15,20.5,3.6),(0,10.8,2.35),40), collection)
    camera('Kitchen from garden', ((-1.45,15.42,1.59),(0,9.60,1.39),43), collection)
    # Look straight onto the driveway roof plane so every panel perimeter is visible.
    roof = camera('Main roof array', ((-13.42,5.13,17.52),(-1.64,5.13,7.49),45), collection)
    roof.data.type, roof.data.ortho_scale = 'ORTHO', 11.65
    camera('Highland detail', ((-11.0,-9.04,4.35),(-5.95,-1.20,.72),63), collection)
    plan = camera('Driveway paving', ((-1.45,-.60,16),(-1.45,-.06,.03),35), collection)
    plan.data.type, plan.data.ortho_scale = 'ORTHO', 16.1
    dolly = camera('Driveway to pergola', DRIVEWAY, collection)
    aim = bpy.data.objects.new('Camera aim', None)
    aim.empty_display_size = .22
    collection.objects.link(aim)
    track = dolly.constraints.new('TRACK_TO')
    track.track_axis, track.up_axis, track.target = 'TRACK_NEGATIVE_Z', 'UP_Y', aim
    for frame, (eye, target, lens) in SHOT:
        dolly.location, aim.location, dolly.data.lens = eye, target, lens
        dolly.keyframe_insert(data_path='location', frame=frame)
        aim.keyframe_insert(data_path='location', frame=frame)
        dolly.data.keyframe_insert(data_path='lens', frame=frame)
    # Stop at rest at either end while retaining continuous tangents along the orbit.
    for owner in (dolly, aim, dolly.data):
        action = owner.animation_data.action
        slot = owner.animation_data.action_slot
        bag = action.layers[0].strips[0].channelbag(slot)
        for curve in bag.fcurves:
            for key in curve.keyframe_points:
                key.handle_left_type = key.handle_right_type = 'AUTO_CLAMPED'
    for frame, name in [(1, 'Driveway'), (94, 'Round the house'), (134, 'Garden entrance'),
                        (174, 'Dining pergola')]:
        scene.timeline_markers.new(name, frame=frame)
    scene.frame_start, scene.frame_end = SHOT[0][0], SHOT[-1][0]
    scene.camera = dolly
    scene.frame_set(scene.frame_start)
