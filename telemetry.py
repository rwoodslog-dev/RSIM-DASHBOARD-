"""RSIM Dash - lecture de la telemetrie (memoire partagee Windows).

Jeux : Assetto Corsa / ACC / AC Rally (meme format), Le Mans Ultimate (plugin rF2),
Automobilista 2 (format Project CARS 2), RaceRoom ($R3E v3.x), EA WRC / DiRT Rally / BeamNG (UDP) + source DEMO.
Les offsets ont ete calcules a partir des headers officiels (voir README).
Ne cree JAMAIS de mapping : OpenFileMappingW uniquement (sinon on peut casser le jeu).
"""
import ctypes
import math
import re
import struct
import subprocess
import sys
import time

IS_WIN = sys.platform == "win32"

# ---------------------------------------------------------------- memoire partagee
if IS_WIN:
    from ctypes import wintypes
    _k32 = ctypes.WinDLL("kernel32", use_last_error=True)
    _k32.OpenFileMappingW.argtypes = [wintypes.DWORD, wintypes.BOOL, wintypes.LPCWSTR]
    _k32.OpenFileMappingW.restype = wintypes.HANDLE
    _k32.MapViewOfFile.argtypes = [wintypes.HANDLE, wintypes.DWORD, wintypes.DWORD, wintypes.DWORD, ctypes.c_size_t]
    _k32.MapViewOfFile.restype = ctypes.c_void_p
    _k32.UnmapViewOfFile.argtypes = [ctypes.c_void_p]
    _k32.CloseHandle.argtypes = [wintypes.HANDLE]
    FILE_MAP_READ = 0x0004


MEM_DENIED = {"at": 0.0, "name": ""}      # derniere memoire partagee refusee (acces refuse = jeu lance en administrateur)


class SharedMem:
    """Vue en lecture seule sur un mapping existant."""

    def __init__(self, name, size):
        self.name, self.size, self.h, self.ptr = name, size, None, None

    def open(self):
        if not IS_WIN:
            return False
        h = _k32.OpenFileMappingW(FILE_MAP_READ, False, self.name)
        if not h:
            if ctypes.get_last_error() == 5:                 # ERROR_ACCESS_DENIED : le jeu tourne en administrateur, pas RSIM
                MEM_DENIED.update(at=time.time(), name=self.name)
            return False
        p = _k32.MapViewOfFile(h, FILE_MAP_READ, 0, 0, self.size)
        if not p:
            _k32.CloseHandle(h)
            return False
        self.h, self.ptr = h, p
        return True

    def read(self):
        return ctypes.string_at(self.ptr, self.size)

    def read_at(self, off, n):
        """Lecture d'un morceau seulement (grosses memoires comme LMU_Data : 324 Ko)."""
        return ctypes.string_at(self.ptr + off, n)

    def close(self):
        if self.ptr:
            _k32.UnmapViewOfFile(self.ptr)
        if self.h:
            _k32.CloseHandle(self.h)
        self.h = self.ptr = None


def f32(b, o): return struct.unpack_from("<f", b, o)[0]
def f64(b, o): return struct.unpack_from("<d", b, o)[0]
def i32(b, o): return struct.unpack_from("<i", b, o)[0]
def u32(b, o): return struct.unpack_from("<I", b, o)[0]
def u8(b, o): return b[o]
def f32n(b, o, n): return list(struct.unpack_from("<%df" % n, b, o))
def f64n(b, o, n): return list(struct.unpack_from("<%dd" % n, b, o))


def cstr(b, o, n):
    return b[o:o + n].split(b"\0", 1)[0].decode("utf-8", "replace").strip()


def wstr(b, o, n):
    return b[o:o + 2 * n].decode("utf-16-le", "replace").split("\0", 1)[0].strip()


def running_processes():
    """Noms des exe en cours (minuscules). Windows uniquement."""
    if not IS_WIN:
        return set()
    try:
        raw = subprocess.run(["tasklist", "/fo", "csv", "/nh"], capture_output=True,
                             creationflags=0x08000000, timeout=5).stdout or b""
        out = raw.decode("mbcs" if IS_WIN else "utf-8", "replace")
        return {line.split('","')[0].strip('"').lower() for line in out.splitlines() if line}
    except Exception:
        return set()


def blank():
    """Format normalise envoye au telephone."""
    return dict(game="", car="", carClass="", gear=0, rpm=0.0, maxRpm=0.0, shiftRpm=0.0, speed=0.0,
                throttle=0.0, brake=0.0, clutch=0.0, fuel=0.0, fuelCap=0.0, fuelPerLap=0.0,
                tc=None, abs=None, map=None, bb=None, limiter=False, lights=False, absActive=False,
                tcActive=False, water=None, oil=None, turbo=None, tyreT=[None] * 4, tyreP=[None] * 4,
                brakeT=[None] * 4, tyreWear=[None] * 4, lap=0, pos=0, cur=None, last=None, best=None,
                delta=None, sessionLeft=None, inPit=False, paused=False,
                track="", steer=None, lapPct=None, trackLen=None, exhaustT=None, lightsStage=0, blinkL=None, blinkR=None,
                engineOn=None, posX=None, posZ=None, heading=None, ffb=None, gLat=None, gLon=None, carId=None)


