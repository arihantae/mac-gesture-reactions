import os
import bpy
from mathutils import Vector

from .bone_mapper import (
    FINGER_CHAINS,
    MIXAMO_BODY_HIERARCHY,
    TWIST_MERGE_MAP,
    resolve_bone_mapping,
)
from .face_mapper import add_arkit_aliases_for_export, copy_face_animation


def is_bound_mesh(mesh_obj, arm_obj):
    if mesh_obj.type != "MESH" or arm_obj is None:
        return False
    if mesh_obj.parent == arm_obj:
        return True
    return any(m.type == "ARMATURE" and m.object == arm_obj for m in mesh_obj.modifiers)


def ensure_principled_base_color_textures():
    """Ensure image textures are packed so FBX embed_textures includes them."""
    packed = 0
    for img in bpy.data.images:
        if img.source == "FILE" and img.packed_file is None:
            try:
                img.pack()
                packed += 1
            except Exception:
                pass
    return packed


def build_mixamo_proxy_armature(src_arm, mapping, include_fingers=True):
    """Create a clean Mixamo-named armature matching source bone world positions."""
    arm_data = bpy.data.armatures.new(src_arm.name + "_MixamoExport")
    proxy_obj = bpy.data.objects.new(src_arm.name + "_Mixamo", arm_data)
    bpy.context.scene.collection.objects.link(proxy_obj)
    proxy_obj.matrix_world = src_arm.matrix_world.copy()

    bpy.context.view_layer.objects.active = proxy_obj
    bpy.ops.object.mode_set(mode="EDIT")
    edit_bones = proxy_obj.data.edit_bones

    chains = list(MIXAMO_BODY_HIERARCHY)
    if include_fingers:
        chains.extend(FINGER_CHAINS)

    src_bones = src_arm.data.bones
    created = {}
    for mix_name, parent_mix in chains:
        src_name = mapping.get(mix_name)
        if src_name is None or src_name not in src_bones:
            continue
        sb = src_bones[src_name]
        eb = edit_bones.new(f"mixamorig:{mix_name}")
        eb.head = sb.head_local.copy()
        eb.tail = sb.tail_local.copy()
        if (eb.tail - eb.head).length < 1e-4:
            eb.tail = eb.head + Vector((0.0, 0.05, 0.0))
        eb.align_roll(sb.matrix_local.to_3x3().col[2])
        if parent_mix and parent_mix in created:
            eb.parent = created[parent_mix]
        created[mix_name] = eb

    bpy.ops.object.mode_set(mode="OBJECT")
    return proxy_obj


def remap_vertex_groups_for_mixamo(mesh_obj, mapping, src_arm=None):
    """Rename mapped vertex groups and merge any unmapped/helper bone weights into their nearest mapped ancestor."""
    inv_map = {src_name: f"mixamorig:{mix_name}" for mix_name, src_name in mapping.items()}
    src_bones = src_arm.data.bones if src_arm else {}
    hips_name = f"mixamorig:Hips"

    def find_target_mixamo_group(vg_name):
        if vg_name in inv_map:
            return inv_map[vg_name]
        low = vg_name.lower()
        if low in TWIST_MERGE_MAP and TWIST_MERGE_MAP[low] in mapping:
            return f"mixamorig:{TWIST_MERGE_MAP[low]}"
        # Walk up source armature hierarchy to nearest mapped ancestor bone
        bone = src_bones.get(vg_name)
        while bone is not None:
            if bone.name in inv_map:
                return inv_map[bone.name]
            bone = bone.parent
        return hips_name

    # 1. Rename mapped vertex groups FIRST so unmapped groups merge into the exact final group
    for vg in mesh_obj.vertex_groups:
        if vg.name in inv_map:
            vg.name = inv_map[vg.name]

    mapped_final_names = set(inv_map.values())

    # 2. Build index -> target Mixamo group name ONLY for actual bone vertex groups
    # (skip non-bone modifier/mask vertex groups so they don't pollute Hips weights)
    unmapped_by_idx = {}
    unmapped_vgs = []
    for vg in mesh_obj.vertex_groups:
        if vg.name not in mapped_final_names:
            if vg.name in src_bones or vg.name.lower() in TWIST_MERGE_MAP:
                unmapped_by_idx[vg.index] = find_target_mixamo_group(vg.name)
            unmapped_vgs.append(vg)

    if unmapped_by_idx:
        # Single-pass collection over vertices (100x faster than per-group loops)
        transfers = {}
        for v in mesh_obj.data.vertices:
            v_idx = v.index
            for g in v.groups:
                dest_name = unmapped_by_idx.get(g.group)
                if dest_name and g.weight > 0.0:
                    transfers.setdefault(dest_name, []).append((v_idx, g.weight))

        for dest_name, pairs in transfers.items():
            dest_vg = mesh_obj.vertex_groups.get(dest_name) or mesh_obj.vertex_groups.new(name=dest_name)
            for v_idx, weight in pairs:
                dest_vg.add((v_idx,), weight, "ADD")

        for vg in unmapped_vgs:
            mesh_obj.vertex_groups.remove(vg)

    # Normalize all weights on the export copy so merged twist/helper weights never exceed 1.0
    if len(mesh_obj.vertex_groups) > 0:
        bpy.context.view_layer.objects.active = mesh_obj
        bpy.ops.object.vertex_group_normalize_all(group_select_mode="ALL", lock_active=False)


