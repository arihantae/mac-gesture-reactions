import importlib
import re
import bpy

from .scanner import (
    classify_scene_objects,
    collect_morph_shape_keys,
    detect_body_mesh,
    detect_main_armature,
    infer_model_name,
)


def find_mustardui_package():
    for name in bpy.context.preferences.addons.keys():
        if name == "MustardUI" or name.endswith(".MustardUI"):
            return name
    return None


def find_layer_collection(layer_coll, collection):
    if layer_coll.collection == collection:
        return layer_coll
    for child in layer_coll.children:
        res = find_layer_collection(child, collection)
        if res is not None:
            return res
    return None


def ensure_collection(name, parent_collection, view_layer):
    if name in bpy.data.collections:
        coll = bpy.data.collections[name]
    else:
        coll = bpy.data.collections.new(name)
    if coll.name not in parent_collection.children:
        parent_collection.children.link(coll)
    lc = find_layer_collection(view_layer.layer_collection, coll)
    if lc and lc.exclude:
        lc.exclude = False
    return coll


def move_object_to_collection(obj, target_coll):
    if obj.name not in target_coll.objects:
        target_coll.objects.link(obj)


def classify_bone_name(name):
    n = name.lower()
    if any(k in n for k in ("thumb", "index", "mid", "ring", "pinky", "finger", "carpal", "metacarpal")):
        return "Fingers"
    if any(k in n for k in (
        "head", "neck", "jaw", "eye", "lid", "brow", "lip", "mouth", "cheek",
        "nose", "chin", "ear", "tongue", "teeth", "facs", "squint", "smile",
    )):
        return "Face"
    if any(k in n for k in ("ik", "pole", "target", "ctrl", "control", "master", "root", "mch", "org")):
        return "IK / Controls"
    if any(k in n for k in (
        "pelvis", "hip", "spine", "chest", "abdomen", "torso", "clavicle",
        "collar", "shoulder", "shldr", "arm", "forearm", "elbow", "hand", "wrist",
        "thigh", "leg", "shin", "knee", "foot", "toe", "ankle", "heel",
    )):
        return "Body"
    return "Other"


def setup_generic_bone_collections(arm_obj):
    arm = arm_obj.data
    if not hasattr(arm, "collections"):
        return 0

    existing_ui = [bc for bc in arm.collections if hasattr(bc, "MustardUI_ArmatureBoneCollection") and bc.MustardUI_ArmatureBoneCollection.is_in_UI]
    if existing_ui:
        return len(existing_ui)

    buckets = {
        "Body": [],
        "Face": [],
        "Fingers": [],
        "IK / Controls": [],
        "Other": [],
    }
    for bone in arm.bones:
        buckets[classify_bone_name(bone.name)].append(bone)

    created = 0
    defaults = {"Body", "Fingers", "IK / Controls"}
    for label, bones in buckets.items():
        if not bones:
            continue
        bcoll = arm.collections.get(label) or arm.collections.new(label)
        for bone in bones:
            bcoll.assign(bone)
        if hasattr(bcoll, "MustardUI_ArmatureBoneCollection"):
            m_bc = bcoll.MustardUI_ArmatureBoneCollection
            m_bc.is_in_UI = True
            m_bc.default = label in defaults
            m_bc.advanced = label == "Other"
        created += 1
    return created


def expose_morphs_to_mustardui(arm, body_obj, mustard_pkg, max_morphs):
    morph_names = collect_morph_shape_keys(body_obj, limit=max_morphs)
    if not morph_names or not body_obj.data.shape_keys:
        return 0

    try:
        cp_ops = importlib.import_module(f"{mustard_pkg}.custom_properties.ops_smartcheck")
        add_custom_property = cp_ops.add_custom_property
    except Exception:
        return 0

    rig_settings = arm.MustardUI_RigSettings
    section_name = "Body & Proportions"
    if not any(s.name == section_name for s in rig_settings.body_custom_properties_sections):
        sec = rig_settings.body_custom_properties_sections.add()
        sec.name = section_name
        sec.collapsable = True

    sk = body_obj.data.shape_keys
    keys_rna = f'bpy.data.shape_keys["{bpy.utils.escape_identifier(sk.name)}"]'
    added = 0
    sections_to_recover = []
    for kb_name in morph_names:
        safe_key = bpy.utils.escape_identifier(kb_name)
        path = f'key_blocks["{safe_key}"].value'
        clean_label = re.sub(r"\s*\(BAB\)\s*$", "", kb_name).strip()
        before_count = len(arm.MustardUI_CustomProperties)
        try:
            add_custom_property(
                arm,
                keys_rna,
                path,
                clean_label,
                "FLOAT",
                arm.MustardUI_CustomProperties,
                sections_to_recover,
                skip_existing=True,
            )
            if len(arm.MustardUI_CustomProperties) > before_count:
                cp = arm.MustardUI_CustomProperties[-1]
                cp.section = section_name
                cp.type = "FLOAT"
                if cp.prop_name:
                    arm[cp.prop_name] = 0.0
                added += 1
        except Exception:
            continue
    return added