# ---------------------------------------------------------------- Assetto Corsa / ACC / AC Rally
class AcFamily:
    """acpmf_* : AC (acs.exe), ACC, AC Rally (memes champs que ACC pour physics/static)."""
    PH_FULL, PH_BASE = 800, 368       # ACC complet / AC1 minimal (jusqu'a clutch)
    GR_FULL, GR_BASE = 1416, 252
    GR_BIG = 1500                     # jusqu'aux clignotants (directionLightsLeft/Right)
    ST = 420

    def __init__(self):
        self.ph = self.gr = self.st = None
        self.full = self.gr_big = False
        self.last_id, self.last_change = None, 0
        self.dead_pid = None              # compteur physique fige au moment de la fermeture
        self.label = "Assetto Corsa"

    def open(self):
        for full in (True, False):
            ph = SharedMem("Local\\acpmf_physics", self.PH_FULL if full else self.PH_BASE)
            gr = SharedMem("Local\\acpmf_graphics", self.GR_BIG if full else self.GR_BASE)
            st = SharedMem("Local\\acpmf_static", self.ST)
            self.gr_big = full
            if full and not gr.open():                  # page graphique plus courte : sans clignotants
                gr = SharedMem("Local\\acpmf_graphics", self.GR_FULL)
                self.gr_big = False
            if ph.open() and gr.open() and st.open():
                pid = i32(ph.read(), 0)
                if self.dead_pid is not None and pid == self.dead_pid:
                    # memoire encore ouverte (jeu ferme / menus / autre appli) mais plus de donnees : pas de faux "jeu detecte"
                    for m in (ph, gr, st):
                        m.close()
                    return False
                self.dead_pid = None
                self.ph, self.gr, self.st, self.full = ph, gr, st, full
                procs = running_processes()
                if "acs.exe" in procs:
                    self.label, self.full = "Assetto Corsa", False
                elif "ac2-win64-shipping.exe" in procs:
                    self.label = "ACC"
                elif any("rally" in p or p.startswith("acr") for p in procs):
                    self.label = "AC Rally"
                else:
                    self.label = "ACC / AC Rally"
                self.last_change = time.time()
                return True
            for m in (ph, gr, st):
                m.close()
        return False

    def close(self):
        for m in (self.ph, self.gr, self.st):
            if m:
                m.close()
        self.ph = self.gr = self.st = None
        self.dead_pid, self.last_id = self.last_id, None

    def read(self):
        p, g, s = self.ph.read(), self.gr.read(), self.st.read()
        pid = i32(p, 0)
        if pid != self.last_id:
            self.last_id, self.last_change = pid, time.time()
        d = blank()
        d["game"] = self.label
        d["car"] = wstr(s, 68, 33)
        d["track"] = wstr(s, 134, 33)
        d["steer"] = f32(p, 24)
        ff = f32(p, 308)                           # finalFF : force envoyee au volant par le jeu (1 = 100 %, au-dela = sature)
        d["ffb"] = ff if -5 < ff < 5 else None
        gx, gz = f32(p, 44), f32(p, 52)            # accG : lateral / longitudinal (g)
        if -8 < gx < 8 and -8 < gz < 8:
            d["gLat"], d["gLon"] = gx, gz
        lp = f32(g, 248)
        d["lapPct"] = lp if 0 <= lp <= 1 else None
        dt_ = f32(g, 156)                          # distanceTraveled (m) : AC Rally = distance dans la speciale (notes du copilote)
        d["distTrav"] = dt_ if 0 <= dt_ < 200000 else None
        gear = i32(p, 16)
        d["gear"] = gear - 1                       # AC : 0=R 1=N 2=1ere
        d["rpm"] = float(i32(p, 20))
        d["maxRpm"] = float(i32(s, 412))
        d["speed"] = f32(p, 28)
        d["throttle"], d["brake"] = f32(p, 4), f32(p, 8)
        d["clutch"] = 1.0 - f32(p, 364)            # AC : 1 = embraye
        d["fuel"], d["fuelCap"] = f32(p, 12), f32(s, 416)
        d["tyreP"] = f32n(p, 88, 4)
        d["tyreT"] = f32n(p, 152, 4)
        d["tyreWear"] = f32n(p, 120, 4)
        d["brakeT"] = f32n(p, 348, 4)
        d["limiter"] = i32(p, 248) > 0
        tb = f32(p, 276)
        d["turbo"] = tb if tb > 0 else None
        status = i32(g, 4)                         # 0 off, 1 replay, 2 live, 3 pause
        moving_pk = time.time() - self.last_change < 0.5  # la physique tourne encore
        # AC Rally ne remplit pas toujours ce statut (reste a 0) : on se fie alors a la physique qui avance
        d["paused"] = (status == 3 and f32(p, 28) < 1) or (status == 0 and not moving_pk)
        d["lap"], d["pos"] = i32(g, 132), i32(g, 136)
        d["cur"], d["last"], d["best"] = (ms(i32(g, 140)), ms(i32(g, 144)), ms(i32(g, 148)))
        if "Rally" in (self.label or "") or d["cur"] is None:   # AC Rally : le vrai chrono de la speciale est le texte « MM:SS:mmm » (currentTime)
            try:
                m_ = re.match(r"^(\d+):(\d\d)[:.](\d{3})$", bytes(g[12:42]).decode("utf-16-le", "ignore").split("\x00")[0].strip())
                if m_:
                    v_ = int(m_.group(1)) * 60 + int(m_.group(2)) + int(m_.group(3)) / 1000.0
                    d["cur"] = v_ if v_ > 0 else None
                elif "Rally" in (self.label or ""):
                    d["cur"] = None if not (d["cur"] and d["cur"] < 7200) else d["cur"]
            except Exception:
                pass
        stl = f32(g, 152)
        d["sessionLeft"] = stl / 1000.0 if stl > 0 else None
        d["inPit"] = i32(g, 160) > 0
        d["sesRaw"] = i32(g, 8)                    # AC/ACC : 0 essais, 1 qualif, 2 course, 3 hotlap, 4 contre-la-montre, 5 drift, 6 drag, 7 hotstint
        at, rt = f32(p, 288), f32(p, 292)          # temperatures air / piste
        if -30 < at < 60 and -30 < rt < 80 and (at or rt):
            d["airT"], d["roadT"] = round(at, 1), round(rt, 1)
        nl = i32(g, 172)
        if 0 < nl < 1000:
            d["lapsTotal"] = nl
        nc = i32(g, 252) if self.full else i32(s, 64)
        if 0 < nc <= 120:
            d["numCars"] = nc
        if self.full:
            bb = f32(p, 564)
            d["bb"] = bb * 100 if 0 < bb < 1 else None
            cm = i32(p, 588)
            if cm > 0:
                d["maxRpm"] = float(cm)
            w = f32(p, 712)
            d["water"] = w if w > 0 else None
            d["tc"], d["map"], d["abs"] = i32(g, 1268), i32(g, 1276), i32(g, 1280)
            fx = f32(g, 1284)
            d["fuelPerLap"] = fx if fx > 0 else 0.0
            ls_ = i32(g, 1296)
            d["lights"] = ls_ > 0
            d["lightsStage"] = ls_ if 0 <= ls_ <= 2 else 0     # 1 = feux, 2 = pleins phares
            ex = f32(g, 1300)
            d["exhaustT"] = ex if 50 < ex < 1500 else None
            if self.gr_big:
                bl, br = i32(g, 1492), i32(g, 1496)
                if bl in (0, 1) and br in (0, 1):
                    d["blinkL"], d["blinkR"] = bl, br
            dl = i32(g, 1360)
            d["delta"] = dl / 1000.0 if abs(dl) < 600000 else None
            d["tcActive"] = f32(p, 204) > 0
            hd = f32(p, 208)                                     # cap de la voiture (radians)
            d["heading"] = hd if -7 < hd < 7 else None
            try:                                                 # position sur la piste (carCoordinates de la voiture du joueur)
                n = max(1, min(60, i32(g, 252)))
                me = i32(g, 1216)
                idx = next((k for k in range(n) if i32(g, 976 + 4 * k) == me), 0)
                px, py, pz = f32n(g, 256 + 12 * idx, 3)
                if (px or pz) and abs(px) < 1e6 and abs(pz) < 1e6:
                    d["posX"], d["posZ"] = round(px, 2), round(pz, 2)
            except Exception:
                pass
            d["absActive"] = f32(p, 252) > 0
        else:                                                    # Assetto Corsa (1) : position du joueur = carCoordinates (graphics +252), cap = heading (physics +208)
            try:
                hd = f32(p, 208)
                d["heading"] = hd if -7 < hd < 7 else None
                px, py, pz = f32n(g, 252, 3)
                if (px or pz) and abs(px) < 1e6 and abs(pz) < 1e6:
                    d["posX"], d["posZ"] = round(px, 2), round(pz, 2)
            except Exception:
                pass
        return d

    def alive(self):
        return time.time() - self.last_change < 4


def ms(v):
    return v / 1000.0 if 0 < v < 2147483000 else None


# ---------------------------------------------------------------- Le Mans Ultimate
# Structures rF2 (packed 4) : ScoringInfo 548, VehicleScoring 584, VehicleTelemetry 1888, Wheel 260.
def lmu_parse(t, vo, s, si, psb, ps=None):
    """t/vo = telemetrie joueur ; s/si = scoring info ; psb/ps = scoring joueur (buffer + offset, ou None)."""
    if psb is not None and not isinstance(psb, (bytes, bytearray)):
        psb, ps = s, psb                                # ancien appel : offset dans le buffer scoring
    elif psb is None:
        ps = None
    d = blank()
    d["game"] = "Le Mans Ultimate"
    d["track"] = cstr(s, si, 64)
    tl = f64(s, si + 88)
    d["trackLen"] = tl if 100 < tl < 100000 else None
    if vo is None:
        d["paused"] = True
        return d
    d["car"] = cstr(t, vo + 32, 64)
    if ps is not None:
        d["carClass"] = cstr(psb, ps + 200, 32)
        d["pos"] = u8(psb, ps + 199)
        d["inPit"] = bool(u8(psb, ps + 198))
        d["best"] = pos_or_none(f64(psb, ps + 144))
        d["last"] = pos_or_none(f64(psb, ps + 168))
        d["cur"] = pos_or_none(f64(psb, ps + 464))
        ld = f64(psb, ps + 104)
        if d["trackLen"] and 0 <= ld <= d["trackLen"] * 1.01:
            d["lapPct"] = min(1.0, ld / d["trackLen"])
    d["steer"] = f64(t, vo + 404)
    d["gear"] = i32(t, vo + 352)
    d["rpm"] = f64(t, vo + 356)
    d["maxRpm"] = f64(t, vo + 532)
    d["water"], d["oil"] = f64(t, vo + 364), f64(t, vo + 372)
    d["throttle"], d["brake"], d["clutch"] = f64(t, vo + 388), f64(t, vo + 396), f64(t, vo + 412)
    lv = f64n(t, vo + 184, 3)
    d["speed"] = math.sqrt(sum(x * x for x in lv)) * 3.6
    d["fuel"], d["fuelCap"] = f64(t, vo + 524), f64(t, vo + 608)
    d["lights"] = bool(u8(t, vo + 543))
    d["limiter"] = bool(u8(t, vo + 604))
    rb = f64(t, vo + 664)
    d["bb"] = (1 - rb) * 100 if 0 < rb < 1 else None
    tb = f64(t, vo + 672)
    d["turbo"] = tb / 100000.0 if tb > 1000 else None     # Pa -> bar
    d["lap"] = i32(t, vo + 20)
    px, _, pz = f64n(t, vo + 160, 3)
    d["posX"], d["posZ"] = px, pz
    tt, tp, bt, tw = [], [], [], []
    for w in range(4):
        wo = vo + 848 + w * 260
        temps = f64n(t, wo + 128, 3)
        tt.append(sum(temps) / 3 - 273.15)
        tp.append(f64(t, wo + 120) / 100.0)                 # kPa -> bar
        bt.append(f64(t, wo + 24))
        tw.append(f64(t, wo + 152))
    d["tyreT"], d["tyreP"], d["brakeT"], d["tyreWear"] = tt, tp, bt, tw
    return d


def lmu_board(b, n):
    """Classement LMU depuis le scoring (584 o / voiture)."""
    out = []
    for k in range(n):
        o = k * 584
        lb = i32(b, o + 252)
        tb = f64(b, o + 244)
        out.append({"p": b[o + 199], "n": cstr(b, o + 4, 32), "c": cstr(b, o + 200, 32), "car": cstr(b, o + 36, 64),
                    "l": struct.unpack_from("<h", b, o + 100)[0], "g": round(tb, 3) if lb == 0 else None, "gl": lb,
                    "i": round(f64(b, o + 240 - 8), 3) if i32(b, o + 240) == 0 else None, "il": i32(b, o + 240),
                    "b": pos_or_none(f64(b, o + 144)), "last": pos_or_none(f64(b, o + 168)),
                    "pit": bool(b[o + 198]), "me": bool(b[o + 196]),
                    "ld": round(f64(b, o + 104), 1), "x": round(f64(b, o + 264), 1), "z": round(f64(b, o + 280), 1)})
    out.sort(key=lambda r: r["p"] or 999)
    return out