def ensure_mannequin_material():
    name = "RGBMoCap_Mannequin_Mat"
    mat = bpy.data.materials.get(name) or bpy.data.materials.new(name=name)
    mat.use_nodes = True
    bsdf = next((n for n in mat.node_tree.nodes if n.type == "BSDF_PRINCIPLED"), None)
    if bsdf:
        bsdf.inputs["Base Color"].default_value = (0.68, 0.70, 0.74, 1.0)
        if "Roughness" in bsdf.inputs:
            bsdf.inputs["Roughness"].default_value = 0.55
    return mat


def detect_main_body_mesh(bound_meshes):
    skip_words = (
        "hair", "bangs", "ponytail", "braid", "wig", "lash", "eyebrow", "brow",
        "glasses", "teeth", "tongue", "eye", "cornea", "outfit", "dress", "top",
        "shirt", "tank", "pants", "jeans", "shorts", "skirt", "shoe", "boot",
        "bracelet", "necklace", "earring", "hat", "cap", "military", "fatigues",
    )
    non_acc = [m for m in bound_meshes if not any(w in m.name.lower() for w in skip_words)]
    pool = non_acc if non_acc else bound_meshes
    return max(pool, key=lambda m: len(m.data.vertices) + (50000 if any(w in m.name.lower() for w in ("body", "base", "genesis")) else 0))


def build_capsule_mannequin_mesh(proxy_arm):
    import bmesh
    mesh = bpy.data.meshes.new(proxy_arm.name + "_MannequinMesh")
    obj = bpy.data.objects.new(proxy_arm.name + "_Mannequin", mesh)
    bpy.context.scene.collection.objects.link(obj)
    obj.matrix_world = proxy_arm.matrix_world.copy()
    obj.parent = proxy_arm
    mod = obj.modifiers.new(name="Armature", type="ARMATURE")
    mod.object = proxy_arm

    bm = bmesh.new()
    for bone in proxy_arm.data.bones:
        length = (bone.tail_local - bone.head_local).length
        if length < 1e-4:
            continue
        is_finger = "Hand" in bone.name and any(f in bone.name for f in ("Thumb", "Index", "Middle", "Ring", "Pinky"))
        radius = min(length * 0.22, 0.012 if is_finger else (0.09 if "Spine" in bone.name or "Hips" in bone.name else 0.055))
        if "Head" in bone.name:
            radius = min(length * 0.45, 0.095)
        mid = (bone.head_local + bone.tail_local) * 0.5
        rot = (bone.tail_local - bone.head_local).normalized().to_track_quat("Z", "Y").to_matrix().to_4x4()
        mat = rot
        mat.translation = mid
        start_idx = len(bm.verts)
        if ("Hand" in bone.name and not is_finger) or "Foot" in bone.name:
            bmesh.ops.create_icosphere(
                bm,
                subdivisions=2,
                radius=max(radius, length * 0.48, 0.035),
                matrix=mat,
            )
        else:
            bmesh.ops.create_cone(
                bm,
                cap_ends=True,
                cap_tris=False,
                segments=10 if not is_finger else 6,
                radius1=radius,
                radius2=radius * 0.82,
                depth=length * 0.92,
                matrix=mat,
            )
        bm.verts.ensure_lookup_table()
        vg = obj.vertex_groups.get(bone.name) or obj.vertex_groups.new(name=bone.name)
        new_verts = [v.index for v in bm.verts[start_idx:]]
        # Assign after mesh is finalized
        bone["_vg_verts"] = (bone.name, new_verts)

    bm.to_mesh(mesh)
    bm.free()
    for bone in proxy_arm.data.bones:
        info = bone.get("_vg_verts")
        if info:
            bname, v_idxs = info
            vg = obj.vertex_groups.get(bname) or obj.vertex_groups.new(name=bname)
            vg.add(v_idxs, 1.0, "REPLACE")
            del bone["_vg_verts"]
    obj.data.materials.append(ensure_mannequin_material())
    return obj


