bl_info = {
    "name": "RGB MoCap Character Bridge",
    "author": "Antigravity",
    "version": (1, 0, 0),
    "blender": (5, 1, 0),
    "location": "View3D > Sidebar > RGB MoCap Bridge",
    "description": "Two-way bridge: export any Blender character (Rig + Face + Textures) to RGB MoCap Mixamo FBX, and import/bake RGB MoCap animations back onto your editable rig",
    "category": "Animation",
}

import bpy
from . import ui


class RGBMoCapBridgeSettings(bpy.types.PropertyGroup):
    target_armature: bpy.props.PointerProperty(
        name="Target Armature",
        description="Your editable character armature in Blender",
        type=bpy.types.Object,
        poll=lambda self, obj: obj.type == "ARMATURE",
    )
    target_body: bpy.props.PointerProperty(
        name="Body / Face Mesh",
        description="Main mesh containing facial shape keys (optional; all bound meshes are exported)",
        type=bpy.types.Object,
        poll=lambda self, obj: obj.type == "MESH",
    )
    export_path: bpy.props.StringProperty(
        name="Export FBX",
        description="Output Mixamo-compatible FBX path for RGB MoCap (File > Import Character...)",
        subtype="FILE_PATH",
        default="//character_rgbmocap.fbx",
    )
    import_fbx_path: bpy.props.StringProperty(
        name="RGB MoCap FBX",
        description="FBX exported from RGB MoCap (Export Character...)",
        subtype="FILE_PATH",
        default="",
    )
    export_mode: bpy.props.EnumProperty(
        name="Export Mode",
        description="Choose whether to export a clean Mannequin proxy or the full textured character",
        items=[
            ("MANNEQUIN_BODY", "Mannequin (Clean Body + Face)", "Export only the main body mesh with a clean clay mannequin material + ARKit face keys (no clothes/hair/textures)"),
            ("MANNEQUIN_CAPSULE", "Mannequin (Light Capsule)", "Generate a lightweight procedural mannequin around the bones (no original meshes)"),
            ("FULL", "Full Character (Meshes + Textures)", "Export all visible bound meshes with embedded textures"),
        ],
        default="MANNEQUIN_BODY",
    )
    include_fingers: bpy.props.BoolProperty(
        name="Include Finger Bones",
        description="Map and export finger bones for hand motion capture",
        default=True,
    )
    include_face_arkit: bpy.props.BoolProperty(
        name="Generate ARKit Face Keys",
        description="Map existing DAZ FACS / facial shape keys to ARKit 52 names on export",
        default=True,
    )
    embed_textures: bpy.props.BoolProperty(
        name="Pack & Embed Textures",
        description="Pack and embed Base Color textures into the exported FBX for RGB MoCap",
        default=True,
    )
    bake_on_import: bpy.props.BoolProperty(
        name="Bake to Editable Keyframes",
        description="Bake imported body & face animation directly onto your original rig and shape keys",
        default=True,
    )
    cleanup_imported: bpy.props.BoolProperty(
        name="Remove Temp Import Objects",
        description="Delete temporary imported FBX objects after baking onto your original character",
        default=True,
    )
    last_status: bpy.props.StringProperty(
        name="Status",
        default="Ready. Select your character and Export to RGB MoCap.",
    )


classes = (
    RGBMoCapBridgeSettings,
)


def register():
    for cls in classes:
        bpy.utils.register_class(cls)
    bpy.types.Scene.rgbmocap_bridge = bpy.props.PointerProperty(type=RGBMoCapBridgeSettings)
    ui.register()


def unregister():
    ui.unregister()
    if hasattr(bpy.types.Scene, "rgbmocap_bridge"):
        del bpy.types.Scene.rgbmocap_bridge
    for cls in reversed(classes):
        bpy.utils.unregister_class(cls)