LMU_SESSION = ["Test"] + ["Practice"] * 4 + ["Qualifying"] * 4 + ["Warmup"] + ["Race"] * 4


def lmu_extra(tv, si, ps):
    """Valeurs brutes LMU (noms SimHub GameRawData.*) + session / drapeaux / meteo pour les dashs SimHub."""
    r = {"mliftandcoastprogress": tv[766], "mvirtualenergy": f32(tv, 776), "mtccut": tv[754], "mtcslip": tv[752],
         "mtc": tv[750], "mabs": tv[756], "mmotormap": tv[758], "mwiperstate": tv[749], "mfrontantisway": tv[762],
         "mrearantisway": tv[764], "mmigration": tv[760], "msoc": f32(tv, 772), "mregen": f32(tv, 768),
         "mbatterychargefraction": f64(tv, 704), "mdeltabest": f64(tv, 696), "mturboboostpressure": f64(tv, 672),
         "mrearbrakebias": f64(tv, 664), "mheadlights": tv[543], "mfronttirecompoundindex": tv[606],
         "mrearTirecompoundindex".lower(): tv[607], "mtracklimitssteps": tv[767], "mlapinvalidated": tv[745],
         "mtimegapcarahead": f32(tv, 780), "mtimegapcarbehind": f32(tv, 784), "melectricboostmotorstate": tv[744],
         "mavgpathwetness": f64(si, 332), "mraining": f64(si, 220), "mgamephase": si[108], "myellowflagstate": struct.unpack_from("<b", si, 109)[0]}
    r["lapInvalid"] = bool(tv[745])                       # tour invalide (limites de piste)
    r["rain"] = r["mraining"] > 0.1
    for k in range(3):
        r["msectorflag0%d" % (k + 1)] = struct.unpack_from("<b", si, 110 + k)[0]
    for w in range(4):
        wo = 848 + w * 260
        p = "mwheels0%d." % (w + 1)
        r[p + "mpressure"] = f64(tv, wo + 120)
        r[p + "mbraketemp"] = f64(tv, wo + 24)
        r[p + "mwear"] = f64(tv, wo + 152)
        r[p + "mtirecarcasstemperature"] = f64(tv, wo + 204)          # Kelvin, comme dans SimHub
        for k, v in enumerate(f64n(tv, wo + 212, 3)):
            r[p + "mtireinnerlayertemperature0%d" % (k + 1)] = v
        for k, v in enumerate(f64n(tv, wo + 128, 3)):
            r[p + "mtemperature0%d" % (k + 1)] = v
    ses = i32(si, 64)
    out = {"airT": f64(si, 228), "roadT": f64(si, 236), "session": LMU_SESSION[ses] if 0 <= ses < len(LMU_SESSION) else "",
           "sector": max(0, i32(tv, 600)), "phase": si[108], "lapsDone": max(0, i32(tv, 20) - 1)}
    yellow = r["myellowflagstate"] > 0 or any(r["msectorflag0%d" % (k + 1)] > 0 for k in range(3))
    if ps is not None:
        r["mpitstate"], r["mflag"] = ps[457], ps[504]
        r["mheadlights_s"] = ps[456]
        out["lapsDone"] = struct.unpack_from("<h", ps, 100)[0]
        out["pitLane"] = bool(ps[198]) or ps[457] in (2, 3, 4)   # mInPits / mPitState (approche, arret, sortie)
        yellow = yellow or bool(ps[505])
        out["flagBlue"] = ps[504] == 6
    out["flagYellow"] = yellow
    out["flagGreen"] = si[108] == 5 and not yellow
    out["raw"] = {k: (round(v, 4) if isinstance(v, float) else v) for k, v in r.items()}
    return out


class LMUNative:
    """Memoire partagee native de LMU ("LMU_Data", sans plugin).
    Il faut activer dans le jeu : Parametres > Gameplay > Enable Plugins (puis relancer LMU)."""
    SIZE = 324820
    SI, SV, NMAX = 1632, 2192, 104                     # scoring info, scoring vehicules
    TACT, TVEH = 128464, 128468                        # activeVehicles/playerIdx/playerHasVehicle, telemetrie vehicules
    EV_TEL = 44                                        # compteur SME_UPDATE_TELEMETRY

    def __init__(self):
        self.m = None
        self.last_v, self.last_change, self.dead = None, 0, None

    def sig(self, m):
        """Signature qui bouge tant que LMU tourne : compteurs d'evenements + horloge scoring + horloge physique joueur."""
        ev = m.read_at(0, 64)
        et = f64(m.read_at(self.SI + 68, 8), 0)
        hdr = m.read_at(self.TACT, 3)
        el = f64(m.read_at(self.TVEH + hdr[1] * 1888 + 12, 8), 0) if hdr[1] < self.NMAX else 0
        return (ev, et, el)

    def open(self):
        m = SharedMem("LMU_Data", self.SIZE)
        if not m.open():
            return False
        if self.dead is not None and self.sig(m) == self.dead:   # memoire encore la mais LMU ne bouge plus
            m.close()
            return False
        self.m, self.dead, self.last_change = m, None, time.time()
        self.ps_i = None
        return True

    def close(self):
        if self.m:
            try:
                self.dead = self.sig(self.m)
            except Exception:
                self.dead = None
            self.m.close()
        self.m, self.last_v = None, None

    def read(self):
        """On ne copie que ~3 Ko (infos session + joueur) au lieu des 324 Ko de LMU_Data."""
        m = self.m
        v = self.sig(m)
        if v != self.last_v:
            self.last_v, self.last_change = v, time.time()
        si = m.read_at(self.SI, 548)
        nsc = max(0, min(i32(si, 104), self.NMAX))
        ps = None
        i = self.ps_i                                   # le joueur garde en general le meme emplacement
        if i is None or i >= nsc or not m.read_at(self.SV + i * 584 + 196, 1)[0]:
            i = None
            if nsc:
                flags = m.read_at(self.SV, nsc * 584)
                i = next((k for k in range(nsc) if flags[k * 584 + 196]), None)
            self.ps_i = i
        if i is not None:
            ps = m.read_at(self.SV + i * 584, 584)
        hdr = m.read_at(self.TACT, 3)
        nact, idx, has = hdr[0], hdr[1], hdr[2]
        tv = m.read_at(self.TVEH + idx * 1888, 1888) if has and idx < self.NMAX else None
        if tv is None and ps is not None:               # secours : voiture du joueur retrouvee par son ID
            pid = i32(ps, 0)
            for k in range(min(max(nact, nsc), self.NMAX)):
                if i32(m.read_at(self.TVEH + k * 1888, 4), 0) == pid:
                    tv = m.read_at(self.TVEH + k * 1888, 1888)
                    break
        d = lmu_parse(tv, 0 if tv else None, si, 0, ps, 0)
        now = time.time()
        if nsc and now - getattr(self, "board_at", 0) > 0.5:      # classement : 2 fois / s suffit
            self.board_at, self.board = now, lmu_board(m.read_at(self.SV, nsc * 584), nsc)
        d["board"] = getattr(self, "board", []) if nsc else []
        d["numCars"] = nsc
        if tv:
            d["tc"], d["abs"], d["map"] = tv[750], tv[756], tv[758]
            d["absActive"], d["tcActive"] = bool(tv[746]), bool(tv[747])
            dl = f64(tv, 696)
            d["delta"] = dl if -100 < dl < 100 else 0.0
            sl = f32(si, 340)
            d["sessionLeft"] = sl if 0 < sl < 360000 else None
            d["paused"] = not si[115]                     # mInRealtime = 0 : menus / moniteur
            d.update(lmu_extra(tv, si, ps))
            model = cstr(tv, 796, 30)                   # ex. "BMW M4 LMGT3" (car = nom d'equipe dans LMU)
            if model and model.lower() not in (d["carClass"] or "").lower():
                d["carClass"] = ("%s %s" % (d["carClass"], model)).strip()
        return d

    def alive(self):
        return time.time() - self.last_change < 6


