"""RSIM - reglage DIRECT de la base MOZA via le SDK officiel MOZA Racing (MOZA_API_C.dll + MOZA_SDK.dll).

Les DLL ne sont PAS dans le depot (licence MOZA) : elles sont copiees sur le PC dans <RSIM>/moza_sdk/
(depuis MOZA_SDK.zip, dossier SDK_CSharp/x64). Pit House doit tourner (le SDK passe par lui).
API C (signatures lues dans MOZA_API_CSharp.dll) :
  void installMozaSDK_C() / removeMozaSDK_C()
  int  setMotorXxx_C(int v)                       -> ERRORCODE (0 = OK)
  int  setMotorLimitAngle_C(int limit, int game)
  int  getMotorXxx_C(int* err)
  void getMotorLimitAngle_C(int* limit, int* game, int* err)
  int  setMotorEqualizerAmp_C(StringIntMap)        StringIntMap {int size; KeyValuePair* data}, KeyValuePair {int value; char* key}
"""
import ctypes
import os
import threading
import time

ERR = {0: "OK", 1: "SDK non charge", 2: "base MOZA introuvable", 3: "valeur hors plage", 4: "parametre invalide",
       5: "donnees perdues", 6: "effet impossible", 7: "encodage", 8: "erreur FFB", 9: "firmware trop ancien",
       10: "Pit House pas pret"}

# cle RSIM -> (fonction SDK, min, max)
PARAMS = {
    "ffb":        ("FfbStrength", 0, 100),            # intensite FFB du jeu (%)
    "torque":     ("PeakTorque", 50, 100),            # limite de couple (%)
    "road":       ("RoadSensitivity", 0, 10),         # sensibilite route
    "speed":      ("LimitWheelSpeed", 10, 100),       # vitesse max du volant (%)
    "spring":     ("SpringStrength", 0, 100),         # ressort (retour au centre artificiel)
    "damper":     ("NaturalDamper", 0, 100),          # amortissement naturel
    "friction":   ("NaturalFriction", 0, 100),        # friction naturelle
    "inertia":    ("NaturalInertia", 100, 500),       # inertie naturelle
    "sdamp":      ("SpeedDamping", 0, 100),           # amortissement selon la vitesse
    "sdampStart": ("SpeedDampingStartPoint", 0, 400), # depart de l'amortissement selon la vitesse (km/h)
    "handsOff":   ("HandsOffProtection", 0, 1),
    "reverse":    ("FfbReverse", 0, 1),
}
EQ_KEYS = ("EqualizerAmp7_5", "EqualizerAmp13", "EqualizerAmp22_5", "EqualizerAmp39", "EqualizerAmp55", "EqualizerAmp100")
EQ_HZ = ("7,5 Hz", "13 Hz", "22,5 Hz", "39 Hz", "55 Hz", "100 Hz")


class _KV(ctypes.Structure):
    _fields_ = [("value", ctypes.c_int), ("key", ctypes.c_char_p)]


class _Map(ctypes.Structure):
    _fields_ = [("size", ctypes.c_int), ("data", ctypes.POINTER(_KV))]


