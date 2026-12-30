MIXAMO_BODY_HIERARCHY = [
    ("Hips", None),
    ("Spine", "Hips"),
    ("Spine1", "Spine"),
    ("Spine2", "Spine1"),
    ("Neck", "Spine2"),
    ("Head", "Neck"),
    ("LeftShoulder", "Spine2"),
    ("LeftArm", "LeftShoulder"),
    ("LeftForeArm", "LeftArm"),
    ("LeftHand", "LeftForeArm"),
    ("RightShoulder", "Spine2"),
    ("RightArm", "RightShoulder"),
    ("RightForeArm", "RightArm"),
    ("RightHand", "RightForeArm"),
    ("LeftUpLeg", "Hips"),
    ("LeftLeg", "LeftUpLeg"),
    ("LeftFoot", "LeftLeg"),
    ("LeftToeBase", "LeftFoot"),
    ("RightUpLeg", "Hips"),
    ("RightLeg", "RightUpLeg"),
    ("RightFoot", "RightLeg"),
    ("RightToeBase", "RightFoot"),
]

FINGER_CHAINS = []
for side, hand in (("Left", "LeftHand"), ("Right", "RightHand")):
    for finger in ("Thumb", "Index", "Middle", "Ring", "Pinky"):
        FINGER_CHAINS.append((f"{side}Hand{finger}1", hand))
        FINGER_CHAINS.append((f"{side}Hand{finger}2", f"{side}Hand{finger}1"))
        FINGER_CHAINS.append((f"{side}Hand{finger}3", f"{side}Hand{finger}2"))

BONE_CANDIDATES = {
    "Hips": ("mixamorig:hips", "hips", "hip", "pelvis", "org-spine", "def-spine"),
    "Spine": ("mixamorig:spine", "spine", "abdomenlower", "abdomen", "org-spine.001", "def-spine.001"),
    "Spine1": ("mixamorig:spine1", "spine1", "spine.001", "abdomenupper", "chestlower", "org-spine.002", "def-spine.002"),
    "Spine2": ("mixamorig:spine2", "spine2", "spine.002", "chestupper", "chest", "upperchest", "org-spine.003", "def-spine.003"),
    "Neck": ("mixamorig:neck", "neck", "necklower", "neck.001", "org-neck", "def-neck"),
    "Head": ("mixamorig:head", "head", "org-head", "def-head"),
    "LeftShoulder": ("mixamorig:leftshoulder", "leftshoulder", "lcollar", "collar.l", "shoulder.l", "clavicle.l", "org-shoulder.l", "def-shoulder.l"),
    "LeftArm": ("mixamorig:leftarm", "leftarm", "leftupperarm", "lshldrbend", "shldrbend.l", "upper_arm.l", "upperarm.l", "arm.l", "org-upper_arm.l", "def-upper_arm.l"),
    "LeftForeArm": ("mixamorig:leftforearm", "leftforearm", "leftlowerarm", "lforearmbend", "forearmbend.l", "forearm.l", "lowerarm.l", "org-forearm.l", "def-forearm.l"),
    "LeftHand": ("mixamorig:lefthand", "lefthand", "lhand", "hand.l", "wrist.l", "org-hand.l", "def-hand.l"),
    "RightShoulder": ("mixamorig:rightshoulder", "rightshoulder", "rcollar", "collar.r", "shoulder.r", "clavicle.r", "org-shoulder.r", "def-shoulder.r"),
    "RightArm": ("mixamorig:rightarm", "rightarm", "rightupperarm", "rshldrbend", "shldrbend.r", "upper_arm.r", "upperarm.r", "arm.r", "org-upper_arm.r", "def-upper_arm.r"),
    "RightForeArm": ("mixamorig:rightforearm", "rightforearm", "rightlowerarm", "rforearmbend", "forearmbend.r", "forearm.r", "lowerarm.r", "org-forearm.r", "def-forearm.r"),
    "RightHand": ("mixamorig:righthand", "righthand", "rhand", "hand.r", "wrist.r", "org-hand.r", "def-hand.r"),
    "LeftUpLeg": ("mixamorig:leftupleg", "leftupleg", "leftupperleg", "lthighbend", "thighbend.l", "thigh.l", "upleg.l", "org-thigh.l", "def-thigh.l"),
    "LeftLeg": ("mixamorig:leftleg", "leftleg", "leftlowerleg", "lshin", "shin.l", "calf.l", "leg.l", "org-shin.l", "def-shin.l"),
    "LeftFoot": ("mixamorig:leftfoot", "leftfoot", "lfoot", "foot.l", "ankle.l", "org-foot.l", "def-foot.l"),
    "LeftToeBase": ("mixamorig:lefttoebase", "lefttoebase", "lefttoes", "ltoe", "toe.l", "toes.l", "org-toe.l", "def-toe.l"),
    "RightUpLeg": ("mixamorig:rightupleg", "rightupleg", "rightupperleg", "rthighbend", "thighbend.r", "thigh.r", "upleg.r", "org-thigh.r", "def-thigh.r"),
    "RightLeg": ("mixamorig:rightleg", "rightleg", "rightlowerleg", "rshin", "shin.r", "calf.r", "leg.r", "org-shin.r", "def-shin.r"),
    "RightFoot": ("mixamorig:rightfoot", "rightfoot", "rfoot", "foot.r", "ankle.r", "org-foot.r", "def-foot.r"),
    "RightToeBase": ("mixamorig:righttoebase", "righttoebase", "righttoes", "rtoe", "toe.r", "toes.r", "org-toe.r", "def-toe.r"),
}