class LMU:
    """Ancien plugin rF2 ($rFactor2SMMP_*$) : 8 octets de version + 4 (hint), 128 vehicules."""
    VEH_T, VEH_S = 1888, 584
    TEL = 16 + 128 * 1888
    SCO = 12 + 548 + 128 * 584

    def __init__(self):
        self.t = self.s = None
        self.last_v, self.last_change = None, 0

    def open(self):
        t = SharedMem("$rFactor2SMMP_Telemetry$", self.TEL)
        s = SharedMem("$rFactor2SMMP_Scoring$", self.SCO)
        if t.open() and s.open():
            self.t, self.s, self.last_change = t, s, time.time()
            return True
        t.close(); s.close()
        return False

    def close(self):
        for m in (self.t, self.s):
            if m:
                m.close()
        self.t = self.s = None

    def read(self):
        t, s = self.t.read(), self.s.read()
        ver = u32(t, 0)
        if ver != self.last_v:
            self.last_v, self.last_change = ver, time.time()
        nsc = i32(s, 12 + 104)
        pid, ps = None, None
        for i in range(max(0, min(nsc, 128))):
            o = 12 + 548 + i * self.VEH_S
            if u8(s, o + 196):          # mIsPlayer
                pid, ps = i32(s, o), o
                break
        ntel = i32(t, 12)
        vo = None
        for i in range(max(0, min(ntel, 128))):
            o = 16 + i * self.VEH_T
            if pid is None or i32(t, o) == pid:
                vo = o
                break
        return lmu_parse(t, vo, s, 12, ps)

    def alive(self):
        return time.time() - self.last_change < 4


def pos_or_none(v):
    return v if v and v > 0 else None


# ---------------------------------------------------------------- Automobilista 2 (format PC2)
class AMS2:
    SIZE = 19400

    def __init__(self):
        self.m = None
        self.last_seq, self.last_change = None, 0

    def open(self):
        m = SharedMem("$pcars2$", self.SIZE)
        if m.open():
            self.m, self.last_change = m, time.time()
            return True
        return False

    def close(self):
        if self.m:
            self.m.close()
        self.m = None

    def read(self):
        b = self.m.read()
        seq = u32(b, 7320)
        if seq != self.last_seq:
            self.last_seq, self.last_change = seq, time.time()
        d = blank()
        d["game"] = "Automobilista 2"
        d["car"] = cstr(b, 6444, 64)
        d["carClass"] = cstr(b, 6508, 64)
        d["track"] = (cstr(b, 6576, 64) + " " + cstr(b, 6640, 64)).strip()
        tl = f32(b, 6704)
        d["trackLen"] = tl if 100 < tl < 100000 else None
        vi = i32(b, 20)
        if 0 <= vi < 64:
            po = 28 + vi * 100          # ParticipantInfo (100 o) : lapDist 80, position 84, tours faits 88, tour en cours 92
            d["pos"], d["lap"] = u32(b, po + 84), u32(b, po + 92)
            ld = f32(b, po + 80)
            if d["trackLen"] and 0 <= ld <= d["trackLen"] * 1.01:
                d["lapPct"] = min(1.0, ld / d["trackLen"])
        d["best"], d["last"], d["cur"] = (pos_or_none(f32(b, 6716)), pos_or_none(f32(b, 6720)),
                                          pos_or_none(f32(b, 6724)))
        flags = u32(b, 6816)
        d["lights"] = bool(flags & 1)
        d["limiter"] = bool(flags & 8)
        d["oil"], d["water"] = f32(b, 6820), f32(b, 6828)
        cap = f32(b, 6844)
        d["fuelCap"], d["fuel"] = cap, f32(b, 6840) * cap
        d["speed"] = f32(b, 6848) * 3.6
        d["rpm"], d["maxRpm"] = f32(b, 6852), f32(b, 6856)
        d["brake"], d["throttle"], d["clutch"] = f32(b, 6860), f32(b, 6864), f32(b, 6868)
        d["steer"] = f32(b, 6872)
        d["gear"] = i32(b, 6876)
        d["absActive"] = bool(u8(b, 6888))
        d["tyreT"] = f32n(b, 7072, 4)
        d["tyreWear"] = f32n(b, 7136, 4)
        d["brakeT"] = f32n(b, 7184, 4)
        d["tyreP"] = [x / 100.0 for x in f32n(b, 7372, 4)]    # kPa -> bar
        bb = f32(b, 19380)
        d["bb"] = (1 - bb) * 100 if 0 < bb < 1 else None
        d["paused"] = u32(b, 8) != 2                             # GAME_INGAME_PLAYING
        d["lapInvalid"] = bool(b[6712])                          # mLapInvalidated
        d["sesRaw"] = i32(b, 12)                                 # 1 essais, 2 test, 3 qualif, 4 tour de formation, 5 course, 6 contre-la-montre
        nl = u32(b, 6572)                                        # mLapsInEvent
        if 0 < nl < 1000:
            d["lapsTotal"] = nl
        n = max(0, min(i32(b, 24), 64))
        board = []
        for k in range(n):
            po = 28 + k * 100
            if not u8(b, po):
                continue
            board.append({"p": u32(b, po + 84), "n": cstr(b, po + 1, 64), "l": u32(b, po + 88), "me": k == vi,
                          "ld": round(f32(b, po + 80), 1), "x": round(f32(b, po + 68), 1), "z": round(f32(b, po + 76), 1)})
        board.sort(key=lambda r: r["p"] or 999)
        d["board"], d["numCars"] = board, len(board)
        return d

    def alive(self):
        return time.time() - self.last_change < 4


# ---------------------------------------------------------------- RaceRoom ($R3E v3.6)
R3E_DATA = {"dir": None, "cars": None, "classes": {}}      # dir = dossier du jeu (donne par le serveur via Steam)


def r3e_names():
    """r3e-data.json du jeu : id du modele -> vrai nom ("BMW M4 GT3"), id de classe -> nom ("GTR 3")."""
    if R3E_DATA["cars"] is None:
        R3E_DATA["cars"] = {}
        import json as _j, os as _o
        dirs = [R3E_DATA["dir"]] if R3E_DATA["dir"] else []
        dirs += [r"C:\Program Files (x86)\Steam\steamapps\common\raceroom racing experience", r"C:\Program Files\Steam\steamapps\common\raceroom racing experience"]
        for d in dirs:
            f = _o.path.join(d, "Game", "GameData", "General", "r3e-data.json")
            if _o.path.isfile(f):
                try:
                    with open(f, encoding="utf-8-sig") as fh:
                        j = _j.load(fh)
                    R3E_DATA["cars"] = {int(k): v.get("Name") for k, v in (j.get("cars") or {}).items() if isinstance(v, dict) and v.get("Name")}
                    R3E_DATA["classes"] = {int(k): v.get("Name") for k, v in (j.get("classes") or {}).items() if isinstance(v, dict) and v.get("Name")}
                except Exception as e:
                    print("  ! RaceRoom : r3e-data.json illisible :", e)
                break
    return R3E_DATA["cars"], R3E_DATA["classes"]


