"""Jest kliplerini Unity için FBX'e aktarır ve her biri için .meta yazar (ilk içe aktarmada doğru Humanoid).

blender -b Art/Characters/TeacherMale/TeacherMale.blend -P Tools/blender/anim/export_clips.py -- <klip_dir> <çıktı_dir>

  <çıktı_dir>/<klip>.fbx       yalnız iskelet (erkek öğretmen iskeleti; Humanoid ile iki öğretmene de uyar) + klip.
                               greet/praise: köke bağlı küçük "Head" ağı, mouthSmileLeft/Right eğrileri (gülümseme;
                               modeldeki Head ağının blendshape'lerine yol adıyla bağlanır).
  <çıktı_dir>/<klip>.fbx.meta  ModelImporter: Humanoid (CreateFromThisModel) + Mixamo adlarıyla açık eşleme ve
                               iskelet (unity_skeleton.py), malzeme yok. Klip ayarlarını (ad, döngü, kök kilidi)
                               TeacherModelPostprocessor.OnPreprocessAnimation verir.
FBX ayarları modellerle aynıdır (c3_finalize.py): -Z ileri, Y yukarı, birincil kemik ekseni Y.

Faz 5c: kadın öğretmenin kendi klip seti (aynı klip verisi, kadın iskeleti):
blender -b Art/Characters/TeacherFemale/TeacherFemale.blend -P Tools/blender/anim/export_clips.py -- <kadın_klip_dir> \
    Assets/Animations/TeacherFemale
(<kadın_klip_dir>: ortak kliplerin char_guard.py'den geçmiş hali; avuç ve Unity ön kol bükümü koruması)
Humanoid kasları avatar açıklamasına göre aktarır; erkek iskeletli klip, A-pozu farklı kadına (ön kol 11°, üst kol
3,8°) Blender'daki pozdan 2-4 cm farklı uygulanıyordu (point_board'da ön kol göğse 7-10 mm giriyordu). Klip ve
karakter açıklaması aynı olunca Unity pozu Blender'la 1-3 mm içinde aynıdır (erkekte olduğu gibi). Rapor:
Art/Animations/clips_report.json (erkek, Assets/Animations/Teacher) ya da clips_report_<çıktı klasörü>.json.
"""
import hashlib
import json
import os
import sys

import bpy
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.dirname(HERE))
import human_limits  # noqa: E402
import tpose_meta  # noqa: E402
import anim_common as A  # noqa: E402
import apose  # noqa: E402
import clips_spec as C  # noqa: E402
import unity_skeleton as U  # noqa: E402

argv = sys.argv[sys.argv.index("--") + 1:]
CLIP_DIR, OUT = os.path.abspath(argv[0]), os.path.abspath(argv[1])
os.makedirs(OUT, exist_ok=True)
ROOT = os.path.abspath(os.path.join(HERE, "..", "..", ".."))

RIG = bpy.data.objects["Armature"]
for o in list(bpy.data.objects):
    if o is not RIG:
        bpy.data.objects.remove(o, do_unlink=True)
for c in list(bpy.data.collections):
    if c.name != "Collection":
        bpy.data.collections.remove(c)
# klipler ve .meta iskeleti A-poz dinlenmesine göre (karakter .meta'larındaki Humanoid referansı ile aynı)
apose.restore(RIG)
scene = bpy.context.scene
scene.render.fps = C.FPS
SMILE = ("mouthSmileLeft", "mouthSmileRight")


def smile_mesh(values):
    """Kök düzeyinde (modeldeki gibi) 'Head' adlı tek üçgenlik ağ; gülümseme şekil anahtarları canlandırılır."""
    me = bpy.data.meshes.new("Head")
    me.from_pydata([(0, 0, 1.6), (0.001, 0, 1.6), (0, 0, 1.601)], [], [(0, 1, 2)])
    ob = bpy.data.objects.new("Head", me)
    scene.collection.objects.link(ob)
    ob.shape_key_add(name="Basis")
    for n in SMILE:
        kb = ob.shape_key_add(name=n)
        kb.data[0].co.x += 0.0005
    for f, v in enumerate(values):
        for n in SMILE:
            kb = me.shape_keys.key_blocks[n]
            kb.value = float(v)
            kb.keyframe_insert("value", frame=f)
    for fc in me.shape_keys.animation_data.action.fcurves:
        for kp in fc.keyframe_points:
            kp.interpolation = 'LINEAR'
    return ob