# Twist / helper bones that should merge their vertex weights into the parent Mixamo bone
TWIST_MERGE_MAP = {
    "lshldrtwist": "LeftArm",
    "shldrtwist.l": "LeftArm",
    "rshldrtwist": "RightArm",
    "shldrtwist.r": "RightArm",
    "lforearmtwist": "LeftForeArm",
    "forearmtwist.l": "LeftForeArm",
    "rforearmtwist": "RightForeArm",
    "forearmtwist.r": "RightForeArm",
    "lthightwist": "LeftUpLeg",
    "thightwist.l": "LeftUpLeg",
    "rthightwist": "RightUpLeg",
    "thightwist.r": "RightUpLeg",
    "lbigtoe": "LeftToeBase",
    "rbigtoe": "RightToeBase",
    "lsmalltoe": "LeftToeBase",
    "rsmalltoe": "RightToeBase",
}

for side, s_short, s_dot in (("Left", "l", ".l"), ("Right", "r", ".r")):
    for f_mix, f_aliases in (
        ("Thumb", ("thumb",)),
        ("Index", ("index", "f_index")),
        ("Middle", ("middle", "mid", "f_middle")),
        ("Ring", ("ring", "f_ring")),
        ("Pinky", ("pinky", "little", "f_pinky")),
    ):
        for idx in ("1", "2", "3"):
            mix_key = f"{side}Hand{f_mix}{idx}"
            cands = [f"mixamorig:{mix_key.lower()}", mix_key.lower()]
            idx_num = int(idx)
            rigify_idx = f"0{idx_num}"
            for fa in f_aliases:
                cands.extend([
                    f"{s_short}{fa}{idx}",
                    f"{fa}{idx}{s_dot}",
                    f"{fa}.0{idx_num}{s_dot}",
                    f"org-{fa}.{rigify_idx}{s_dot}",
                    f"def-{fa}.{rigify_idx}{s_dot}",
                ])
            BONE_CANDIDATES[mix_key] = tuple(cands)


def resolve_bone_mapping(arm_obj, include_fingers=True):
    """Map Mixamo bone names -> actual bone names in arm_obj."""
    bones = arm_obj.data.bones
    by_lower = {b.name.lower(): b.name for b in bones}
    mapping = {}
    used = set()

    keys = [k for k, _ in MIXAMO_BODY_HIERARCHY]
    if include_fingers:
        keys.extend(k for k, _ in FINGER_CHAINS)

    for mix_name in keys:
        cands = BONE_CANDIDATES.get(mix_name, ())
        found = None
        for cand in cands:
            if cand in by_lower and by_lower[cand] not in used:
                found = by_lower[cand]
                break
        if found is None:
            # Substring fallback for unique matches
            for cand in cands[:3]:
                for b_low, b_real in by_lower.items():
                    if b_real not in used and b_low.endswith(cand):
                        found = b_real
                        break
                if found:
                    break
        if found:
            mapping[mix_name] = found
            used.add(found)

    return mapping