class R3E:
    SIZE = 44024

    def __init__(self):
        self.m = None
        self.last_t, self.last_change = None, 0

    def open(self):
        m = SharedMem("$R3E", self.SIZE)
        if m.open():
            self.m, self.last_change = m, time.time()
            return True
        return False

    def close(self):
        if self.m:
            self.m.close()
        self.m = None

    def read(self):
        b = self.m.read()
        ticks = f64(b, 44)
        if ticks != self.last_t:
            self.last_t, self.last_change = ticks, time.time()
        d = blank()
        d["game"] = "RaceRoom"
        cars, classes = r3e_names()                       # R3E ne donne que des ID : vrais noms lus dans r3e-data.json du jeu
        d["carId"] = i32(b, 1268)
        d["car"] = cars.get(d["carId"]) or ("model_%d" % d["carId"] if d["carId"] >= 0 else "")    # -1 = menus du jeu
        d["carName"] = d["car"]
        if d["car"] != getattr(self, "car_prev", None):    # nouvelle voiture : on repart de zero pour le rapport FFB
            self.ffb_r = []
        self.car_prev = d["car"]
        d["carClass"] = classes.get(i32(b, 1264)) or "class_%d" % i32(b, 1264)
        d["paused"] = bool(i32(b, 20) or i32(b, 24))
        d["pos"], d["lap"] = i32(b, 988), i32(b, 1028)
        lv, cw = i32(b, 1032), i32(b, 1000)               # current_lap_valid (0 = « lap will not count »), cut_track_warnings
        d["lapInvalid"] = lv == 0 if lv in (0, 1) else None
        d["cutWarn"] = cw if 0 <= cw < 1000 else None
        d["best"], d["last"], d["cur"] = (pos_or_none(f32(b, 1068)), pos_or_none(f32(b, 1084)),
                                          pos_or_none(f32(b, 1100)))
        dl = f32(b, 1132)
        d["delta"] = dl if -1000 < dl < 1000 and dl != -1 else None
        stl = f32(b, 820)
        d["sessionLeft"] = stl if stl > 0 else None
        d["speed"] = f32(b, 1392) * 3.6
        k = 60 / (2 * math.pi)
        d["rpm"], d["maxRpm"], d["shiftRpm"] = f32(b, 1396) * k, f32(b, 1400) * k, f32(b, 1404) * k
        d["gear"] = i32(b, 1408)
        d["fuel"], d["fuelCap"] = f32(b, 1456), f32(b, 1460)
        fpl = f32(b, 1464)
        d["fuelPerLap"] = fpl if fpl > 0 else 0.0
        d["water"], d["oil"] = f32(b, 1480), f32(b, 1484)
        tb = f32(b, 1496)
        d["turbo"] = tb if tb > 0 else None
        d["throttle"], d["brake"], d["clutch"] = f32(b, 1500), f32(b, 1508), f32(b, 1516)
        d["absActive"], d["tcActive"] = i32(b, 1536) == 5, i32(b, 1540) == 5
        d["limiter"] = i32(b, 1572) == 1
        bb = f32(b, 1596)
        d["bb"] = (1 - bb) * 100 if 0 < bb < 1 else None
        d["abs"] = i32(b, 1616) if i32(b, 1616) >= 0 else None
        d["lights"] = i32(b, 1620) > 0
        d["tyreWear"] = f32n(b, 1680, 4)
        d["tyreP"] = [x / 100.0 for x in f32n(b, 1712, 4)]
        d["tyreT"] = [f32(b, 1744 + w * 24 + 4) for w in range(4)]       # centre
        d["brakeT"] = [f32(b, 1856 + w * 16) for w in range(4)]
        tc, mp = i32(b, 1936), i32(b, 1940)
        d["tc"] = tc if tc >= 0 else None
        d["map"] = mp if mp >= 0 else None
        fl = lambda o: i32(b, o) == 1                      # r3e_flags : 1 = actif, 0 / -1 = non
        d["flagYellow"], d["sectorFlags"] = fl(932), [fl(948 + 4 * k) for k in range(3)]
        d["flagBlue"], d["flagBlack"], d["flagChecker"], d["flagWhite"] = fl(964), fl(968), fl(976), fl(980)
        d["dmgEngine"], d["dmgTrans"], d["dmgAero"], d["dmgSusp"] = [        # r3e_car_damage : 1.0 = intact, -1 = N/A -> % de degats
            round((1 - x) * 100) if 0 <= x <= 1.01 else None for x in f32n(b, 1984, 4)]
        nl = i32(b, 812)                                   # nombre de tours de la course (-1 = course au temps)
        if nl > 0:
            d["lapsTotal"], d["lapsDone"] = nl, i32(b, 1028)
        sfp = f64(b, 328)                                  # force colonne : gardee pour l'analyse (graphe), plus affichee en direct
        if -5 < sfp < 5:
            d["ffb"] = sfp
        try:                                               # circuit, position, classement (offsets r3e.h v3.x, taille 44024)
            d["track"] = (cstr(b, 600, 64) + " " + cstr(b, 664, 64)).strip()
            tl = f32(b, 736)
            d["trackLen"] = tl if 100 < tl < 100000 else None
            lp = f32(b, 1044)
            d["lapPct"] = lp if 0 <= lp <= 1.01 else None
            px, _py, pz = f64n(b, 56, 3)
            if (px or pz) and abs(px) < 1e6 and abs(pz) < 1e6:
                d["posX"], d["posZ"] = round(px, 2), round(pz, 2)
            vx, _vy, vz = f64n(b, 80, 3)                   # vitesse monde (m/s) : cap pour le radar, des que la voiture roule (sinon le radar le deduit)
            if 4 < vx * vx + vz * vz < 1e6:
                d["heading"] = math.atan2(vx, vz)
            d["session"] = {0: "Practice", 1: "Qualifying", 2: "Race", 3: "Warmup"}.get(i32(b, 780), "")
            me_slot, n = i32(b, 1288), max(0, min(i32(b, 2008), 128))
            board = []
            for k in range(n):
                o = 2012 + k * 328
                pl = i32(b, o + 132)
                if pl <= 0:
                    continue
                x, _y, z = f32n(b, o + 148, 3)
                bst = f32(b, o + 208)
                board.append({"p": pl, "n": cstr(b, o, 64), "c": "class_%d" % i32(b, o + 68), "l": i32(b, o + 164),
                              "i": round(f32(b, o + 212), 3) if f32(b, o + 212) > 0 else None, "il": 0,
                              "b": bst if bst > 0 else None, "pit": i32(b, o + 224) > 0, "me": i32(b, o + 92) == me_slot,
                              "ld": round(f32(b, o + 140), 1), "x": round(x, 1), "z": round(z, 1)})
            board.sort(key=lambda r: r["p"])
            g = 0.0
            for k, r in enumerate(board):                  # ecart au leader = somme des intervalles (meme tour)
                lead = board[0]["l"]
                r["gl"] = max(0, lead - r["l"]) if k else 0
                if k:
                    g = g + (r["i"] or 0)
                r["g"] = round(g, 3) if k and not r["gl"] else None
            d["board"], d["numCars"] = board, len(board)
        except (struct.error, IndexError):
            pass
        return d

    def alive(self):
        return time.time() - self.last_change < 4