class Moza:
    def __init__(self, base):
        self.dir = os.path.join(base, "moza_sdk")
        self.dll = None
        self.ready = False
        self.error = ""
        self.lock = threading.RLock()
        self.t_install = 0.0
        self.found = False

    # ------------------------------------------------------------------ chargement
    def available(self):
        return os.path.isfile(os.path.join(self.dir, "MOZA_API_C.dll"))

    def _load(self):
        if self.dll:
            return True
        if not self.available():
            self.error = "SDK MOZA absent : copie MOZA_API_C.dll et MOZA_SDK.dll dans moza_sdk/"
            return False
        try:
            if hasattr(os, "add_dll_directory"):
                os.add_dll_directory(self.dir)
            ctypes.WinDLL(os.path.join(self.dir, "MOZA_SDK.dll"))
            d = ctypes.WinDLL(os.path.join(self.dir, "MOZA_API_C.dll"))
            for name, _lo, _hi in PARAMS.values():
                getattr(d, "setMotor%s_C" % name).argtypes = [ctypes.c_int]
                getattr(d, "setMotor%s_C" % name).restype = ctypes.c_int
                getattr(d, "getMotor%s_C" % name).argtypes = [ctypes.POINTER(ctypes.c_int)]
                getattr(d, "getMotor%s_C" % name).restype = ctypes.c_int
            d.setMotorLimitAngle_C.argtypes = [ctypes.c_int, ctypes.c_int]
            d.setMotorLimitAngle_C.restype = ctypes.c_int
            d.getMotorLimitAngle_C.argtypes = [ctypes.POINTER(ctypes.c_int)] * 3
            d.getMotorLimitAngle_C.restype = None
            d.setMotorEqualizerAmp_C.argtypes = [_Map]
            d.setMotorEqualizerAmp_C.restype = ctypes.c_int
            d.installMozaSDK_C.restype = None
            d.removeMozaSDK_C.restype = None
            self.dll = d
            return True
        except Exception as e:
            self.error = "SDK MOZA : chargement impossible (%s)" % e
            return False

    def start(self):
        """installMozaSDK + 3 s (comme l'exemple MOZA) ; a faire une fois, Pit House ouvert."""
        with self.lock:
            if self.ready:
                return True
            if not self._load():
                return False
            try:
                self.dll.installMozaSDK_C()
                self.t_install = time.time()
            except Exception as e:
                self.error = "SDK MOZA : %s" % e
                return False
            # le SDK cherche Pit House puis la base en tache de fond : on attend qu'elle reponde (max 20 s)
            err, a, g = ctypes.c_int(0), ctypes.c_int(0), ctypes.c_int(0)
            code = 1
            for _ in range(40):
                time.sleep(0.5)
                err.value = 0
                self.dll.getMotorLimitAngle_C(ctypes.byref(a), ctypes.byref(g), ctypes.byref(err))
                code = err.value
                if code == 0:
                    break
            print("  > SDK MOZA : %s (code %d, angle %d)" % (ERR.get(code, "?"), code, a.value))
            if code:
                self.error = ("SDK MOZA : base introuvable (code 2) — Pit House doit tourner en mode SDK : bouton « Reconnecter »"
                              if code == 2 else "SDK MOZA : %s (code %d)" % (ERR.get(code, "?"), code))
                self.ready = True                         # on garde le SDK charge : la base peut arriver plus tard
                self.found = False
                return True
            self.ready, self.found, self.error = True, True, ""
            return True

    def pithouse_sdk(self):
        """Le SDK parle a Pit House lance en MODE SDK (« MOZA Pit House.exe -m --sdk », il le lance lui-meme).
        Un Pit House ouvert normalement ne repond pas au SDK (code 2) : on le ferme puis on relance le SDK."""
        import subprocess
        with self.lock:
            self.reset()
            try:
                subprocess.run(["taskkill", "/IM", "MOZA Pit House.exe", "/F"], capture_output=True, timeout=10,
                               creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
            except Exception:
                pass
            time.sleep(2.5)
            self.error = ""
        ok = self.start()
        return dict(self.status(), ok=ok and self.found)

    def reset(self):
        """Pit House relance / base rebranchee : on recharge le SDK au prochain appel."""
        with self.lock:
            if self.dll and self.ready:
                try:
                    self.dll.removeMozaSDK_C()
                except Exception:
                    pass
            self.ready = False

    # ------------------------------------------------------------------ lecture / ecriture
    def read(self):
        if not self.start():
            return {"ok": False, "error": self.error}
        out, err = {}, ctypes.c_int(0)
        with self.lock:
            a, g = ctypes.c_int(0), ctypes.c_int(0)
            self.dll.getMotorLimitAngle_C(ctypes.byref(a), ctypes.byref(g), ctypes.byref(err))
            if err.value:
                code = err.value
                print("  ! SDK MOZA lecture : code %d" % code)
                return {"ok": False, "code": code, "error": ERR.get(code, "erreur %d" % code) + " (code %d)" % code}
            self.found, self.error = True, ""
            out["angle"], out["gameAngle"] = a.value, g.value
            for k, (name, _lo, _hi) in PARAMS.items():
                err.value = 0
                v = getattr(self.dll, "getMotor%s_C" % name)(ctypes.byref(err))
                if not err.value:
                    out[k] = v
        return {"ok": True, "values": out}

    def apply(self, p):
        """p = {angle, gameAngle, ffb, torque, road, speed, spring, damper, friction, inertia, sdamp, sdampStart, eq:[6]}"""
        if not self.start():
            return {"ok": False, "error": self.error}
        done, bad = [], []
        with self.lock:
            def chk(label, code):
                (done if code == 0 else bad).append(label if code == 0 else "%s : %s" % (label, ERR.get(code, code)))
                return code
            if p.get("angle"):
                lim = int(max(90, min(2000, p["angle"])))
                game = int(max(90, min(lim, p.get("gameAngle") or lim)))
                c_ = chk("angle", self.dll.setMotorLimitAngle_C(lim, game))
                if c_ in (1, 2, 10):
                    print("  ! SDK MOZA reglage : code %d" % c_)
                    return {"ok": False, "code": c_, "error": "%s (code %d)" % (ERR.get(c_), c_), "bad": bad}
            for k, (name, lo, hi) in PARAMS.items():
                if p.get(k) is None:
                    continue
                v = int(round(max(lo, min(hi, float(p[k])))))
                chk(k, getattr(self.dll, "setMotor%s_C" % name)(v))
            eq = p.get("eq")
            if isinstance(eq, (list, tuple)) and len(eq) == 6:
                keys = [ctypes.c_char_p(k.encode()) for k in EQ_KEYS]
                arr = (_KV * 6)(*[_KV(int(max(0, min(100 if i == 5 else 500, eq[i]))), keys[i]) for i in range(6)])
                chk("eq", self.dll.setMotorEqualizerAmp_C(_Map(6, ctypes.cast(arr, ctypes.POINTER(_KV)))))
        return {"ok": not bad, "done": done, "bad": bad}

    def status(self):
        return {"sdk": self.available(), "ready": self.ready and self.found, "loaded": self.ready, "error": self.error, "dir": self.dir}
