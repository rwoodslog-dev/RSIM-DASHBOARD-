"""Phrases de depart toutes faites (voix Tom, Piper) : un wav par phrase, 0 s = frein a main, GO a 5,2 s (departs/pNN.json)."""
import sys, os, json, wave
import numpy as np
from piper import PiperVoice
from piper.config import SynthesisConfig

FIRST, GO = 0.18, 5.2
STEP = (GO - FIRST) / 5
CD = ["Cinq !", "Quatre !", "Trois !", "Deux !", "Un !"]
END = {1: "Partez !", 2: "Go !", 3: "Top !", 4: "C'est parti !", 5: "Go, go, go !", 6: "Partez, à fond !",
       7: "Go ! Première épingle, on reste calme.", 8: "Allez, on attaque !", 9: "Feu !", 10: "Lâche tout !",
       11: "Go !", 12: "Et c'est parti pour la spéciale !"}
TXT = {1: "5, 4, 3, 2, 1, partez !", 2: "5, 4, 3, 2, 1, go !", 3: "5, 4, 3, 2, 1, top !", 4: "5, 4, 3, 2, 1, c'est parti !",
       5: "5, 4, 3, 2, 1, go go go !", 6: "5, 4, 3, 2, 1, partez, à fond !", 7: "5, 4, 3, 2, 1, go, première épingle, on reste calme",
       8: "5, 4, 3, 2, 1, allez, on attaque !", 9: "5, 4, 3, 2, 1, feu !", 10: "5, 4, 3, 2, 1, lâche tout !",
       11: "5, 4, 3, 2, 1, embraye, go !", 12: "5… 4… 3… 2… 1… et c'est parti pour la spéciale !",
       13: "Trois, deux, un, go !", 14: "Partez ! (pile au départ)"}


def main(model, out, speed=1.0):
    v = PiperVoice.load(model)
    sr = v.config.sample_rate

    def say(t, ls=speed):
        a = np.concatenate([c.audio_int16_array for c in v.synthesize(t, syn_config=SynthesisConfig(length_scale=ls))])
        x = np.abs(a.astype(np.float32) / 32768); i = np.where(x > 0.012)[0]
        return a[max(0, i[0] - int(.02 * sr)):i[-1] + int(.06 * sr)] if len(i) else a

    os.makedirs(out, exist_ok=True)
    nums = [say(c) for c in CD]
    for k in range(1, 15):
        parts = []
        if k <= 12:
            parts = [(FIRST + i * STEP, nums[i]) for i in range(5)]
            if k == 11:
                parts.append((FIRST + 4 * STEP + 0.44, say("embraye", 0.55)))
            if k == 12:
                parts = [(FIRST + i * STEP, say(CD[i].replace("!", "…"))) for i in range(5)]
            parts.append((GO, say(END[k])))
        elif k == 13:
            parts = [(FIRST + (2 + i) * STEP, say(w)) for i, w in enumerate(["Trois !", "Deux !", "Un !"])] + [(GO, say("Go !"))]
        else:
            parts = [(GO, say("Partez !"))]
        n = int((max(t + len(a) / sr for t, a in parts) + 0.1) * sr)
        buf = np.zeros(n, np.int32)
        for t, a in parts:
            i = int(t * sr); buf[i:i + len(a)] += a
        buf = np.clip(buf, -32768, 32767).astype(np.int16)
        nm = "p%02d" % k
        with wave.open(os.path.join(out, nm + ".wav"), "wb") as w:
            w.setnchannels(1); w.setsampwidth(2); w.setframerate(sr); w.writeframes(buf.tobytes())
        json.dump({"go": GO, "txt": TXT[k]}, open(os.path.join(out, nm + ".json"), "w", encoding="utf-8"), ensure_ascii=False)
        # chevauchement ? (parole d'un morceau qui deborde sur le suivant)
        ps = sorted(parts, key=lambda p: p[0])
        for (t1, a1), (t2, _) in zip(ps, ps[1:]):
            if t1 + len(a1) / sr > t2 + 0.01:
                print("  ! chevauchement", nm, round(t1 + len(a1) / sr - t2, 2))
    print("ok")


if __name__ == "__main__":
    main(*sys.argv[1:3])