def guid_for(rel):
    return hashlib.md5(("umman-mekdep/" + rel).encode("utf-8")).hexdigest()


def _v3(v):
    return "{x: %s, y: %s, z: %s}" % tuple(_n(x) for x in v)


def _q(v):
    return "{x: %s, y: %s, z: %s, w: %s}" % tuple(_n(x) for x in v)


def _n(x):
    x = float(x)
    if x == 0:
        return "0"
    return ("%.9g" % x)


def meta_text(guid, hd):
    L = ["fileFormatVersion: 2", "guid: " + guid, "ModelImporter:", "  serializedVersion: 24300",
         "  internalIDToNameTable: []", "  externalObjects: {}",
         "  materials:", "    materialImportMode: 0", "    materialName: 0", "    materialSearch: 1",
         "    materialLocation: 1",
         "  animations:", "    legacyGenerateAnimations: 4", "    bakeSimulation: 0", "    resampleCurves: 1",
         "    optimizeGameObjects: 0", "    removeConstantScaleCurves: 0", "    motionNodeName: ",
         "    animationImportErrors: ", "    animationImportWarnings: ", "    animationRetargetingWarnings: ",
         "    animationDoRetargetingWarnings: 0", "    importAnimatedCustomProperties: 0",
         "    importConstraints: 0", "    animationCompression: 1", "    animationRotationError: 0.5",
         "    animationPositionError: 0.5", "    animationScaleError: 0.5", "    animationWrapMode: 0",
         "    extraExposedTransformPaths: []", "    extraUserProperties: []", "    clipAnimations: []",
         "    isReadable: 0",
         "  meshes:", "    lODScreenPercentages: []", "    globalScale: 1", "    meshCompression: 0",
         "    addColliders: 0", "    useSRGBMaterialColor: 1", "    sortHierarchyByName: 1",
         "    importPhysicalCameras: 0", "    importVisibility: 0", "    importBlendShapes: 1",
         "    importCameras: 0", "    importLights: 0", "    nodeNameCollisionStrategy: 0",
         "    fileIdsGeneration: 1", "    swapUVChannels: 0", "    generateSecondaryUV: 0", "    useFileUnits: 1",
         "    keepQuads: 0", "    weldVertices: 1", "    bakeAxisConversion: 0", "    preserveHierarchy: 1",
         "    skinWeightsMode: 0", "    maxBonesPerVertex: 4", "    minBoneWeight: 0.001", "    optimizeBones: 1",
         "    meshOptimizationFlags: -1", "    indexFormat: 1", "    useFileScale: 1",
         "    strictVertexDataChecks: 0",
         "  tangentSpace:", "    normalSmoothAngle: 60", "    normalImportMode: 0", "    tangentImportMode: 3",
         "    normalCalculationMode: 0",
         "    legacyComputeAllNormalsFromSmoothingGroupsWhenMeshHasBlendShapes: 1",
         "    blendShapeNormalImportMode: 1", "    normalSmoothingSource: 0",
         "  referencedClips: []", "  importAnimation: 1",
         "  humanDescription:", "    serializedVersion: 3", "    human:"]
    for h in hd["human"]:
        L += ["    - boneName: " + h["boneName"], "      humanName: " + h["humanName"], "      limit:",
              "        min: {x: 0, y: 0, z: 0}", "        max: {x: 0, y: 0, z: 0}",
              "        value: {x: 0, y: 0, z: 0}", "        length: 0", "        modified: 0"]
    L.append("    skeleton:")
    for s in hd["skeleton"]:
        L += ["    - name: " + s["name"], "      parentName: ", "      position: " + _v3(s["position"]),
              "      rotation: " + _q(s["rotation"]), "      scale: " + _v3(s["scale"])]
    L += ["    armTwist: 0.5", "    foreArmTwist: 0.5", "    upperLegTwist: 0.5", "    legTwist: 0.5",
          "    armStretch: 0.05", "    legStretch: 0.05", "    feetSpacing: 0", "    globalScale: 1",
          "    rootMotionBoneName: ", "    hasTranslationDoF: 0", "    hasExtraRoot: 0",
          "    skeletonHasParents: 1",
          "  lastHumanDescriptionAvatarSource: {instanceID: 0}",
          "  autoGenerateAvatarMappingIfUnspecified: 1", "  animationType: 3", "  humanoidOversampling: 1",
          "  avatarSetup: 1", "  addHumanoidExtraRootOnlyWhenUsingAvatar: 0",
          "  importBlendShapeDeformPercent: 0", "  remapMaterialsIfMaterialImportModeIsNone: 1",
          "  additionalBone: 0", "  userData: ", "  assetBundleName: ", "  assetBundleVariant: ", ""]
    # kol kas sınırları karakterlerle aynı ve geniş; avatar açıklamasında kollar T-pozda (karakterlerle aynı)
    return tpose_meta.patch(human_limits.patch("\n".join(L))[0])[0]


