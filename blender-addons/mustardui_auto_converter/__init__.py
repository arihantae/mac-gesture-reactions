bl_info = {
    "name": "MustardUI Auto-Converter",
    "author": "Antigravity",
    "version": (1, 0, 0),
    "blender": (5, 1, 0),
    "location": "View3D > Sidebar > Mustard Converter",
    "description": "One-click converter to organize any character rig (DAZ, Rigify, Mixamo, custom) into MustardUI",
    "category": "Rigging",
}

import bpy
from . import ui


class MustardConverterSettings(bpy.types.PropertyGroup):
    model_name: bpy.props.StringProperty(
        name="Model Name",
        description="Name for the converted MustardUI character",
        default="",
    )
    target_armature: bpy.props.PointerProperty(
        name="Armature",
        description="Character armature to convert",
        type=bpy.types.Object,
        poll=lambda self, obj: obj.type == "ARMATURE",
    )
    target_body: bpy.props.PointerProperty(
        name="Body Mesh",
        description="Main body mesh of the character",
        type=bpy.types.Object,
        poll=lambda self, obj: obj.type == "MESH",
    )
    organize_outfits_hair: bpy.props.BoolProperty(
        name="Organize Outfits, Hair & Extras",
        description="Auto-detect and organize clothing, hair, and accessory meshes into MustardUI collections",
        default=True,
    )
    setup_bone_collections: bpy.props.BoolProperty(
        name="Setup Bone Collections",
        description="Create/configure Body, Face, Fingers, and IK/Control bone collections for MustardUI",
        default=True,
    )
    expose_morphs: bpy.props.BoolProperty(
        name="Expose Morph / Proportion Shape Keys",
        description="Expose non-corrective body/proportion shape keys as MustardUI sliders",
        default=True,
    )
    setup_modifiers_physics: bpy.props.BoolProperty(
        name="Setup Modifiers & Physics",
        description="Configure body Subdivision/Corrective Smooth toggles and detect Cloth/Physics modifiers",
        default=True,
    )
    max_morphs: bpy.props.IntProperty(
        name="Max Morph Sliders",
        description="Maximum number of shape key sliders to expose automatically",
        default=40,
        min=1,
        max=200,
    )
    last_summary: bpy.props.StringProperty(
        name="Scan Summary",
        default="Click Auto-Detect or Convert to MustardUI.",
    )


classes = (
    MustardConverterSettings,
)


def register():
    for cls in classes:
        bpy.utils.register_class(cls)
    bpy.types.Scene.mustard_converter = bpy.props.PointerProperty(type=MustardConverterSettings)
    ui.register()


def unregister():
    ui.unregister()
    if hasattr(bpy.types.Scene, "mustard_converter"):
        del bpy.types.Scene.mustard_converter
    for cls in reversed(classes):
        bpy.utils.unregister_class(cls)
