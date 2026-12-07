"""Level-horizon camera paths through the street, garden and roof viewpoints."""

from math import atan2, cos, exp, log, pi, sin

import bpy
from mathutils import Quaternion, Vector


# The saved Blender actions and their path durations use this authoring rate.
PATH_FPS = 24

# One uninterrupted move per pair. Its return trip uses the exact same frames.
EDGES = {
    ('car', 'sun-shades'): 3.1,
    ('energy', 'back-yard'): 3.0,
    ('main-overview', 'car'): 2.5,
    ('main-overview', 'energy'): 2.7,
    ('main-overview', 'back-yard'): 3.4,
    ('main-overview', 'side-yard'): 3.5,
    ('main-overview', 'sun-shades'): 3.1,
    ('car', 'energy'): 2.8,
    ('car', 'back-yard'): 3.3,
    ('car', 'side-yard'): 3.1,
    ('energy', 'side-yard'): 2.9,
    ('energy', 'sun-shades'): 2.7,
    ('back-yard', 'side-yard'): 2.6,
    ('sun-shades', 'back-yard'): 2.1,
    ('sun-shades', 'side-yard'): 2.1,
}

# Distance to the orbit centre in each saved Blender viewport.
FOCUS_DISTANCE = {
    'main-overview': 36.510921, 'car': 9.824789,
    'energy': 26.899767, 'sun-shades': 13.19376755, 'back-yard': 42.073559,
    'side-yard': 4.751035,
}

# Halfway eye, subject and focal length. Keep the street-to-garden pass beyond
# the pergola, and the western orbit wide enough to show the whole canal plot.
GUIDES = {
    ('main-overview', 'back-yard'): ((-35, 12, 16), (-1.4, 6, 2.6), 52),
    ('main-overview', 'side-yard'): ((-16, 11, 12), (0, 5, 2.1), 48),
    ('main-overview', 'sun-shades'): ((13.3, -5.8, 13), (.1, 5.2, 2.5), 50),
    ('car', 'back-yard'): ((17.8, 12, 10.5), (-.4, 5.8, 2.2), 49),
    ('car', 'side-yard'): ((14.8, 3.7, 7.7), (.3, 4.7, 1.9), 45),
    ('car', 'sun-shades'): ((12.8, 5.2, 8.4), (-.15, 5, 2.05), 49),
    ('energy', 'side-yard'): ((-.7, 19, 12), (1.2, 6.7, 2.1), 50),
    ('back-yard', 'side-yard'): ((9.8, 22, 6.7), (1.8, 7.4, 1.5), 50),
    ('sun-shades', 'side-yard'): ((6.3, 12.8, 6.1), (3.2, 7.8, 2.0), 53),
}

# Maximum horizontal offsets in metres, towards the open side of the garden hornbeam.
SIDE_YARD_OFFSETS = {'energy': (1.9, 0, 0)}


def orbit(eye, rotation, distance, lens):
    right = rotation @ Vector((1, 0, 0))
    up = rotation @ Vector((0, 1, 0))
    back = rotation @ Vector((0, 0, 1))
    # Measuring yaw from camera right keeps the roof shot's orientation stable
    # even though its saved lens points two degrees past vertical.
    return (eye - back * distance, atan2(right.y, right.x),
            atan2(up.z, back.z), log(distance), lens)


def camera_orbit(cameras, name):
    obj = cameras[name]
    matrix = obj.matrix_world
    return orbit(matrix.translation, matrix.to_quaternion(), FOCUS_DISTANCE[name], obj.data.lens)


def unwrap(angle, near):
    return near + (angle - near + pi) % (2 * pi) - pi


def sample(cameras, start, end, t):
    """Return (eye, world rotation, lens in mm) for either direction of one edge."""
    if (start, end) not in EDGES:
        if (end, start) not in EDGES:
            raise KeyError((start, end))
        return sample(cameras, end, start, 1 - t)
    if t <= 0 or t >= 1:
        obj = cameras[start if t <= 0 else end]
        return obj.matrix_world.translation, obj.matrix_world.to_quaternion(), obj.data.lens

    a = camera_orbit(cameras, start)
    focus, yaw, tilt, radius, lens = camera_orbit(cameras, end)
    b = (focus, unwrap(yaw, a[1]), tilt, radius, lens)
    # Ease to rest only at the two ends of the continuous orbit.
    u = t * t * (3 - 2 * t)
    values = [value + u * (end_value - value) for value, end_value in zip(a, b)]
    guide = GUIDES.get((start, end))
    if guide:
        eye, subject, focal_length = guide
        eye = Vector(eye)
        direction = Vector(subject) - eye
        rotation = direction.to_track_quat('-Z', 'Y')
        middle = list(orbit(eye, rotation, direction.length, focal_length))
        middle[1] = unwrap(middle[1], (a[1] + b[1]) / 2)
        weight = 4 * u * (1 - u)
        for i in range(len(values)):
            values[i] += weight * (middle[i] - (a[i] + b[i]) / 2)
    subject, yaw, tilt, log_radius, lens = values
    radius = exp(log_radius)
    rotation = Quaternion((0, 0, 1), yaw) @ Quaternion((1, 0, 0), tilt)
    eye = subject + rotation @ Vector((0, 0, radius))
    if end == 'side-yard' and start in SIDE_YARD_OFFSETS and u > .2:
        # Ease sideways around the canopy while descending on the original orbit.
        # The bend peaks three quarters through this section and ends at the saved camera.
        progress = (u - .2) / .8
        weight = (progress / .75) ** 3 * (1 - progress) / .25
        offset = Vector(SIDE_YARD_OFFSETS[start]) * weight
        eye += offset
        rotation = (subject + .5 * offset - eye).to_track_quat('-Z', 'Y')
    elif end == 'side-yard' and start == 'main-overview':
        # The overview passes above the Cube before descending onto the patio.
        approach = max(0, 2 * u - 1)
        lift = 3.8 * (approach / .8) ** 4 * (1 - approach) / .2
        eye.z += lift
        tilt = atan2(radius * sin(tilt), radius * cos(tilt) + lift)
        rotation = Quaternion((0, 0, 1), yaw) @ Quaternion((1, 0, 0), tilt)
    return eye, rotation, lens


