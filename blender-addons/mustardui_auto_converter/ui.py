import bpy

from .converter import run_conversion
from .scanner import (
    classify_scene_objects,
    collect_morph_shape_keys,
    detect_body_mesh,
    detect_main_armature,
    infer_model_name,
)


class MUSTARDCONV_OT_auto_detect(bpy.types.Operator):
    bl_idname = "mustard_converter.auto_detect"
    bl_label = "Auto-Detect Character"
    bl_description = "Scan the scene for the main armature, body mesh, outfits, hair, extras, and morphs"
    bl_options = {"REGISTER", "UNDO"}

    def execute(self, context):
        cs = context.scene.mustard_converter
        arm_obj = detect_main_armature(context)
        if arm_obj is None:
            cs.last_summary = "No Armature found in scene."
            self.report({"WARNING"}, cs.last_summary)
            return {"CANCELLED"}

        body_obj = detect_body_mesh(context, arm_obj)
        cs.target_armature = arm_obj
        cs.target_body = body_obj
        if not cs.model_name.strip():
            cs.model_name = infer_model_name(arm_obj, body_obj)

        hair, extras, outfits = classify_scene_objects(context, arm_obj, body_obj)
        morphs = collect_morph_shape_keys(body_obj, limit=cs.max_morphs)
        body_name = body_obj.name if body_obj else "None"
        cs.last_summary = (
            f"Detected '{cs.model_name}' | Body: {body_name} | "
            f"Outfits: {len(outfits)}, Hair: {len(hair)}, Extras: {len(extras)}, Morphs: {len(morphs)}"
        )
        self.report({"INFO"}, cs.last_summary)
        return {"FINISHED"}


class MUSTARDCONV_OT_convert(bpy.types.Operator):
    bl_idname = "mustard_converter.convert"
    bl_label = "Convert to MustardUI"
    bl_description = "Automatically organize and convert the character into a full MustardUI setup"
    bl_options = {"REGISTER", "UNDO"}

    def execute(self, context):
        cs = context.scene.mustard_converter
        ok, msg = run_conversion(context, cs)
        cs.last_summary = msg
        self.report({"INFO"} if ok else {"ERROR"}, msg)
        return {"FINISHED"} if ok else {"CANCELLED"}


class MUSTARDCONV_PT_main(bpy.types.Panel):
    bl_label = "MustardUI Auto-Converter"
    bl_idname = "MUSTARDCONV_PT_main"
    bl_space_type = "VIEW_3D"
    bl_region_type = "UI"
    bl_category = "Mustard Converter"

    def draw(self, context):
        layout = self.layout
        cs = context.scene.mustard_converter

        box = layout.box()
        box.label(text="Target Character", icon="ARMATURE_DATA")
        box.operator("mustard_converter.auto_detect", icon="VIEWZOOM")
        box.prop(cs, "model_name")
        box.prop(cs, "target_armature")
        box.prop(cs, "target_body")

        box2 = layout.box()
        box2.label(text="Conversion Options", icon="PREFERENCES")
        box2.prop(cs, "organize_outfits_hair")
        box2.prop(cs, "setup_bone_collections")
        box2.prop(cs, "expose_morphs")
        if cs.expose_morphs:
            box2.prop(cs, "max_morphs")
        box2.prop(cs, "setup_modifiers_physics")

        row = layout.row()
        row.scale_y = 1.4
        row.operator("mustard_converter.convert", icon="CHECKMARK")

        if cs.last_summary:
            info = layout.box()
            info.label(text=cs.last_summary, icon="INFO")


classes = (
    MUSTARDCONV_OT_auto_detect,
    MUSTARDCONV_OT_convert,
    MUSTARDCONV_PT_main,
)


def register():
    for cls in classes:
        bpy.utils.register_class(cls)


def unregister():
    for cls in reversed(classes):
        bpy.utils.unregister_class(cls)
