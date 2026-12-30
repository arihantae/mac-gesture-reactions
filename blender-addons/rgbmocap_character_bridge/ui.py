import bpy

from .bone_mapper import resolve_bone_mapping
from .bridge_ops import export_to_rgbmocap, import_from_rgbmocap


class RGBMOCAP_BRIDGE_OT_auto_detect(bpy.types.Operator):
    bl_idname = "rgbmocap_bridge.auto_detect"
    bl_label = "Auto-Detect Character"
    bl_options = {"REGISTER", "UNDO"}

    def execute(self, context):
        s = context.scene.rgbmocap_bridge
        arm = context.active_object if (context.active_object and context.active_object.type == "ARMATURE") else None
        if arm is None:
            arms = [o for o in context.scene.objects if o.type == "ARMATURE"]
            arm = max(arms, key=lambda o: len(o.data.bones)) if arms else None
        if arm is None:
            s.last_status = "No Armature found."
            return {"CANCELLED"}
        s.target_armature = arm
        mapping = resolve_bone_mapping(arm, include_fingers=s.include_fingers)
        s.last_status = f"Detected '{arm.name}' ({len(mapping)} Mixamo-mappable bones)."
        return {"FINISHED"}


class RGBMOCAP_BRIDGE_OT_export(bpy.types.Operator):
    bl_idname = "rgbmocap_bridge.export"
    bl_label = "1. Export Character to RGB MoCap"
    bl_options = {"REGISTER", "UNDO"}

    def execute(self, context):
        s = context.scene.rgbmocap_bridge
        ok, msg = export_to_rgbmocap(context, s)
        s.last_status = msg
        self.report({"INFO"} if ok else {"ERROR"}, msg)
        return {"FINISHED"} if ok else {"CANCELLED"}


class RGBMOCAP_BRIDGE_OT_import(bpy.types.Operator):
    bl_idname = "rgbmocap_bridge.import_anim"
    bl_label = "2. Import & Apply RGB MoCap FBX"
    bl_options = {"REGISTER", "UNDO"}

    def execute(self, context):
        s = context.scene.rgbmocap_bridge
        ok, msg = import_from_rgbmocap(context, s)
        s.last_status = msg
        self.report({"INFO"} if ok else {"ERROR"}, msg)
        return {"FINISHED"} if ok else {"CANCELLED"}


class RGBMOCAP_BRIDGE_PT_main(bpy.types.Panel):
    bl_label = "RGB MoCap Character Bridge"
    bl_idname = "RGBMOCAP_BRIDGE_PT_main"
    bl_space_type = "VIEW_3D"
    bl_region_type = "UI"
    bl_category = "RGB MoCap Bridge"

    def draw(self, context):
        layout = self.layout
        s = context.scene.rgbmocap_bridge

        box = layout.box()
        box.label(text="Editable Character", icon="ARMATURE_DATA")
        box.operator("rgbmocap_bridge.auto_detect", icon="VIEWZOOM")
        box.prop(s, "target_armature")

        exp = layout.box()
        exp.label(text="Step 1: Send to RGB MoCap", icon="EXPORT")
        exp.prop(s, "export_mode")
        exp.prop(s, "export_path")
        exp.prop(s, "include_fingers")
        exp.prop(s, "include_face_arkit")
        if s.export_mode == "FULL":
            exp.prop(s, "embed_textures")
        row = exp.row()
        row.scale_y = 1.3
        row.operator("rgbmocap_bridge.export", icon="CHECKMARK")

        imp = layout.box()
        imp.label(text="Step 2: Bring Animation Back", icon="IMPORT")
        imp.prop(s, "import_fbx_path")
        imp.prop(s, "bake_on_import")
        imp.prop(s, "cleanup_imported")
        row2 = imp.row()
        row2.scale_y = 1.3
        row2.operator("rgbmocap_bridge.import_anim", icon="ACTION")

        if s.last_status:
            st = layout.box()
            st.label(text=s.last_status, icon="INFO")


classes = (
    RGBMOCAP_BRIDGE_OT_auto_detect,
    RGBMOCAP_BRIDGE_OT_export,
    RGBMOCAP_BRIDGE_OT_import,
    RGBMOCAP_BRIDGE_PT_main,
)


def register():
    for cls in classes:
        bpy.utils.register_class(cls)


def unregister():
    for cls in reversed(classes):
        bpy.utils.unregister_class(cls)
