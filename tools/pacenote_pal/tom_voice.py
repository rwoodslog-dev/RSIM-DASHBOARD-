"""Genere la voix « Tom » (Piper fr_FR-tom-medium) pour Pacenote Pal : memes noms de fichiers que voices/French."""
import sys, os, re, json, wave, io
import numpy as np
sys.path.insert(0, "/home/claude/rsim-dashboard-")
from realnotes import FR
from piper import PiperVoice
from piper.config import SynthesisConfig

X = {
 "After": "après", "AfterCrossroad": "après le croisement", "AfterTheSign": "après le panneau", "AfterTheSigns": "après les panneaux",
 "AroundBale": "autour de la botte", "AroundBarrel": "autour du tonneau", "AroundPoles": "autour des poteaux", "AroundSign": "autour du panneau",
 "AroundSigns": "autour des panneaux", "AroundTyres": "autour des pneus", "Asphalt": "asphalte", "AtTheBale": "à la botte",
 "AtTheBarrel": "au tonneau", "AtTheCrossroad": "au croisement", "AtTheGate": "à la barrière", "AtThePoles": "aux poteaux",
 "AtTheRail": "au rail", "AtTheRoundabout": "au rond-point", "AtTheSign": "au panneau", "AtTheSigns": "aux panneaux", "AtTheTyres": "aux pneus",
 "Bale": "botte de paille", "Barrel": "tonneau", "BigCrest": "grosse crête", "BigDip": "gros creux", "Blind": "aveugle", "Bridge": "pont",
 "Bump": "bosse", "CautionInside": "attention intérieur", "CautionOutside": "attention extérieur", "Chicane": "chicane", "Cobbles": "pavés",
 "Concrete": "béton", "Crossroad": "croisement", "CutIn": "coupe dedans", "Ditch": "fossé", "Dont": "non", "Down": "descend", "Early": "tôt",
 "FlatCrest": "crête à fond", "FlatOut": "à fond", "Ford": "gué", "Gate": "barrière", "Gravel": "terre", "Handbrake": "frein à main",
 "Hidden": "caché", "Hole": "trou", "Holes": "trous", "Ice": "glace", "Immediate": "tout de suite", "LeftRight": "gauche droite",
 "RightLeft": "droite gauche", "Logs": "rondins", "LongStraight": "longue ligne droite", "VeryLongStraight": "très longue ligne droite",
 "Loose": "meuble", "LoseGravel": "graviers", "Minus": "moins", "Plus": "plus", "Mud": "boue", "NarrowsInside": "rétrécit intérieur",
 "NarrowsLeft": "rétrécit à gauche", "NarrowsRight": "rétrécit à droite", "OnCobbles": "sur pavés", "OnConcrete": "sur béton", "OnIce": "sur glace",
 "OnLooseGravel": "sur graviers", "OnPavement": "sur goudron", "OnSnow": "sur neige", "OnSnowAndIce": "sur neige et glace", "Outside": "extérieur",
 "Pavement": "goudron", "Poles": "poteaux", "Pothole1": "nid de poule", "Pothole2": "gros nid de poule", "Potholes1": "nids de poule",
 "Potholes2": "gros nids de poule", "Rock": "rocher", "Rocks": "rochers", "RocksInside": "rochers intérieur", "RocksOutside": "rochers extérieur",
 "Rough": "cassant", "Roundabout": "rond-point", "Ruts": "ornières", "Sign": "panneau", "Signs": "panneaux", "SmallCrest": "petite crête",
 "Snow": "neige", "SnowAndIce": "neige et glace", "SuddenLeft": "gauche soudain", "SuddenRight": "droite soudain", "Threes": "arbres",
 "ThreesInside": "arbres intérieur", "ThreesOutside": "arbres extérieur", "Tree": "arbre", "TreeInside": "arbre intérieur",
 "TreeOutside": "arbre extérieur", "ThroughWater": "dans l'eau", "Tunnel": "tunnel", "Tyres": "pneus", "UnderBridge": "sous le pont",
 "Up": "monte", "Water": "eau", "WaterSplash": "flaque", "Wet": "mouillé", "WidensInside": "s'élargit intérieur", "WidensLeft": "s'élargit à gauche",
 "WidensOutside": "s'élargit extérieur", "WidensRight": "s'élargit à droite", "Yes": "oui", "Finish": "arrivée", "Inside": "intérieur",
 "Crest": "crête", "OverJumpSmall": "sur petit saut",
}
NUM = {"40": "quarante", "50": "cinquante", "60": "soixante", "70": "soixante-dix", "80": "quatre-vingts", "90": "quatre-vingt-dix",
       "100": "cent", "130": "cent trente", "150": "cent cinquante", "170": "cent soixante-dix", "200": "deux cents", "250": "deux cent cinquante",
       "300": "trois cents", "350": "trois cent cinquante", "400": "quatre cents"}
CHIF = {"1": "un", "2": "deux", "3": "trois", "4": "quatre", "5": "cinq", "6": "six"}
CD = {"Countdown5": "Cinq !", "Countdown4": "Quatre !", "Countdown3": "Trois !", "Countdown2": "Deux !", "Countdown1": "Un !", "CountdownGo": "Partez !",
      "EventCountdownGo": "Partez !",
      "StartFirst": "Premier virage,", "StartGo": "Go !"}


def tok(t):
    m = re.match(r"^Dist(\d+)$", t)
    if m:
        return NUM.get(m.group(1), m.group(1))
    s = X.get(t) or FR.get(t)
    if s is None:
        raise KeyError(t)
    return re.sub(r"\b([1-6])\b", lambda m: CHIF[m.group(1)], s)


def text(name):
    if name in CD:
        return CD[name]
    return ", ".join(tok(p) for p in name.split("-")) + "."


def trim(a, sr, thr=0.012):
    x = np.abs(a.astype(np.float32) / 32768)
    idx = np.where(x > thr)[0]
    if not len(idx):
        return a
    i0 = max(0, idx[0] - int(0.02 * sr)); i1 = min(len(a), idx[-1] + int(0.06 * sr))
    return a[i0:i1]


def main(names_file, out, model, speed=0.8):
    v = PiperVoice.load(model)
    names = [n.strip() for n in open(names_file, encoding="utf-8") if n.strip()]
    os.makedirs(out, exist_ok=True)
    cfg = SynthesisConfig(length_scale=speed)
    bad = []
    for n in names:
        if n == "EventCountdown":
            continue
        try:
            t = text(n)
        except KeyError as e:
            bad.append(n); continue
        chunks = list(v.synthesize(t, syn_config=cfg))
        sr = chunks[0].sample_rate
        a = np.concatenate([c.audio_int16_array for c in chunks])
        a = trim(a, sr)
        with wave.open(os.path.join(out, n + ".wav"), "wb") as w:
            w.setnchannels(1); w.setsampwidth(2); w.setframerate(sr); w.writeframes(a.tobytes())
    print("ok", len(names) - len(bad), "manquants", bad)


if __name__ == "__main__":
    main(*sys.argv[1:4])