def focus_target(obj, fallback):
    """Return a point on the steady shot's focal plane in world coordinates."""
    origin = obj.matrix_world.translation
    forward = obj.matrix_world.to_quaternion() @ Vector((0, 0, -1))
    dof = obj.data.dof
    if dof.use_dof and dof.focus_object:
        return dof.focus_object.matrix_world.translation
    return origin + forward * (dof.focus_distance if dof.use_dof else fallback)


def sample_focus(cameras, start, end, t, eye, rotation):
    """Move focus between subjects and ease the pupil diameter to each stop."""
    t = min(1, max(0, t))
    u = t * t * (3 - 2 * t)
    a, b = cameras[start], cameras[end]
    dof_a, dof_b = a.data.dof, b.data.dof
    a_target = focus_target(a, FOCUS_DISTANCE[start])
    b_target = focus_target(b, FOCUS_DISTANCE[end])
    forward = rotation @ Vector((0, 0, -1))
    distance = max(.01, (a_target.lerp(b_target, u) - eye).dot(forward))
    # Aperture diameter varies with 1 / f-number. A zero aperture reproduces
    # the pinhole camera at a sharp endpoint, without a visible blur switch.
    aperture = ((1 - u) / dof_a.aperture_fstop if dof_a.use_dof else 0)
    aperture += (u / dof_b.aperture_fstop if dof_b.use_dof else 0)
    return aperture > 0, distance, 1 / max(1 / 1024, aperture)


def clear_move_action(owner):
    if owner.animation_data:
        action = owner.animation_data.action
        owner.animation_data_clear()
        if action and not action.users:
            bpy.data.actions.remove(action)


def install_moves(scene, cameras, pairs=None):
    """Bake the requested camera pairs, or every move when rebuilding the scene."""
    collection_name = 'Viewpoint transitions'
    collection = bpy.data.collections.get(collection_name)
    if collection is None:
        collection = bpy.data.collections.new(collection_name)
    if not scene.collection.children.get(collection.name):
        scene.collection.children.link(collection)
    for cam in list(collection.objects):
        if ('From viewpoint' in cam and 'To viewpoint' in cam
                and (cam['From viewpoint'], cam['To viewpoint']) not in EDGES):
            collection.objects.unlink(cam)

    moves = {}
    for start, end in (EDGES if pairs is None else pairs):
        seconds = EDGES[start, end]
        name = f"{start.replace('-', ' ').capitalize()} to {end.replace('-', ' ')}"
        cam = next((item for item in collection.objects if item.type == 'CAMERA'
                    and item.get('From viewpoint') == start and item.get('To viewpoint') == end), None)
        if cam is None:
            cam = bpy.data.objects.new(name, bpy.data.cameras.new(name))
            collection.objects.link(cam)
        clear_move_action(cam)
        clear_move_action(cam.data)
        source = cameras[start].data
        for field in ('type', 'sensor_fit', 'sensor_width', 'sensor_height', 'shift_x',
                      'shift_y', 'clip_start', 'clip_end', 'display_size'):
            setattr(cam.data, field, getattr(source, field))
        cam.rotation_mode = 'QUATERNION'
        cam['From viewpoint'], cam['To viewpoint'] = start, end
        steps = round(seconds * PATH_FPS)
        cam['Last frame'] = 1 + steps
        endpoints = [cameras[key].data.dof for key in (start, end)]
        focused = [dof for dof in endpoints if dof.use_dof]
        cam.data.dof.use_dof = bool(focused)
        if focused:
            cam.data.dof.aperture_blades = max(dof.aperture_blades for dof in focused)
        previous = None
        for i in range(steps + 1):
            t = i / steps
            location, rotation, lens = sample(cameras, start, end, t)
            if previous is not None:
                rotation.make_compatible(previous)
            previous = rotation
            cam.location, cam.rotation_quaternion, cam.data.lens = location, rotation, lens
            for prop in ('location', 'rotation_quaternion'):
                cam.keyframe_insert(data_path=prop, frame=i + 1)
            cam.data.keyframe_insert(data_path='lens', frame=i + 1)
            if focused:
                enabled, distance, f_stop = sample_focus(cameras, start, end, t, location, rotation)
                dof = cam.data.dof
                dof.use_dof, dof.focus_distance, dof.aperture_fstop = enabled, distance, f_stop
                for prop in ('use_dof', 'focus_distance', 'aperture_fstop'):
                    dof.keyframe_insert(data_path=prop, frame=i + 1)
        for owner in (cam, cam.data):
            anim = owner.animation_data
            bag = anim.action.layers[0].strips[0].channelbag(anim.action_slot)
            for curve in bag.fcurves:
                for key in curve.keyframe_points:
                    key.interpolation = 'LINEAR'
        moves[start, end] = cam
    return moves
