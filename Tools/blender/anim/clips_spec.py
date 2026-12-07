"""12 jest klibinin tarifi (kılavuz bölüm 6). Adlar TeacherNames.cs ile birebir.

Koordinatlar: karakter -Y'ye bakar (Blender), +X karakterin solu = izleyicinin sağı, Z yukarı.
Tahta izleyiciye göre solda = karakterin sağında = -X.
Açılar derece: (eğim/pitch X: + öne, sapma/yaw Z: + karakterin soluna (izleyicinin sağına), yuvarlanma/roll Y).
head_damp: mocap baş/boyun dönüşlerinin ne kadarı kalır (bakışı GazeController yönetir).

mocap  : Rocketbox (MIT) kaynağı; seg = [(baş, son, kare_sayısı)] kaynak karelerinden yeniden örneklenir.
keys   : anahtar pozlar (kare, poz). Kollar IK ile: el bileği yerine avuç merkezi hedeflenir.
  "R"/"L": None = dinlenme kolu (idle), yoksa dict(pos, fwd, palm, pole, fingers, space)
    pos   avuç merkezi; space="chest" ise Spine2 başına göre (göğüsle birlikte hareket eder), "world" dünya
    fwd   parmakların yönü, palm avuç içinin baktığı yön (dünya/göğüs eksenlerinde)
    pole  dirseğin gideceği yön (omuzdan uzak bir nokta, göğüs uzayında)
    fingers 0 = açık el (dinlenme iskeletindeki düz parmaklar), 1 = idle'daki gevşek parmaklar
  "spine"/"neck": (pitch, yaw, roll) toplam; omurgaya 0.3/0.3/0.4, boyun/başa 0.4/0.6 dağıtılır
  "smile": 0..1 mouthSmileLeft/Right (yalnız greet ve praise; kılavuz istisnası)
Her klip idle pozunda başlar ve biter (build_clips.py ilk/son karelerde idle'a kesin olarak bağlar).
"""

FPS = 30
IDLE_SOURCE = ("m_idle_breathe_03", 0, 135)  # idle pozu = bu bölümün ilk karesi

OPEN = 0.15
RELAX = 0.85

# Kalbe el (Türkmen saygı selamı): sağ el göğsün sol tarafına; geçişte el gövdenin önünden gelir.
HEART_R = dict(pos=(0.075, -0.24, 0.17), fwd=(0.75, 0.15, 0.65), palm=(-0.1, 1.0, -0.1), pole=(-0.65, -0.45, -0.4),
               fingers=0.1, space="chest")
HEART_VIA = dict(pos=(-0.08, -0.30, -0.06), fwd=(0.45, -0.45, 0.75), palm=(0.1, 0.9, 0.2), pole=(-0.6, 0.1, -0.5),
                 fingers=0.4, space="chest")
# Düşünme: sağ el avuç yukarı çeneyi altından tutar (parmaklar gevşek), baş hafif yukarı ve yana
CHIN_R = dict(pos=(0.0, -0.215, 0.29), fwd=(0.25, 0.25, 0.93), palm=(0.0, 1.0, -0.27), pole=(-0.3, -0.75, -0.6),
              fingers=0.5, space="chest")   # el çenenin önünde dik, avuç yüze dönük; parmak uçları çenede, ağız açık kalır
CHIN_VIA = dict(pos=(-0.10, -0.30, 0.02), fwd=(0.2, -0.6, 0.75), palm=(0.2, 0.9, 0.1), pole=(-0.5, 0.1, -0.6),
                fingers=0.8, space="chest")


def _approve(z):
    """Onay: sağ el göğüs önünde, avuç yukarı ve öğrenciye dönük, parmaklar açık."""
    return dict(pos=(-0.12, -0.35, z), fwd=(-0.2, -0.9, 0.38), palm=(0.15, -0.35, 0.92), pole=(-0.6, 0.3, -0.4),
                fingers=OPEN, space="chest")


def _soothe(z):
    """Yatıştırma: iki el göğüs altında, avuçlar aşağı, parmaklar öne."""
    return {"R": dict(pos=(-0.12, -0.40, z + 0.09), fwd=(-0.15, -0.98, 0.05), palm=(0.1, 0.0, -1.0), pole=(-0.6, 0.3, -0.4),
                      fingers=OPEN, space="chest"),
            "L": dict(pos=(0.12, -0.40, z + 0.09), fwd=(0.15, -0.98, 0.05), palm=(-0.1, 0.0, -1.0), pole=(0.6, 0.3, -0.4),
                      fingers=OPEN, space="chest")}