def export_to_rgbmocap(context, settings):
    src_arm = settings.target_armature
    if src_arm is None or src_arm.type != "ARMATURE":
        return False, "Select a Target Armature first."

    mapping = resolve_bone_mapping(src_arm, include_fingers=settings.include_fingers)
    missing_core = [name for name, _ in MIXAMO_BODY_HIERARCHY if name not in mapping]
    if missing_core:
        return False, f"Missing required humanoid bones: {', '.join(missing_core[:6])}"

    out_path = bpy.path.abspath(settings.export_path)
    if not out_path.lower().endswith(".fbx"):
        out_path += ".fbx"
    os.makedirs(os.path.dirname(out_path) or ".", exist_ok=True)

    if context.mode != "OBJECT":
        bpy.ops.object.mode_set(mode="OBJECT")

    mode = getattr(settings, "export_mode", "MANNEQUIN_BODY")
    embed_tex = settings.embed_textures and (mode == "FULL")
    if embed_tex:
        ensure_principled_base_color_textures()

    all_bound = [o for o in context.scene.objects if is_bound_mesh(o, src_arm)]
    if mode == "MANNEQUIN_BODY":
        body_choice = settings.target_body if (settings.target_body and is_bound_mesh(settings.target_body, src_arm)) else None
        if body_choice is None and all_bound:
            body_choice = detect_main_body_mesh(all_bound)
        bound_meshes = [body_choice] if body_choice else []
    elif mode == "MANNEQUIN_CAPSULE":
        bound_meshes = []
    else:
        bound_meshes = [o for o in all_bound if o.visible_get()] or all_bound

    if mode != "MANNEQUIN_CAPSULE" and not bound_meshes:
        return False, "No meshes found bound to the Target Armature."

    temp_objects = []
    mannequin_mat = ensure_mannequin_material() if mode != "FULL" else None
    face_keys_added = 0
    try:
        proxy_arm = build_mixamo_proxy_armature(src_arm, mapping, include_fingers=settings.include_fingers)
        temp_objects.append(proxy_arm)

        if mode == "MANNEQUIN_CAPSULE":
            cap_obj = build_capsule_mannequin_mesh(proxy_arm)
            temp_objects.append(cap_obj)
            exported_meshes_count = 1
        else:
            for m in bound_meshes:
                dup = m.copy()
                dup.data = m.data.copy()
                context.scene.collection.objects.link(dup)
                dup.parent = proxy_arm
                dup.matrix_parent_inverse = proxy_arm.matrix_world.inverted() @ m.matrix_world
                for mod in dup.modifiers:
                    if mod.type == "ARMATURE":
                        mod.object = proxy_arm
                remap_vertex_groups_for_mixamo(dup, mapping, src_arm=src_arm)
                if mode == "MANNEQUIN_BODY" and mannequin_mat is not None:
                    dup.data.materials.clear()
                    dup.data.materials.append(mannequin_mat)
                if settings.include_face_arkit:
                    face_keys_added += add_arkit_aliases_for_export(dup)
                temp_objects.append(dup)
            exported_meshes_count = len(bound_meshes)

        bpy.ops.object.select_all(action="DESELECT")
        for o in temp_objects:
            o.select_set(True)
        context.view_layer.objects.active = proxy_arm

        bpy.ops.export_scene.fbx(
            filepath=out_path,
            use_selection=True,
            object_types={"ARMATURE", "MESH"},
            use_mesh_modifiers=False,
            add_leaf_bones=False,
            bake_anim=False,
            path_mode="COPY" if embed_tex else "AUTO",
            embed_textures=embed_tex,
        )
    finally:
        for o in reversed(temp_objects):
            data = o.data
            bpy.data.objects.remove(o, do_unlink=True)
            if data and data.users == 0:
                if isinstance(data, bpy.types.Mesh):
                    bpy.data.meshes.remove(data)
                elif isinstance(data, bpy.types.Armature):
                    bpy.data.armatures.remove(data)

    return True, (
        f"Exported {mode} FBX ({len(mapping)} bones, {exported_meshes_count} mesh(es), "
        f"+{face_keys_added} ARKit face keys) -> {out_path}"
    )


