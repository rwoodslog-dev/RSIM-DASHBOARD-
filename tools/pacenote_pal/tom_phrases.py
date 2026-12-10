"""Voix Tom (Piper) : chaque note des specials dite d'une traite (comme l'ingenieur), pas mot par mot.
voices/<voix>/phrases/<id>.wav, id = sha1("-".join(mots sans pauses))[:12] (meme calcul que rsim_depart.py)."""
import sys, os, glob, hashlib, wave
import yaml
import numpy as np
from piper import PiperVoice
from piper.config import SynthesisConfig
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import tom_voice as T


def pid(toks):
    return hashlib.sha1("-".join(toks).encode("utf-8")).hexdigest()[:12]


def phrase(toks):
    parts = []
    for t in toks:
        s = T.tok(t)
        parts.append(s + ("," if t.startswith("Dist") else ""))
    s = " ".join(parts).strip().rstrip(",") + "."
    return s[0].upper() + s[1:]


def main(pn_dir, out, model, speed=1.0):
    v = PiperVoice.load(model)
    os.makedirs(out, exist_ok=True)
    seqs = set()
    for f in glob.glob(os.path.join(pn_dir, "*.yml")):
        for n in yaml.safe_load(open(f, encoding="utf-8")) or []:
            t = tuple(str(x) for x in n.get("notes", []) if not str(x).startswith("Pause"))
            if t:
                seqs.add(t)
    cfg = SynthesisConfig(length_scale=speed)
    for t in sorted(seqs):
        fn = os.path.join(out, pid(list(t)) + ".wav")
        if os.path.isfile(fn):
            continue
        ch = list(v.synthesize(phrase(t), syn_config=cfg))
        sr = ch[0].sample_rate
        a = T.trim(np.concatenate([c.audio_int16_array for c in ch]), sr)
        with wave.open(fn, "wb") as w:
            w.setnchannels(1); w.setsampwidth(2); w.setframerate(sr); w.writeframes(a.tobytes())
    print("ok", len(seqs))


if __name__ == "__main__":
    main(*sys.argv[1:4])