CLIPS = {
    "idle_breathe": dict(kind="mocap", src="m_idle_breathe_03", seg=[(0, 135, 135)], loop=True),
    "talk_1": dict(kind="mocap", src="m_gestic_talk_relaxed_01", seg=[(175, 290, 105)], loop=True, head_damp=0.6),
    "talk_2": dict(kind="mocap", src="m_gestic_talk_neutral_01", seg=[(10, 125, 105)], loop=True, head_damp=0.6),
    "talk_3": dict(kind="mocap", src="m_gestic_talk_neutral_03", seg=[(530, 640, 105)], loop=True, head_damp=0.6),
    "listen": dict(kind="mocap", src="m_gestic_listen_neutral_01", seg=[(160, 250, 90)], loop=True, head_damp=0.25,
                   head=[(0, (0, 0, 0)), (30, (2, 3, 6)), (60, (1, 2, 5)), (90, (0, 0, 0))]),
    "think": dict(kind="keys", frames=60, keys=[
        (0, {}),
        (8, {"R": CHIN_VIA, "neck": (-2, -3, 2)}),
        (18, {"R": CHIN_R, "spine": (0, -3, 0), "neck": (-7, -10, 5)}),
        (42, {"R": CHIN_R, "spine": (0, -3, 0), "neck": (-8, -12, 6)}),
        (50, {"R": CHIN_VIA, "neck": (-2, -4, 2)}),
        (60, {}),
    ]),
    "nod": dict(kind="keys", frames=30, keys=[
        (0, {}),
        (8, {"neck": (12, 0, 0)}),
        (15, {"neck": (2, 0, 0)}),
        (22, {"neck": (7, 0, 0)}),
        (30, {}),
    ]),
    "greet": dict(kind="keys", frames=60, keys=[
        (0, {}),
        (8, {"R": HEART_VIA, "smile": 0.3}),
        (17, {"R": HEART_R, "smile": 0.6}),
        (27, {"R": HEART_R, "spine": (5, 0, 0), "neck": (14, 0, 0), "smile": 0.7}),
        (39, {"R": HEART_R, "spine": (5, 0, 0), "neck": (14, 0, 0), "smile": 0.7}),
        (48, {"R": HEART_R, "neck": (2, 0, 0), "smile": 0.5}),
        (53, {"R": HEART_VIA, "smile": 0.3}),
        (60, {}),
    ]),
    "point_board": dict(kind="keys", frames=75, keys=[
        (0, {}),
        (20, {"spine": (0, -16, 0), "neck": (2, -14, 0),
              "R": dict(pos=(-0.20, -0.29, 0.15), fwd=(-0.8, -0.35, 0.45), palm=(0.1, -0.5, 0.85),
                        pole=(-0.6, 0.2, -0.5), fingers=0.0, space="world_chest")}),
        (46, {"spine": (0, -16, 0), "neck": (2, -16, 0),
              "R": dict(pos=(-0.21, -0.28, 0.17), fwd=(-0.8, -0.3, 0.5), palm=(0.1, -0.5, 0.85),
                        pole=(-0.6, 0.2, -0.5), fingers=0.0, space="world_chest")}),
        (75, {}),
    ]),
    "explain": dict(kind="keys", frames=75, keys=[
        (0, {}),
        (18, {"spine": (3, 0, 0), "neck": (3, 0, -2),
              "R": dict(pos=(-0.14, -0.33, 0.0), fwd=(-0.25, -0.95, 0.1), palm=(0.15, 0.0, 1.0),
                        pole=(-0.6, 0.3, -0.4), fingers=OPEN, space="chest"),
              "L": dict(pos=(0.14, -0.33, 0.0), fwd=(0.25, -0.95, 0.1), palm=(-0.15, 0.0, 1.0),
                        pole=(0.6, 0.3, -0.4), fingers=OPEN, space="chest")}),
        (40, {"spine": (2, 0, 0), "neck": (0, 0, 2),
              "R": dict(pos=(-0.20, -0.31, 0.03), fwd=(-0.5, -0.85, 0.1), palm=(0.3, 0.0, 1.0),
                        pole=(-0.6, 0.3, -0.4), fingers=OPEN, space="chest"),
              "L": dict(pos=(0.20, -0.31, 0.03), fwd=(0.5, -0.85, 0.1), palm=(-0.3, 0.0, 1.0),
                        pole=(0.6, 0.3, -0.4), fingers=OPEN, space="chest")}),
        (54, {"spine": (2, 0, 0), "neck": (2, 0, 0),
              "R": dict(pos=(-0.19, -0.31, 0.02), fwd=(-0.45, -0.88, 0.1), palm=(0.3, 0.0, 1.0),
                        pole=(-0.6, 0.3, -0.4), fingers=0.3, space="chest"),
              "L": dict(pos=(0.19, -0.31, 0.02), fwd=(0.45, -0.88, 0.1), palm=(-0.3, 0.0, 1.0),
                        pole=(0.6, 0.3, -0.4), fingers=0.3, space="chest")}),
        (75, {}),
    ]),
    # Övgü (kılavuz: gülümseme, baş sallama, açık avuçla onaylayıcı jest): sağ el avuç yukarı-öne öğrenciye
    # doğru açılır, iki baş onayı, geniş gülümseme
    "praise": dict(kind="keys", frames=60, keys=[
        (0, {}),
        (14, {"smile": 0.8, "neck": (4, 0, 0), "R": _approve(0.06)}),
        (22, {"smile": 0.9, "neck": (10, 0, 0), "R": _approve(0.07)}),
        (30, {"smile": 0.9, "neck": (2, 0, 0), "R": _approve(0.07)}),
        (37, {"smile": 0.9, "neck": (8, 0, 0), "R": _approve(0.07)}),
        (44, {"smile": 0.8, "neck": (2, 0, 0), "R": dict(_approve(0.05), fingers=0.3)}),
        (60, {}),
    ]),
    # Cesaretlendirme (kılavuz: öne doğru yumuşak eğilme, yatıştırıcı jest): hafif öne eğilme, baş yana eğik,
    # iki el avuç aşağı göğüs altında yavaşça iki kez "sakin, olur" diye iner
    "encourage": dict(kind="keys", frames=60, keys=[
        (0, {}),
        (16, {"spine": (6, 0, 0), "neck": (3, 0, 6), **_soothe(0.02)}),
        (25, {"spine": (7, 0, 0), "neck": (6, 0, 7), **_soothe(-0.03)}),
        (33, {"spine": (7, 0, 0), "neck": (3, 0, 7), **_soothe(0.01)}),
        (42, {"spine": (6, 0, 0), "neck": (6, 0, 6), **_soothe(-0.035)}),
        (60, {}),
    ]),
}

LOOPING = ["idle_breathe", "talk_1", "talk_2", "talk_3", "listen"]
SMILE_CLIPS = ["greet", "praise"]