def configure_modifiers_and_physics(arm, body_obj):
    rig_settings = arm.MustardUI_RigSettings
    mod_types = {m.type for m in body_obj.modifiers}
    rig_settings.body_subdiv_rend = "SUBSURF" in mod_types
    rig_settings.body_subdiv_view = False
    rig_settings.body_smooth_corr = "CORRECTIVE_SMOOTH" in mod_types
    rig_settings.body_solidify = "SOLIDIFY" in mod_types

    physics_count = 0
    if hasattr(arm, "MustardUI_PhysicsSettings"):
        phys = arm.MustardUI_PhysicsSettings
        cloth_objs = [
            o for o in bpy.context.scene.objects
            if o.type == "MESH" and any(m.type in ("CLOTH", "SOFT_BODY") for m in o.modifiers)
        ]
        if cloth_objs:
            phys.enable_physics = True
            physics_count = len(cloth_objs)
    return physics_count


def run_conversion(context, conv_settings):
    mustard_pkg = find_mustardui_package()
    if mustard_pkg is None or not hasattr(bpy.types.Scene, "MustardUI_Settings"):
        return False, "MustardUI addon is not enabled in Blender 5.1."

    arm_obj = conv_settings.target_armature or detect_main_armature(context)
    if arm_obj is None or arm_obj.type != "ARMATURE":
        return False, "No Armature found in the scene."

    body_obj = conv_settings.target_body or detect_body_mesh(context, arm_obj)
    if body_obj is None or body_obj.type != "MESH":
        return False, "No Body Mesh found for the selected armature."

    arm = arm_obj.data
    if arm.MustardUI_created:
        return False, f"Armature '{arm_obj.name}' is already configured in MustardUI."

    model_name = conv_settings.model_name.strip() or infer_model_name(arm_obj, body_obj)
    rig_settings = arm.MustardUI_RigSettings
    rig_settings.model_name = model_name
    rig_settings.model_body = body_obj
    rig_settings.model_armature_object = arm_obj
    rig_settings.model_MustardUI_naming_convention = False

    # Ensure active object is the armature in Object Mode
    if context.mode != "OBJECT":
        bpy.ops.object.mode_set(mode="OBJECT")
    bpy.ops.object.select_all(action="DESELECT")
    arm_obj.select_set(True)
    context.view_layer.objects.active = arm_obj

    hair_count = 0
    extras_count = 0
    outfit_count = 0

    if conv_settings.organize_outfits_hair:
        hair_objs, extras_objs, outfit_groups = classify_scene_objects(context, arm_obj, body_obj)

        if hair_objs and rig_settings.hair_collection is None:
            hair_coll = ensure_collection(f"{model_name} Hair", context.scene.collection, context.view_layer)
            for o in hair_objs:
                move_object_to_collection(o, hair_coll)
            rig_settings.hair_collection = hair_coll
            hair_count = len(hair_objs)

        if extras_objs and rig_settings.extras_collection is None:
            extras_coll = ensure_collection(f"{model_name} Extras", context.scene.collection, context.view_layer)
            for o in extras_objs:
                move_object_to_collection(o, extras_coll)
            rig_settings.extras_collection = extras_coll
            extras_count = len(extras_objs)

        if outfit_groups:
            outfits_root = ensure_collection(f"{model_name} Outfits", context.scene.collection, context.view_layer)
            existing_colls = {x.collection for x in rig_settings.outfits_collections if x.collection}
            for group_name, objs in outfit_groups.items():
                coll_name = group_name if group_name in bpy.data.collections else f"{model_name} - {group_name}"
                coll = ensure_collection(coll_name, outfits_root, context.view_layer)
                for o in objs:
                    move_object_to_collection(o, coll)
                if coll not in existing_colls:
                    entry = rig_settings.outfits_collections.add()
                    entry.collection = coll
                    existing_colls.add(coll)
                outfit_count += 1
            if len(rig_settings.outfits_collections) > 0:
                rig_settings.outfits_list = "Nude"

    # Point MustardUI selection to this armature
    m_settings = context.scene.MustardUI_Settings
    if not m_settings.viewport_model_selection:
        m_settings.panel_model_selection_armature = arm

    # Detect rig type & setup bone collections
    try:
        cfg_defs = importlib.import_module(f"{mustard_pkg}.configuration.definitions")
        rig_type = cfg_defs.mustardui_detect_rig_type(arm, arm_obj)
        rig_settings.model_rig_type = rig_type
    except Exception:
        rig_type = "other"

    bone_colls_count = 0
    if conv_settings.setup_bone_collections:
        if rig_type != "other":
            try:
                bpy.ops.mustardui.armature_smartcheck("EXEC_DEFAULT", reset_current_collections=True)
            except Exception:
                pass
        bone_colls_count = setup_generic_bone_collections(arm_obj)

    morph_count = 0
    if conv_settings.expose_morphs:
        morph_count = expose_morphs_to_mustardui(arm, body_obj, mustard_pkg, conv_settings.max_morphs)

    physics_count = 0
    if conv_settings.setup_modifiers_physics:
        physics_count = configure_modifiers_and_physics(arm, body_obj)

    # Finalize MustardUI configuration
    bpy.ops.mustardui.configuration()

    summary = (
        f"Converted '{model_name}' | Body: {body_obj.name} | "
        f"Outfits: {outfit_count}, Hair: {hair_count}, Extras: {extras_count} | "
        f"Bone Colls: {bone_colls_count}, Morphs: {morph_count}, Physics: {physics_count}"
    )
    return True, summary
