import numpy as np

ARKIT_52 = [
    "browDownLeft", "browDownRight", "browInnerUp", "browOuterUpLeft", "browOuterUpRight",
    "cheekPuff", "cheekSquintLeft", "cheekSquintRight",
    "eyeBlinkLeft", "eyeBlinkRight", "eyeLookDownLeft", "eyeLookDownRight",
    "eyeLookInLeft", "eyeLookInRight", "eyeLookOutLeft", "eyeLookOutRight",
    "eyeLookUpLeft", "eyeLookUpRight", "eyeSquintLeft", "eyeSquintRight",
    "eyeWideLeft", "eyeWideRight",
    "jawForward", "jawLeft", "jawOpen", "jawRight",
    "mouthClose", "mouthDimpleLeft", "mouthDimpleRight", "mouthFrownLeft", "mouthFrownRight",
    "mouthFunnel", "mouthLeft", "mouthLowerDownLeft", "mouthLowerDownRight",
    "mouthPressLeft", "mouthPressRight", "mouthPucker", "mouthRight",
    "mouthRollLower", "mouthRollUpper", "mouthShrugLower", "mouthShrugUpper",
    "mouthSmileLeft", "mouthSmileRight", "mouthStretchLeft", "mouthStretchRight",
    "mouthUpperUpLeft", "mouthUpperUpRight",
    "noseSneerLeft", "noseSneerRight", "tongueOut",
]

# Common DAZ Genesis 8.1 FACS / facial shape key aliases for ARKit 52
ARKIT_TO_DAZ_ALIASES = {
    "eyeBlinkLeft": ("facs_bs_EyeBlinkLeft", "facs_ctrl_EyeBlinkLeft", "facs_ctrl_EyeBlink", "EyeBlinkLeft"),
    "eyeBlinkRight": ("facs_bs_EyeBlinkRight", "facs_ctrl_EyeBlinkRight", "facs_ctrl_EyeBlink", "EyeBlinkRight"),
    "eyeLookDownLeft": ("facs_jnt_EyeLookDownLeft", "facs_bs_EyeLookDownLeft"),
    "eyeLookDownRight": ("facs_jnt_EyeLookDownRight", "facs_bs_EyeLookDownRight"),
    "eyeLookUpLeft": ("facs_jnt_EyeLookUpLeft", "facs_bs_EyeLookUpLeft"),
    "eyeLookUpRight": ("facs_jnt_EyeLookUpRight", "facs_bs_EyeLookUpRight"),
    "eyeLookInLeft": ("facs_bs_EyeLookInLeft_div2", "facs_jnt_EyeLookInLeft"),
    "eyeLookInRight": ("facs_bs_EyeLookInRight_div2", "facs_jnt_EyeLookInRight"),
    "eyeLookOutLeft": ("facs_bs_EyeLookOutLeft_div2", "facs_jnt_EyeLookOutLeft"),
    "eyeLookOutRight": ("facs_bs_EyeLookOutRight_div2", "facs_jnt_EyeLookOutRight"),
    "jawOpen": ("facs_jnt_JawOpen", "facs_bs_JawOpen", "JawOpen"),
    "jawForward": ("facs_jnt_JawForward", "facs_bs_JawForward"),
    "jawLeft": ("facs_jnt_JawLeft", "facs_bs_JawLeft"),
    "jawRight": ("facs_jnt_JawRight", "facs_bs_JawRight"),
    "mouthFunnel": ("facs_bs_MouthFunnel_div2", "facs_bs_MouthFunnel"),
    "mouthPucker": ("facs_bs_MouthPucker_div2", "facs_bs_MouthPucker"),
    "mouthSmileLeft": ("facs_bs_MouthSmileLeft_div2", "facs_bs_MouthSmileLeft"),
    "mouthSmileRight": ("facs_bs_MouthSmileRight_div2", "facs_bs_MouthSmileRight"),
    "mouthFrownLeft": ("facs_bs_MouthFrownLeft_div2", "facs_bs_MouthFrownLeft"),
    "mouthFrownRight": ("facs_bs_MouthFrownRight_div2", "facs_bs_MouthFrownRight"),
    "mouthClose": ("facs_bs_MouthClose_div2", "facs_bs_MouthClose"),
    "browInnerUp": ("facs_bs_BrowInnerUp_div2", "facs_bs_BrowInnerUp"),
    "browDownLeft": ("facs_bs_BrowDownLeft_div2", "facs_bs_BrowDownLeft"),
    "browDownRight": ("facs_bs_BrowDownRight_div2", "facs_bs_BrowDownRight"),
    "browOuterUpLeft": ("facs_bs_BrowOuterUpLeft_div2", "facs_bs_BrowOuterUpLeft"),
    "browOuterUpRight": ("facs_bs_BrowOuterUpRight_div2", "facs_bs_BrowOuterUpRight"),
    "cheekPuff": ("facs_bs_CheekPuff_div2", "facs_bs_CheekPuff"),
    "noseSneerLeft": ("facs_bs_NoseSneerLeft_div2", "facs_bs_NoseSneerLeft"),
    "noseSneerRight": ("facs_bs_NoseSneerRight_div2", "facs_bs_NoseSneerRight"),
}


