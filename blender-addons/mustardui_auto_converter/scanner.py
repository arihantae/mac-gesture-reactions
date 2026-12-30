import re
import bpy

HAIR_KEYWORDS = (
    "hair", "bangs", "ponytail", "braid", "wig", "eyelash", "lashes", "lash",
    "scalp", "bun", "twin_tail", "twintail", "beard", "mustache",
)

EXTRAS_KEYWORDS = (
    "eyebrow", "brow", "glasses", "goggles", "teeth", "tooth", "tongue",
    "eye", "cornea", "iris", "sclera", "tear", "mouth", "gum",
    "earring", "necklace", "bracelet", "watch", "ring", "choker",
    "hat", "cap", "helmet", "crown", "mask", "wing", "tail", "horn",
    "piercing", "headband", "ribbon", "bow",
)

OUTFIT_KEYWORDS = (
    "outfit", "dress", "wear", "cloth", "costume", "suit", "attire",
    "top", "shirt", "tshirt", "tank", "blouse", "sweater", "hoodie", "jacket", "coat",
    "pants", "jeans", "shorts", "skirt", "legging", "trouser",
    "shoe", "boot", "sneaker", "heel", "sandal", "sock", "stocking",
    "bra", "panties", "underwear", "lingerie", "bikini", "swim",
    "glove", "belt", "scarf", "tie", "vest", "armor", "cape", "cloak",
)

IGNORE_SHAPE_KEY_PATTERNS = (
    r"^basis$",
    r"^(nm_)?pjcm",
    r"^facs_",
    r"^key\s*\d+$",
    r"^edit$",
    r"^thicken$",
    r"^base_body_shape$",
    r"shape\.transferred$",
    r"^head_fit",
)


def is_mesh_bound_to_armature(mesh_obj, arm_obj):
    if mesh_obj.type != "MESH" or arm_obj is None:
        return False
    if mesh_obj.parent == arm_obj:
        return True
    for mod in mesh_obj.modifiers:
        if mod.type == "ARMATURE" and mod.object == arm_obj:
            return True
    return False


def detect_main_armature(context):
    active = context.active_object
    if active and active.type == "ARMATURE":
        return active
    armatures = [o for o in context.scene.objects if o.type == "ARMATURE"]
    if not armatures:
        return None
    return max(armatures, key=lambda o: len(o.data.bones))


def detect_body_mesh(context, arm_obj):
    if arm_obj is None:
        return None
    candidates = [o for o in context.scene.objects if is_mesh_bound_to_armature(o, arm_obj)]
    if not candidates:
        candidates = [o for o in context.scene.objects if o.type == "MESH"]
    if not candidates:
        return None

    non_accessory = [
        o for o in candidates
        if not any(k in o.name.lower() for k in HAIR_KEYWORDS + EXTRAS_KEYWORDS + OUTFIT_KEYWORDS)
    ]
    pool = non_accessory if non_accessory else candidates

    def score(obj):
        name = obj.name.lower()
        verts = len(obj.data.vertices)
        bonus = 0
        if any(w in name for w in ("body", "base", "genesis", "character")):
            bonus += 50000
        return verts + bonus

    return max(pool, key=score)


def infer_model_name(arm_obj, body_obj):
    import os
    raw = arm_obj.name if arm_obj else (body_obj.name if body_obj else "Character")
    cleaned = re.sub(r"(?i)(armature|female\s*rig|male\s*rig|rig|skeleton)", "", raw).strip("_. -")
    if cleaned:
        return cleaned
    if bpy.data.filepath:
        stem = os.path.splitext(os.path.basename(bpy.data.filepath))[0].strip("_. -")
        if stem:
            return stem
    if body_obj:
        cleaned_body = re.sub(r"(?i)(base\s*female|base\s*male|body|mesh)", "", body_obj.name).strip("_. -")
        if cleaned_body:
            return cleaned_body
    return raw


def clean_outfit_group_name(name):
    base = re.sub(r"[._]\d+$", "", name)
    base = re.sub(r"^(?:ris_|daz_|g8f_|g8m_)", "", base, flags=re.IGNORECASE)
    base = base.replace("_", " ").strip(" .-")
    return base.title() if base else name


def classify_scene_objects(context, arm_obj, body_obj):
    hair = []
    extras = []
    outfits = {}

    bound_meshes = [
        o for o in context.scene.objects
        if o.type == "MESH" and o != body_obj and is_mesh_bound_to_armature(o, arm_obj)
    ]

    for obj in bound_meshes:
        lower = obj.name.lower()
        if any(k in lower for k in HAIR_KEYWORDS):
            hair.append(obj)
        elif any(k in lower for k in EXTRAS_KEYWORDS):
            extras.append(obj)
        else:
            # Check if object is already inside a dedicated outfit-like collection
            outfit_coll = None
            for coll in obj.users_collection:
                if coll == context.scene.collection:
                    continue
                cl = coll.name.lower()
                if any(w in cl for w in ("outfit", "dress", "wear", "cloth", "costume", "suit")):
                    outfit_coll = coll
                    break
            key = outfit_coll.name if outfit_coll else clean_outfit_group_name(obj.name)
            outfits.setdefault(key, []).append(obj)

    return hair, extras, outfits


def is_morph_shape_key(key_name):
    lower = key_name.lower().strip()
    for pat in IGNORE_SHAPE_KEY_PATTERNS:
        if re.search(pat, lower):
            return False
    return True


def collect_morph_shape_keys(body_obj, limit=40):
    if body_obj is None or body_obj.type != "MESH" or not body_obj.data.shape_keys:
        return []
    morphs = []
    for kb in body_obj.data.shape_keys.key_blocks:
        if is_morph_shape_key(kb.name):
            morphs.append(kb.name)
        if len(morphs) >= limit:
            break
    return morphs