def import_from_rgbmocap(context, settings):
    dst_arm = settings.target_armature
    if dst_arm is None or dst_arm.type != "ARMATURE":
        return False, "Select your original Target Armature first."

    fbx_path = bpy.path.abspath(settings.import_fbx_path)
    if not fbx_path or not os.path.isfile(fbx_path):
        return False, "Select a valid RGB MoCap exported FBX file."

    if context.mode != "OBJECT":
        bpy.ops.object.mode_set(mode="OBJECT")

    before_objs = set(bpy.data.objects)
    bpy.ops.import_scene.fbx(filepath=fbx_path)
    imported = [o for o in bpy.data.objects if o not in before_objs]

    src_arm = next((o for o in imported if o.type == "ARMATURE"), None)
    src_meshes = [o for o in imported if o.type == "MESH"]
    if src_arm is None:
        return False, "Imported FBX has no Armature."

    mapping = resolve_bone_mapping(dst_arm, include_fingers=settings.include_fingers)
    src_by_lower = {b.name.lower(): b.name for b in src_arm.data.bones}

    # Determine frame range from imported action
    f_start, f_end = context.scene.frame_start, context.scene.frame_end
    if src_arm.animation_data and src_arm.animation_data.action:
        act = src_arm.animation_data.action
        f_start = int(act.frame_range[0])
        f_end = int(act.frame_range[1])
        context.scene.frame_start = min(context.scene.frame_start, f_start)
        context.scene.frame_end = max(context.scene.frame_end, f_end)

    # Compute rest-pose orientation delta (R_delta = M_src_rest^-1 @ M_dst_rest)
    # so any bone orientation difference (e.g. DAZ upside-down hip/pelvis) is 100% preserved.
    src_rest_3x3 = {}
    dst_rest_3x3 = {}
    bone_pairs = []
    for mix_name, dst_bone_name in mapping.items():
        src_bone_name = src_by_lower.get(f"mixamorig:{mix_name.lower()}") or src_by_lower.get(mix_name.lower())
        if not src_bone_name or dst_bone_name not in dst_arm.pose.bones:
            continue
        pb = dst_arm.pose.bones[dst_bone_name]
        for existing_con in pb.constraints:
            if existing_con.type in ("IK", "COPY_ROTATION", "COPY_TRANSFORMS", "DAMPED_TRACK", "LIMIT_ROTATION"):
                existing_con.mute = True
        pb.lock_rotation = (False, False, False)
        if mix_name == "Hips":
            pb.lock_location = (False, False, False)
        sb_rest = (src_arm.matrix_world @ src_arm.data.bones[src_bone_name].matrix_local).to_3x3().normalized()
        db_rest = (dst_arm.matrix_world @ dst_arm.data.bones[dst_bone_name].matrix_local).to_3x3().normalized()
        src_rest_3x3[mix_name] = sb_rest
        dst_rest_3x3[mix_name] = db_rest
        bone_pairs.append((mix_name, src_bone_name, dst_bone_name, sb_rest.inverted() @ db_rest))

    # Transfer face shape key animation onto original meshes
    dst_meshes = [o for o in context.scene.objects if is_bound_mesh(o, dst_arm)]
    face_curves = copy_face_animation(src_meshes, dst_meshes)

    if settings.bake_on_import and bone_pairs:
        dst_mw_inv = dst_arm.matrix_world.inverted()
        hips_src_rest_pos = src_arm.matrix_world @ src_arm.data.bones[bone_pairs[0][1]].head_local
        hips_dst_rest_pos = dst_arm.matrix_world @ dst_arm.data.bones[bone_pairs[0][2]].head_local
        hips_pos_offset = hips_dst_rest_pos - hips_src_rest_pos

        for frame in range(f_start, f_end + 1):
            context.scene.frame_set(frame)
            for mix_name, src_bone_name, dst_bone_name, r_delta in bone_pairs:
                src_pb = src_arm.pose.bones[src_bone_name]
                dst_pb = dst_arm.pose.bones[dst_bone_name]
                src_world = src_arm.matrix_world @ src_pb.matrix
                target_rot_world = src_world.to_3x3() @ r_delta
                target_mat_world = target_rot_world.to_4x4()
                if mix_name == "Hips":
                    target_mat_world.translation = src_world.translation + hips_pos_offset
                else:
                    target_mat_world.translation = (dst_arm.matrix_world @ dst_pb.matrix).translation
                dst_pb.matrix = dst_mw_inv @ target_mat_world
                if dst_pb.rotation_mode == "QUATERNION":
                    dst_pb.keyframe_insert(data_path="rotation_quaternion", frame=frame)
                elif dst_pb.rotation_mode == "AXIS_ANGLE":
                    dst_pb.keyframe_insert(data_path="rotation_axis_angle", frame=frame)
                else:
                    dst_pb.keyframe_insert(data_path="rotation_euler", frame=frame)
                if mix_name == "Hips":
                    dst_pb.keyframe_insert(data_path="location", frame=frame)

        # Smooth DAZ/character twist bones (50% local Y rotation) to prevent shoulder/forearm/thigh pinching
        twist_pairs = [
            ("ShldrTwist.l", "ShldrBend.l"), ("ShldrTwist.r", "ShldrBend.r"),
            ("ForearmTwist.l", "Hand.l"), ("ForearmTwist.r", "Hand.r"),
            ("ThighTwist.l", "ThighBend.l"), ("ThighTwist.r", "ThighBend.r"),
            ("lShldrTwist", "lShldrBend"), ("rShldrTwist", "rShldrBend"),
            ("lForearmTwist", "lHand"), ("rForearmTwist", "rHand"),
            ("lThighTwist", "lThighBend"), ("rThighTwist", "rThighBend"),
        ]
        for twist_name, driver_name in twist_pairs:
            if twist_name in dst_arm.pose.bones and driver_name in dst_arm.pose.bones:
                tpb = dst_arm.pose.bones[twist_name]
                if not any(c.name == "RGBMoCap_Twist" for c in tpb.constraints):
                    con = tpb.constraints.new("COPY_ROTATION")
                    con.name = "RGBMoCap_Twist"
                    con.target = dst_arm
                    con.subtarget = driver_name
                    con.target_space = "LOCAL"
                    con.owner_space = "LOCAL"
                    con.use_x = False
                    con.use_y = True
                    con.use_z = False
                    con.influence = 0.5

    if settings.cleanup_imported and settings.bake_on_import:
        for o in imported:
            data = o.data
            bpy.data.objects.remove(o, do_unlink=True)
            if data and data.users == 0:
                if isinstance(data, bpy.types.Mesh):
                    bpy.data.meshes.remove(data)
                elif isinstance(data, bpy.types.Armature):
                    bpy.data.armatures.remove(data)

    return True, (
        f"Applied RGB MoCap animation ({len(mapping)} bones, {face_curves} face curves, "
        f"frames {f_start}-{f_end}) onto '{dst_arm.name}'"
    )