report = {}
names = sorted(f[:-4] for f in os.listdir(CLIP_DIR) if f.endswith(".npz"))
for clip in names:
    d = np.load(os.path.join(CLIP_DIR, clip + ".npz"))
    bones = [str(b) for b in d["bones"]]
    quats = d["quats"].astype(np.float64)
    n = quats.shape[0]
    scene.name = clip
    act = A.to_action(RIG, bones, quats, clip)
    scene.frame_start, scene.frame_end = 0, n - 1
    extra = []
    head = None
    if clip in C.SMILE_CLIPS:
        head = smile_mesh(d["smile"])
        extra.append("Head")
    bpy.ops.object.select_all(action='DESELECT')
    RIG.select_set(True)
    if head:
        head.select_set(True)
    bpy.context.view_layer.objects.active = RIG
    path = os.path.join(OUT, clip + ".fbx")
    bpy.ops.export_scene.fbx(
        filepath=path, use_selection=True, object_types={'ARMATURE', 'MESH'},
        global_scale=1.0, apply_unit_scale=True, apply_scale_options='FBX_SCALE_ALL',
        axis_forward='-Z', axis_up='Y', bake_space_transform=True,
        use_mesh_modifiers=False, mesh_smooth_type='FACE', use_tspace=False,
        add_leaf_bones=False, primary_bone_axis='Y', secondary_bone_axis='X',
        use_armature_deform_only=False, armature_nodetype='NULL',
        bake_anim=True, bake_anim_use_all_bones=True, bake_anim_use_nla_strips=False,
        bake_anim_use_all_actions=False, bake_anim_force_startend_keying=True, bake_anim_step=1.0,
        bake_anim_simplify_factor=0.0, path_mode='STRIP', embed_textures=False)
    hd = U.compute(RIG, clip, extra)
    rel = os.path.relpath(path, ROOT).replace(os.sep, "/")
    meta = path + ".meta"
    guid = guid_for(rel)
    if os.path.exists(meta):                     # GUID korunur (sahne/controller referansları)
        for line in open(meta):
            if line.startswith("guid: "):
                guid = line.split()[1]
    with open(meta, "w", newline="\n") as f:
        f.write(meta_text(guid, hd))
    report[clip] = dict(frames=n, seconds=round((n - 1) / C.FPS, 3), loop=clip in C.LOOPING,
                        smile=clip in C.SMILE_CLIPS, bytes=os.path.getsize(path), take=scene.name)
    print("FBX_KLIP %-13s %3d kare %6d bayt" % (clip, n, os.path.getsize(path)))
    if head:
        bpy.data.objects.remove(head, do_unlink=True)
    bpy.data.actions.remove(act)

_out_name = os.path.basename(os.path.normpath(OUT))
_report = "clips_report.json" if _out_name == "Teacher" else "clips_report_%s.json" % _out_name
with open(os.path.join(ROOT, "Art", "Animations", _report), "w") as f:
    json.dump(report, f, indent=1, ensure_ascii=False)