# ---------------------------------------------------------------- DEMO (test sans jeu)
class Demo:
    """Simule un tour pour regler les dashs sans jeu. Voiture forcee via set_car()."""

    def __init__(self, car="Ferrari 296 LMGT3", game="Le Mans Ultimate", max_rpm=7800):
        self.car, self.game, self.max_rpm = car, game, max_rpm
        self.t0 = time.time()
        self.best = None

    def set_car(self, car, game, max_rpm):
        self.car, self.game, self.max_rpm = car, game, max_rpm

    def open(self):
        return True

    def close(self):
        pass

    def alive(self):
        return True

    def read(self):
        t = time.time() - self.t0
        lap_t = t % 90.0
        d = blank()
        d["game"], d["car"] = self.game, self.car
        d["track"] = "Circuit démo"
        d["lapPct"] = lap_t / 90.0
        d["steer"] = 0.6 * math.sin(lap_t / 4.0) * (1 - min(1.0, (t % 24.0) / 20.0) * 0.5)
        cyc = (t % 6.0) / 6.0
        gear = 1 + int((t % 24.0) / 4.0)
        frac = min(1.0, cyc * 1.15)
        d["gear"] = gear if (t % 24.0) < 22 else 2
        d["maxRpm"] = self.max_rpm
        d["rpm"] = self.max_rpm * (0.55 + 0.45 * frac)
        d["speed"] = (60 + gear * 30 * (0.6 + 0.4 * frac)) * (1 + 0.03 * math.sin(int(t // 90) * 1.7 + lap_t / 13))
        d["throttle"] = 1.0 if (t % 24.0) < 20 else 0.0
        d["brake"] = 0.0 if (t % 24.0) < 20 else 0.9
        d["fuel"], d["fuelCap"], d["fuelPerLap"] = max(5, 80 - t * 0.04), 100, 3.1
        d["tc"], d["abs"], d["map"], d["bb"] = 3, 2, 1, 52.4
        d["water"], d["oil"], d["turbo"] = 88 + 4 * math.sin(t / 9), 105, 1.4
        d["tyreT"] = [82 + 6 * math.sin(t / 5 + i) for i in range(4)]
        d["tyreP"] = [1.72 + 0.05 * math.sin(t / 7 + i) for i in range(4)]
        d["brakeT"] = [420 + 150 * math.sin(t / 3 + i) for i in range(4)]
        d["tyreWear"] = [0.95 - i * 0.01 for i in range(4)]
        d["lap"], d["pos"] = int(t // 90) + 1, 4
        d["cur"], d["last"], d["best"] = lap_t, 89.412, 88.903
        d["delta"] = 0.6 * math.sin(t / 11)
        d["sessionLeft"] = max(0, 3600 - t)
        d["limiter"] = False
        d["tcActive"] = frac > 0.9 and gear < 3
        d["lights"] = True
        names = ["M. Rossi", "L. Hamilton", "K. Estre", "TOI", "A. Fuoco", "S. Bourdais", "N. Lapierre", "E. Bamber", "R. Rast",
                 "T. Vautier", "J. Gounon", "M. Martin", "D. Vanthoor", "C. Ledogar", "F. Habsburg", "P. Pilet"]
        cls = ["Hypercar", "Hypercar", "Hypercar", "LMGT3", "LMGT3", "LMP2", "LMP2", "LMGT3", "LMGT3", "LMGT3", "LMP2", "LMGT3", "LMGT3", "LMGT3", "LMGT3", "LMGT3"]
        d["board"] = [{"p": k + 1, "n": n, "c": cls[k], "l": d["lap"] - (k > 12), "g": round(k * 3.7 + (t % 3), 1) if k <= 12 else None,
                       "gl": 1 if k > 12 else 0, "i": 3.7, "il": 0, "last": 88.9 + k * 0.31, "pit": k == 9, "me": n == "TOI"} for k, n in enumerate(names)]
        d["trackLen"] = 5000.0

        def demo_xy(f):                          # circuit de demo : ovale deforme
            a = f * 2 * math.pi
            return 900 * math.cos(a) + 220 * math.cos(3 * a), 520 * math.sin(a) + 160 * math.sin(2 * a)
        d["posX"], d["posZ"] = demo_xy(d["lapPct"])
        for k, r in enumerate(d["board"]):
            f = (d["lapPct"] + (0.045 * (3 - k) if k != 4 else -0.0012 - 0.0008 * math.sin(t / 3))) % 1.0   # P5 dans tes roues (radar)
            r["ld"] = round(f * 5000, 1)
            r["x"], r["z"] = [round(v, 1) for v in demo_xy(f)]
            if k == 4:
                r["x"] += 3.2
        d["numCars"], d["lapsDone"], d["session"], d["airT"], d["roadT"] = len(names), d["lap"] - 1, "Race", 21, 29
        d["sessionLeft"] = max(0, 3600 - t)
        return d


# ---------------------------------------------------------------- type de seance (tous les jeux) -> sessionType + sessionName
SES_NAMES = {"practice": "Essais libres", "qualify": "Qualifications", "race": "Course", "warmup": "Warm-up", "hotlap": "Hotlap",
             "timeattack": "Contre-la-montre", "trackday": "Trackday", "stage": "Spéciale", "drift": "Drift", "drag": "Drag",
             "test": "Test", "formation": "Tour de formation", "hotstint": "Relais chrono", "superpole": "Superpole", "free": "Roulage libre"}
_SES_TXT = {"practice": "practice", "qualifying": "qualify", "race": "race", "warmup": "warmup", "test": "test"}
RALLY_GAMES = ("AC Rally", "EA WRC", "DiRT Rally", "DiRT Rally 2.0")


def norm_session(d):
    """Unifie le type de seance : essais / qualif / course / hotlap / contre-la-montre / trackday / speciale..."""
    g, raw, n = d.get("game") or "", d.get("sesRaw"), d.get("numCars") or (len(d["board"]) if d.get("board") else 0)
    t = ""
    if g in RALLY_GAMES or (g == "ACC / AC Rally" and not d.get("board") and d.get("trackLen") and (d.get("trackLen") or 0) > 3000 and raw in (None, 0, -1)):
        t = "stage"
    elif g == "BeamNG.drive":
        t = "free"
    elif g in ("Assetto Corsa", "ACC", "AC EVO", "ACC / AC Rally") and raw is not None:
        t = {0: "practice", 1: "qualify", 2: "race", 3: "hotlap", 4: "timeattack", 5: "drift", 6: "drag", 7: "hotstint", 8: "superpole"}.get(raw, "")
        if t == "practice" and g == "Assetto Corsa" and n > 1 and not d.get("sessionLeft"):
            t = "trackday"                                   # AC : roulage avec trafic IA, sans chrono de seance
    elif g == "Automobilista 2" and raw is not None:
        t = {1: "practice", 2: "test", 3: "qualify", 4: "formation", 5: "race", 6: "timeattack"}.get(raw, "")
    elif isinstance(d.get("session"), str) and d.get("session"):
        t = _SES_TXT.get(d["session"].lower(), "")
    if t == "practice" and n == 1 and g in ("RaceRoom", "Le Mans Ultimate", "Automobilista 2"):
        t = "hotlap" if not d.get("sessionLeft") else "practice"
    d["sessionType"] = t
    d["sessionName"] = SES_NAMES.get(t, "")
    return d


class Spotter:
    """« Voiture a gauche / a droite / trois de front » calcule avec les positions des voitures (comme le radar).
    Sert pour tous les jeux qui donnent les x / z des concurrents (RaceRoom, LMU, AMS2, AC/ACC...)."""

    def __init__(self):
        self.h, self.px, self.pz, self.cand, self.n, self.cur, self.clear_t = None, None, None, "", 0, "", 0.0
        self.prev, self.t, self.danger_t = {}, 0.0, 0.0       # distances precedentes par voiture -> collision
        self.aprev, self.anew, self.at, self.near, self.near_t = {}, {}, 0.0, "", 0.0   # voitures en approche
        self.warned, self.close_t, self.pass_t, self.near_id, self.pass_id, self.pass_side = {}, {}, {}, 0, 0, ""

    def approach(self, d, rows, mx, mz, h, now):
        """Par voiture (pas a chaque fois qu'elle rentre dans le radar) :
        - « en approche a gauche / a droite » : UNE fois par voiture qui remonte vite (5-35 m derriere, a cote dans < 3 s) ;
          rearme seulement quand elle est repartie loin (> 60 m) depuis 8 s.
        - « depassement a gauche / a droite » : une voiture qui etait a cote passe devant.
        Evenements numerotes (spotNearId / spotPassId) : l'ingenieur parle une fois par evenement."""
        cs, sn = math.cos(h), math.sin(h)
        dt = now - self.at
        for r in rows:
            if r.get("me") or r.get("x") is None or r.get("pit"):
                continue
            dx, dz = r["x"] - mx, r["z"] - mz
            fwd, lat = dx * sn + dz * cs, dx * cs - dz * sn
            key = r.get("n") or r.get("p") or id(r)
            self.anew[key] = (fwd, lat)
            if abs(fwd) < 60 and abs(lat) < 15:
                self.close_t[key] = now
            pv = self.aprev.get(key)
            if pv is None or not 0 < dt < 0.5:
                continue
            pf, pl = pv
            side = "left" if lat < -0.9 else "right" if lat > 0.9 else ""
            # depassement : il etait a cote, il passe devant
            if -5.2 < pf <= 5.2 and fwd > 5.2 and 1.0 < abs(lat) < 6.5 and now - self.pass_t.get(key, 0) > 8:
                self.pass_t[key] = now
                self.warned[key] = now
                self.pass_id += 1
                self.pass_side = "left" if lat < 0 else "right"
                continue
            # approche (une fois par voiture)
            if not (-35 < fwd < -4.5) or abs(lat) > 6 or not side or key in self.warned:
                continue
            close = (fwd - pf) / dt                          # m/s (>0 : il remonte sur moi)
            if close >= 2 and -fwd / close <= 3.2:
                self.warned[key] = now
                self.near_id += 1
                self.near = side
        for key in [k for k, t in self.warned.items() if now - self.close_t.get(k, 0) > 8]:   # repartie loin : rearmee
            self.warned.pop(key, None)
        d["spotNear"], d["spotNearId"] = self.near, self.near_id
        d["spotPass"], d["spotPassId"] = self.pass_side, self.pass_id

    def update(self, d):
        rows, mx, mz = d.get("board") or [], d.get("posX"), d.get("posZ")
        if d.get("spot"):                                  # le jeu le donne deja (l'approche reste calculee ici)
            me = next((r for r in rows if r.get("me")), None)
            if mx is None and me:
                mx, mz = me.get("x"), me.get("z")
            h = d.get("heading", self.h)
            if mx is not None and mz is not None and h is not None and rows and (d.get("speed") or 0) > 15:
                now = time.time()
                self.anew = {}
                self.approach(d, rows, mx, mz, h, now)
                self.aprev, self.at = self.anew, now
            return d
        me = next((r for r in rows if r.get("me")), None)
        if mx is None and me:
            mx, mz = me.get("x"), me.get("z")
        if mx is None or mz is None or not rows or (d.get("speed") or 0) < 15 or d.get("inPit"):
            self.cur = ""
            d["spot"] = ""
            return d
        h = d.get("heading")
        if h is None:
            if self.px is not None and (mx - self.px) ** 2 + (mz - self.pz) ** 2 > 0.25:
                self.h = math.atan2(mx - self.px, mz - self.pz)
                self.px, self.pz = mx, mz
            elif self.px is None:
                self.px, self.pz = mx, mz
            h = self.h
        if h is None:
            d["spot"] = self.cur
            return d
        cs, sn = math.cos(h), math.sin(h)
        left = right = False
        now = time.time()
        dt, self.t = now - self.t, now
        prev, self.prev, danger = self.prev, {}, False
        for r in rows:
            if r.get("me") or r.get("x") is None or r.get("pit"):
                continue
            dx, dz = r["x"] - mx, r["z"] - mz
            fwd, lat = dx * sn + dz * cs, dx * cs - dz * sn
            key = r.get("n") or r.get("p") or id(r)
            self.prev[key] = (fwd, lat)
            if key in prev and 0 < dt < 0.5 and abs(fwd) < 6 and abs(lat) < 3.2:
                pf, pl = prev[key]
                close_lat = (abs(pl) - abs(lat)) / dt          # m/s : il se rapproche sur le cote
                close_fwd = (abs(pf) - abs(fwd)) / dt          # m/s : il arrive par l'avant / l'arriere
                if (abs(fwd) < 4.6 and abs(lat) < 2.3 and close_lat > 1.5) or \
                        (abs(lat) < 1.9 and abs(fwd) < 6 and close_fwd > 6) or (abs(fwd) < 4.2 and abs(lat) < 1.9):
                    danger = True
            if abs(fwd) < 5.2 and 1.2 < abs(lat) < 6.5:          # roues dans roues, a cote
                if lat < 0:
                    left = True
                else:
                    right = True
        self.anew = {}
        self.approach(d, rows, mx, mz, h, now)
        self.aprev, self.at = self.anew, now
        if danger:
            self.danger_t = now
        d["spotDanger"] = now - self.danger_t < 0.8          # garde l'alerte un instant
        new = "both" if left and right else "left" if left else "right" if right else ""
        if new == self.cand:
            self.n += 1
        else:
            self.cand, self.n = new, 1
        if new and self.n >= 2:                             # 2 trames d'affilee : pas de fausse alerte
            self.cur, self.clear_t = new, now
        elif not new and self.cur and now - self.clear_t > 1.2:   # degage depuis 1,2 s (pas de clignotement)
            self.cur = ""
        elif new:
            self.clear_t = now
        d["spot"] = self.cur
        return d


SPOT = Spotter()


# ---------------------------------------------------------------- jeux en UDP (EA WRC, DiRT Rally 1/2, BeamNG)
import json as _json
import os as _os
import socket as _socket


class UdpGame:
    """Base : un port UDP ecoute en permanence (bind une seule fois), jeu 'present' tant que des paquets arrivent."""
    PORT, LABEL = 0, ""

    def __init__(self):
        self.sock, self.bind_err, self.last_pkt, self.pkt = None, 0.0, 0.0, None

    def _bind(self):
        if self.sock or time.time() - self.bind_err < 30:
            return self.sock is not None
        try:
            s = _socket.socket(_socket.AF_INET, _socket.SOCK_DGRAM)
            s.setsockopt(_socket.SOL_SOCKET, _socket.SO_REUSEADDR, 1)
            s.bind(("0.0.0.0", self.PORT))
            s.setblocking(False)
            self.sock = s
        except OSError as e:
            self.bind_err = time.time()
            print("  ! UDP %d (%s) deja pris : %s" % (self.PORT, self.LABEL, e))
        return self.sock is not None

    def _drain(self):
        got = None
        while True:
            try:
                b, _ = self.sock.recvfrom(4096)
            except (BlockingIOError, OSError):
                break
            if self.accept(b):
                got = b
        if got is not None:
            self.pkt, self.last_pkt = got, time.time()

    def accept(self, b):
        return True

    def open(self):
        if not self._bind():
            return False
        self._drain()
        return time.time() - self.last_pkt < 2

    def close(self):
        pass                                     # le port reste ecoute (detection du prochain lancement)

    def alive(self):
        if self.sock:
            self._drain()
        return time.time() - self.last_pkt < 4


def _glatlon(ax, ay, az, left, fwd):
    """Acceleration monde (m/s2) -> G lateral / longitudinal dans le repere voiture."""
    g = 9.81
    lat = -(ax * left[0] + ay * left[1] + az * left[2]) / g
    lon = (ax * fwd[0] + ay * fwd[1] + az * fwd[2]) / g
    return round(lat, 3), round(lon, 3)


# EA WRC : structure perso "rsim" (fichier udp/rsim.json cree par RSIM dans Documents\My Games\WRC\telemetry)
WRC_CHANNELS = [
    ("packet_uid", "Q"), ("game_total_time", "f"), ("stage_current_time", "f"), ("vehicle_gear_index", "B"),
    ("vehicle_gear_index_neutral", "B"), ("vehicle_gear_index_reverse", "B"), ("vehicle_gear_maximum", "B"),
    ("vehicle_speed", "f"), ("vehicle_position_x", "f"), ("vehicle_position_y", "f"), ("vehicle_position_z", "f"),
    ("vehicle_acceleration_x", "f"), ("vehicle_acceleration_y", "f"), ("vehicle_acceleration_z", "f"),
    ("vehicle_left_direction_x", "f"), ("vehicle_left_direction_y", "f"), ("vehicle_left_direction_z", "f"),
    ("vehicle_forward_direction_x", "f"), ("vehicle_forward_direction_y", "f"), ("vehicle_forward_direction_z", "f"),
    ("vehicle_brake_temperature_bl", "f"), ("vehicle_brake_temperature_br", "f"), ("vehicle_brake_temperature_fl", "f"),
    ("vehicle_brake_temperature_fr", "f"), ("vehicle_engine_rpm_max", "f"), ("vehicle_engine_rpm_idle", "f"),
    ("vehicle_engine_rpm_current", "f"), ("vehicle_throttle", "f"), ("vehicle_brake", "f"), ("vehicle_clutch", "f"),
    ("vehicle_steering", "f"), ("vehicle_handbrake", "f"), ("shiftlights_fraction", "f"), ("shiftlights_rpm_end", "f"),
    ("stage_current_distance", "d"), ("stage_length", "d"), ("stage_progress", "f"), ("stage_previous_split_time", "f"),
    ("stage_result_time", "f"), ("stage_result_status", "B"), ("vehicle_tyre_state_bl", "B"), ("vehicle_tyre_state_br", "B"),
    ("vehicle_tyre_state_fl", "B"), ("vehicle_tyre_state_fr", "B"), ("game_mode", "B"), ("vehicle_id", "H"),
    ("vehicle_class_id", "H"), ("location_id", "H"), ("route_id", "H"),
]
WRC_FMT = "<" + "".join(t for _, t in WRC_CHANNELS)
WRC_SIZE = struct.calcsize(WRC_FMT)
WRC_PORT = 20790


def wrc_dir():
    return _os.path.join(_os.path.expanduser("~"), "Documents", "My Games", "WRC", "telemetry")


def wrc_setup():
    """Cree udp/rsim.json et l'active dans config.json (port 20790), sans toucher aux autres sorties (SimHub...).
    Retourne un texte d'etat. A faire jeu ferme (le jeu lit config.json au demarrage)."""
    base = wrc_dir()
    cfg_p = _os.path.join(base, "config.json")
    if not _os.path.isfile(cfg_p):
        return "EA WRC : dossier telemetry introuvable (lance le jeu une fois)"
    _os.makedirs(_os.path.join(base, "udp"), exist_ok=True)
    st = {"versions": {"schema": 1, "data": 3}, "id": "rsim", "header": {"channels": []},
          "packets": [{"id": "session_update", "channels": [c for c, _ in WRC_CHANNELS]}]}
    with open(_os.path.join(base, "udp", "rsim.json"), "w", encoding="utf-8", newline="\r\n") as f:
        _json.dump(st, f, indent="\t")
    with open(cfg_p, "r", encoding="utf-8-sig") as f:
        cfg = _json.load(f)
    pk = cfg.setdefault("udp", {}).setdefault("packets", [])
    pk[:] = [p for p in pk if p.get("structure") != "rsim"]
    pk.append({"structure": "rsim", "packet": "session_update", "ip": "127.0.0.1", "port": WRC_PORT, "frequencyHz": 60, "bEnabled": True})
    with open(cfg_p, "w", encoding="utf-8", newline="\r\n") as f:
        _json.dump(cfg, f, indent="\t")
    return "EA WRC : telemetrie RSIM activee (port %d)" % WRC_PORT


_WRC_IDS = {}


def wrc_ids():
    if not _WRC_IDS:
        try:
            raw = open(_os.path.join(wrc_dir(), "readme", "ids.json"), "rb").read()
            txt = raw.decode("utf-16") if raw[:2] in (b"\xff\xfe", b"\xfe\xff") else raw.decode("utf-8-sig")
            j = _json.loads(txt)
            for k in ("vehicles", "vehicle_classes", "locations", "routes"):
                _WRC_IDS[k] = {e["id"]: e.get("name", "") for e in j.get(k, [])}
        except Exception:
            _WRC_IDS["x"] = {}
    return _WRC_IDS


class EAWRC(UdpGame):
    PORT, LABEL = WRC_PORT, "EA WRC"

    def __init__(self):
        super().__init__()
        try:
            if IS_WIN and _os.path.isfile(_os.path.join(wrc_dir(), "config.json")) and not _os.path.isfile(_os.path.join(wrc_dir(), "udp", "rsim.json")):
                print("  > " + wrc_setup())
        except Exception as e:
            print("  ! EA WRC config :", e)

    def accept(self, b):
        return len(b) >= WRC_SIZE

    def read(self):
        v = dict(zip([c for c, _ in WRC_CHANNELS], struct.unpack_from(WRC_FMT, self.pkt, 0)))
        ids, d = wrc_ids(), blank()
        d["game"] = "EA WRC"
        d["car"] = ids.get("vehicles", {}).get(v["vehicle_id"], "") or "Voiture %d" % v["vehicle_id"]
        d["carClass"] = ids.get("vehicle_classes", {}).get(v["vehicle_class_id"], "")
        loc, rte = ids.get("locations", {}).get(v["location_id"], ""), ids.get("routes", {}).get(v["route_id"], "")
        d["track"] = (loc.title() + " · " + rte).strip(" ·") if (loc or rte) else ""
        g = v["vehicle_gear_index"]
        d["gear"] = -1 if g == v["vehicle_gear_index_reverse"] else 0 if g == v["vehicle_gear_index_neutral"] else g
        d["speed"] = v["vehicle_speed"] * 3.6
        d["rpm"], d["maxRpm"] = v["vehicle_engine_rpm_current"], v["vehicle_engine_rpm_max"]
        d["shiftRpm"] = v["shiftlights_rpm_end"] or v["vehicle_engine_rpm_max"] * 0.95
        d["throttle"], d["brake"], d["clutch"] = v["vehicle_throttle"], v["vehicle_brake"], v["vehicle_clutch"]
        d["steer"] = v["vehicle_steering"]
        d["handbrake"] = v["vehicle_handbrake"]
        d["brakeT"] = [v["vehicle_brake_temperature_fl"], v["vehicle_brake_temperature_fr"], v["vehicle_brake_temperature_bl"], v["vehicle_brake_temperature_br"]]
        d["puncture"] = [v["vehicle_tyre_state_fl"] > 0, v["vehicle_tyre_state_fr"] > 0, v["vehicle_tyre_state_bl"] > 0, v["vehicle_tyre_state_br"] > 0]
        d["cur"] = v["stage_current_time"] or None
        if v["stage_result_status"] and v["stage_result_time"] > 0:
            d["last"] = v["stage_result_time"]
        d["split"] = v["stage_previous_split_time"] or None
        d["trackLen"] = v["stage_length"] or None
        d["dist"] = v["stage_current_distance"]
        d["lapPct"] = max(0.0, min(1.0, v["stage_progress"])) if v["stage_length"] else None
        d["posX"], d["posZ"] = v["vehicle_position_x"], v["vehicle_position_z"]
        fx, fz = v["vehicle_forward_direction_x"], v["vehicle_forward_direction_z"]
        d["heading"] = math.atan2(fx, fz)
        d["gLat"], d["gLon"] = _glatlon(v["vehicle_acceleration_x"], v["vehicle_acceleration_y"], v["vehicle_acceleration_z"],
                                        (v["vehicle_left_direction_x"], v["vehicle_left_direction_y"], v["vehicle_left_direction_z"]),
                                        (fx, v["vehicle_forward_direction_y"], fz))
        d["lap"] = 1
        d["engineOn"] = v["vehicle_engine_rpm_current"] > 50
        return d


class DirtRally(UdpGame):
    """DiRT Rally 1 / 2.0 : format Codemasters 'extradata=3' (66 floats).
    Le jeu envoie a RSIM sur le port 20787 (port reserve, regle tout seul dans le jeu) : aucune autre appli ne peut
    « voler » les paquets. RSIM les renvoie ensuite sur 20777 pour les autres applis (Pacenote Pal, SimHub...).
    L'ancien port 20777 reste ecoute aussi, au cas ou le jeu n'est pas encore regle."""
    PORT, LABEL = 20787, "DiRT Rally 2.0"
    FWD = ("127.0.0.1", 20777)

    def __init__(self):
        super().__init__()
        self.sock2, self.fwd = None, None

    def _bind(self):
        ok = super()._bind()
        if self.sock2 is None:
            try:
                s2 = _socket.socket(_socket.AF_INET, _socket.SOCK_DGRAM)
                s2.setsockopt(_socket.SOL_SOCKET, _socket.SO_REUSEADDR, 1)
                s2.bind(("0.0.0.0", 20777))
                s2.setblocking(False)
                self.sock2 = s2
            except OSError:
                self.sock2 = False
        return ok or bool(self.sock2)

    def _drain(self):
        got = None
        if self.sock:
            while True:
                try:
                    b, _ = self.sock.recvfrom(4096)
                except (BlockingIOError, OSError):
                    break
                try:                                   # relais pour les autres applis qui ecoutent 20777
                    if self.fwd is None:
                        self.fwd = _socket.socket(_socket.AF_INET, _socket.SOCK_DGRAM)
                    self.fwd.sendto(b, self.FWD)
                except OSError:
                    pass
                if self.accept(b):
                    got = b
        if got is not None and self.sock2:             # le jeu envoie bien sur le port reserve : 20777 est laisse aux autres applis
            try:
                self.sock2.close()
            except OSError:
                pass
            self.sock2 = False
        if self.sock2:
            while True:
                try:
                    b, _ = self.sock2.recvfrom(4096)
                except (BlockingIOError, OSError):
                    break
                if self.accept(b):
                    got = b
        if got is not None:
            self.pkt, self.last_pkt = got, time.time()

    def accept(self, b):
        return len(b) in (264, 268) or 256 <= len(b) <= 280

    def open(self):
        ok = super().open()
        if ok:
            pr = running_processes()
            self.LABEL = "DiRT Rally 2.0" if "dirtrally2.exe" in pr else "DiRT Rally" if "drt.exe" in pr else "DiRT Rally 2.0"
        return ok

    def read(self):
        f = struct.unpack_from("<64f", self.pkt, 0)
        d = blank()
        d["game"], d["car"] = self.LABEL, "Voiture"
        g = int(round(f[33]))
        d["gear"] = -1 if g >= 10 or g < 0 else g
        d["speed"] = f[7] * 3.6
        d["rpm"], d["maxRpm"] = f[37] * 10, f[63] * 10
        d["shiftRpm"] = d["maxRpm"] * 0.94
        d["throttle"], d["steer"], d["brake"], d["clutch"] = f[29], f[30], f[31], f[32]
        d["gLat"], d["gLon"] = round(f[34], 3), round(f[35], 3)
        d["cur"] = f[1] or None
        d["dist"] = f[2]
        d["trackLen"] = f[61] or None
        d["lapPct"] = max(0.0, min(1.0, f[2] / f[61])) if f[61] > 0 else None
        d["posX"], d["posZ"] = f[4], f[6]
        if f[7] > 2 and (f[8] or f[10]):
            d["heading"] = math.atan2(f[8], f[10])         # cap (vitesse monde) : curseur voiture du GPS
        if f[61] > 100:                                    # le jeu n'envoie pas de nom : speciale / circuit reconnus par leur longueur (GPS, trace, notes, delta)
            d["track"] = ("Circuit %d m" if int(round(f[60])) >= 2 else "Spéciale %d m") % round(f[61])
        d["brakeT"] = [f[53], f[54], f[51], f[52]]
        d["tyreP"] = [f[57] * 0.0689476, f[58] * 0.0689476, f[55] * 0.0689476, f[56] * 0.0689476] if f[55] > 0 else [None] * 4
        d["last"] = f[62] or None
        d["pos"] = int(f[39])
        d["lap"] = int(f[36]) + 1
        d["fuel"], d["fuelCap"] = f[45], f[46]
        d["engineOn"] = f[37] > 5
        return d


class BeamNG(UdpGame):
    """BeamNG.drive : OutGauge (Options > Autres > OutGauge, 127.0.0.1 port 4444) + MotionSim facultatif (port 4567)."""
    PORT, LABEL = 4444, "BeamNG.drive"

    def __init__(self):
        super().__init__()
        self.maxr, self.ms, self.ms_pkt = 0.0, None, None
        try:
            s = _socket.socket(_socket.AF_INET, _socket.SOCK_DGRAM)
            s.setsockopt(_socket.SOL_SOCKET, _socket.SO_REUSEADDR, 1)
            s.bind(("0.0.0.0", 4567))
            s.setblocking(False)
            self.ms = s
        except OSError:
            self.ms = None

    def accept(self, b):
        return len(b) >= 92

    def read(self):
        b = self.pkt
        t, car, flags, gear, plid, spd, rpm, turbo, eng_t, fuel, oil_p, oil_t, dl, sl, thr, brk, clu = struct.unpack_from("<I4sHBBfffffffIIfff", b, 0)
        if self.ms:
            while True:
                try:
                    m, _ = self.ms.recvfrom(1024)
                    if m[:4] == b"BNG1":
                        self.ms_pkt = m
                except (BlockingIOError, OSError):
                    break
        d = blank()
        d["game"] = "BeamNG.drive"
        d["car"] = car.split(b"\0")[0].decode("latin-1") or "Voiture"
        d["gear"] = -1 if gear == 0 else gear - 1
        d["speed"], d["rpm"] = spd * 3.6, rpm
        self.maxr = max(self.maxr * 0.99995, rpm, 1000.0)
        d["maxRpm"], d["shiftRpm"] = self.maxr, self.maxr * 0.93
        d["turbo"] = turbo if turbo > 0 else None
        d["water"], d["oil"] = eng_t, oil_t
        d["fuel"], d["fuelCap"] = fuel * 100, 100.0
        d["throttle"], d["brake"], d["clutch"] = thr, brk, clu
        on = dl & sl
        d["limiter"] = bool(on & 1)
        d["lights"] = bool(on & 2)
        d["tcActive"] = bool(on & 16)
        d["absActive"] = bool(on & 1024)
        d["blinkL"], d["blinkR"] = bool(on & 32), bool(on & 64)
        d["engineOn"] = rpm > 50
        if self.ms_pkt and len(self.ms_pkt) >= 4 + 4 * 21:
            v = struct.unpack_from("<21f", self.ms_pkt, 4)   # pos xyz, vel xyz, acc xyz, upvec xyz, roll/pitch/yaw, rates
            d["posX"], d["posZ"] = v[0], v[1]
            d["heading"] = v[14]
        return d


ADAPTERS = [LMUNative, AcFamily, LMU, AMS2, R3E, EAWRC, DirtRally, BeamNG]