def find_matching_source_key(key_blocks, arkit_name):
    by_lower = {kb.name.rsplit(".", 1)[-1].lower(): kb for kb in key_blocks}
    if arkit_name.lower() in by_lower:
        return by_lower[arkit_name.lower()]
    for alias in ARKIT_TO_DAZ_ALIASES.get(arkit_name, ()):
        if alias.lower() in by_lower:
            return by_lower[alias.lower()]
        # Partial match for _div2 / prefix variations
        for k_low, kb in by_lower.items():
            if alias.lower() in k_low:
                return kb
    return None


def add_arkit_aliases_for_export(mesh_obj):
    """Clone DAZ FACS / existing face shape keys as ARKit-named keys on the export mesh."""
    if mesh_obj.type != "MESH" or not mesh_obj.data.shape_keys:
        return 0
    sk = mesh_obj.data.shape_keys
    if not sk.use_relative or len(sk.key_blocks) < 2:
        return 0

    existing_lower = {kb.name.rsplit(".", 1)[-1].lower() for kb in sk.key_blocks}
    vcount = len(mesh_obj.data.vertices)
    coords = np.empty(vcount * 3, dtype=np.float32)
    added = 0

    for arkit_name in ARKIT_52:
        if arkit_name.lower() in existing_lower:
            continue
        src_kb = find_matching_source_key(sk.key_blocks, arkit_name)
        if src_kb is None:
            continue
        src_kb.data.foreach_get("co", coords)
        new_kb = mesh_obj.shape_key_add(name=arkit_name, from_mix=False)
        new_kb.data.foreach_set("co", coords)
        new_kb.slider_min = 0.0
        new_kb.slider_max = 1.0
        added += 1

    return added


def copy_face_animation(src_meshes, dst_meshes):
    """Transfer ARKit shape key animation from imported RGB MoCap meshes onto original editable meshes."""
    import bpy

    total_curves = 0
    for src in src_meshes:
        src_sk = src.data.shape_keys if src.type == "MESH" else None
        if not src_sk or not src_sk.animation_data or not src_sk.animation_data.action:
            continue

        src_action = src_sk.animation_data.action
        # Collect fcurves from either legacy or Blender 4.5+/5.x layered actions
        src_fcurves = []
        if hasattr(src_action, "layers") and src_action.layers:
            for layer in src_action.layers:
                for strip in layer.strips:
                    if hasattr(strip, "channelbags"):
                        for bag in strip.channelbags:
                            src_fcurves.extend(bag.fcurves)
        elif hasattr(src_action, "fcurves"):
            src_fcurves.extend(src_action.fcurves)

        if not src_fcurves:
            continue

        # Parse key_blocks["Name"].value
        channel_samples = {}
        for fc in src_fcurves:
            dp = fc.data_path
            if not dp.startswith('key_blocks["') or not dp.endswith('"].value'):
                continue
            kb_name = dp[len('key_blocks["'):-len('"].value')]
            pts = [(kp.co.x, kp.co.y) for kp in fc.keyframe_points]
            if pts:
                channel_samples[kb_name] = pts

        if not channel_samples:
            continue

        for dst in dst_meshes:
            dst_sk = dst.data.shape_keys if dst.type == "MESH" else None
            if not dst_sk:
                continue
            anim = dst_sk.animation_data_create()
            action = anim.action or bpy.data.actions.new(dst.name + "_Face")
            anim.action = action
            if hasattr(action, "layers"):
                if not action.slots:
                    slot = action.slots.new("KEY", dst_sk.name)
                else:
                    slot = action.slots[0]
                anim.action_slot = slot
                if not action.layers:
                    bag = action.layers.new("Face").strips.new(type="KEYFRAME").channelbags.new(slot)
                else:
                    layer = action.layers[0]
                    strip = layer.strips[0] if layer.strips else layer.strips.new(type="KEYFRAME")
                    bag = strip.channelbags[0] if strip.channelbags else strip.channelbags.new(slot)
                target_fcurves = bag.fcurves
            else:
                target_fcurves = action.fcurves

            for arkit_name, pts in channel_samples.items():
                dst_kb = find_matching_source_key(dst_sk.key_blocks, arkit_name)
                if dst_kb is None:
                    continue
                dp = f'key_blocks["{bpy.utils.escape_identifier(dst_kb.name)}"].value'
                # Mute drivers if any
                for drv in anim.drivers:
                    if drv.data_path == dp:
                        drv.mute = True
                fc = next((c for c in target_fcurves if c.data_path == dp), None)
                if fc is None:
                    fc = target_fcurves.new(dp)
                fc.keyframe_points.clear()
                fc.keyframe_points.add(len(pts))
                flat = np.asarray(pts, dtype=np.float32).ravel()
                fc.keyframe_points.foreach_set("co", flat)
                for kp in fc.keyframe_points:
                    kp.interpolation = "LINEAR"
                fc.update()
                total_curves += 1

    return total_curves
