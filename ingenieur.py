"""RSIM - Ingenieur de course en direct (tous les jeux : circuit et rallye).
Ecoute le micro du PC (Vosk, vocabulaire limite aux questions) : « Ingenieur, combien de tours il reste ? »
-> reponse composee avec TES enregistrements (voix ingenieur, catalogue web/ingenieur.json) et lue sur le PC.
+ messages automatiques (drapeaux, spotter, essence, dernier tour, mi-speciale...).
Meme logique que web/ingenieur.js (page de test) : garder les deux en accord."""
import json
import math
import os
import queue
import re
import subprocess
import sys
import threading
import time
import unicodedata

NA = ["i_m_pas_dispo"]
MODEL_URL = "https://alphacephei.com/vosk/models/vosk-model-small-fr-0.22.zip"


def num(n, fem=False):
    n = int(round(abs(n or 0)))
    if fem and n == 1:
        return ["i_x1f"]
    if n <= 100:
        return ["i_x%d" % n]
    if n < 200:
        return ["i_x100"] + num(n - 100)
    if n < 1000:
        return ["i_x%d" % (n // 100 * 100)] + (num(n % 100) if n % 100 else [])
    if n == 1000:
        return ["i_x1000"]
    return ([] if n // 1000 == 1 else num(n // 1000)) + ["i_x1000"] + (num(n % 1000) if n % 1000 else [])


def dec(v, nd=1):
    a = abs(v)
    i = math.floor(a)
    f = int(round((a - i) * 10 ** nd))
    return num(i) + (["i_u_virgule"] + num(f) if f else [])


def tm(s):
    if not s or s <= 0:
        return []
    m = int(s // 60)
    r = s - m * 60
    sec = int(r)
    t = int(round((r - sec) * 10)) % 10
    return ((num(m, True) + ["i_u_minutes" if m > 1 else "i_u_minute"]) if m else []) + num(sec, True) + (["i_u_virgule"] + num(t) if t else [])


def gap(s):
    s = abs(s or 0)
    if s < 1:
        return num(max(1, round(s * 10))) + ["i_u_dixiemes"]
    if s >= 60:
        return tm(s)
    i = int(s)
    t = int(round((s - i) * 10)) % 10
    return num(i, True) + ["i_u_secondes" if i > 1 else "i_u_seconde"] + (num(t) if s < 10 and t else [])


def pl(n, one, many):
    return [many if round(n or 0) > 1 else one]


def avg(a, i, j):
    return (a[i] + a[j]) / 2 if a and len(a) > j and a[i] is not None and a[j] is not None and (a[i] or a[j]) else None


WHL = ["i_l_avg", "i_l_avd", "i_l_arg", "i_l_ard"]
# voix de synthese : textes ajustes (« P » -> « en position ») et variantes pour des reponses plus naturelles
TTS_FIX = {"i_u_p": "en position", "i_u_kmh": "kilomètres-heure", "i_u_psi": "PSI", "i_u_ips": "images par seconde"}
TTS_ALT = {                                   # variantes pour la voix de synthese : jamais deux fois la meme phrase d'affilee
    "i_m_collision": ["Attention, contact !", "Attention collision !", "Attention, il te touche !"],
    "i_m_pas_compris": ["Pas compris, tu peux répéter ?", "Désolé, j'ai pas saisi. Répète.", "J'ai mal entendu, redis-moi."],
    "i_m_recu": ["Reçu.", "Bien reçu.", "OK, compris.", "Copié."],
    "i_m_pas_dispo": ["Je n'ai pas cette info dans ce jeu.", "Le jeu ne me donne pas cette info.", "Ça, je ne l'ai pas ici."],
    "i_m_tete": ["Tu es en tête !", "Tu mènes, continue !", "P1, personne devant toi !"],
    "i_l_il_te_reste": ["Il te reste", "Encore", "Il reste"],
    "i_m_fuel_ok": ["Tu as assez d'essence jusqu'à l'arrivée.", "L'essence est bonne, tu finis sans problème.", "Pas de souci pour l'essence."],
    "i_m_fuel_juste": ["L'essence est juste, économise un peu.", "C'est juste niveau essence, lève un peu le pied en fin de ligne droite.", "Attention, on est limite en essence."],
    "i_m_fuel_rentrer": ["Il faut rentrer ce tour-ci pour l'essence.", "Box ce tour, on remet de l'essence.", "Rentre au prochain passage, sinon tu n'auras plus d'essence."],
    "i_m_de_rien": ["De rien, je suis là pour ça.", "Avec plaisir.", "Pas de quoi, concentre-toi."],
    "i_m_salut": ["Salut, je t'écoute.", "Je suis là, vas-y.", "Oui, je t'écoute."],
    "i_m_bon_rythme": ["Bon rythme, continue comme ça.", "Tu tournes bien, garde ce rythme.", "C'est régulier, c'est bien."],
    "i_m_rythme_baisse": ["Ton rythme baisse un peu, reste concentré.", "Tu perds un peu de temps, applique-toi.", "Petit coup de mou, reprends le rythme."],
    "i_m_point": ["Je te fais le point.", "Voilà le point.", "Petit point."],
    "i_m_dernier_tour": ["Dernier tour !", "Dernier tour, on ramène la voiture.", "C'est le dernier tour, donne tout !"],
    "i_m_deux_tours": ["Plus que deux tours.", "Deux tours à faire.", "Encore deux tours, tiens bon."],
    "i_m_cinq_min": ["Cinq minutes restantes.", "Plus que cinq minutes.", "Cinq minutes au chrono."],
    "i_m_une_min": ["Plus qu'une minute.", "Une minute, c'est le dernier effort.", "Dernière minute."],
    "i_m_gagne_place": ["Tu gagnes une place !", "Bien joué, une place de gagnée.", "Belle manœuvre, tu remontes."],
    "i_m_perd_place": ["Tu perds une place.", "Il t'a passé, reste calme.", "Une place de perdue, on se concentre."],
    "i_m_best_perso": ["Meilleur tour personnel !", "Ton meilleur tour, super !", "Record perso, bravo !"],
    "i_m_best_course": ["Meilleur tour de la course !", "Tu as le meilleur tour en piste !", "Meilleur tour absolu, énorme !"],
    "i_m_bonne_course": ["Bonne course, concentre-toi.", "Bonne course, on y va.", "Allez, bonne course !"],
    "i_m_cest_parti": ["C'est parti !", "Go, go, go !", "Allez, c'est parti !"],
    "i_m_fin_session": ["Fin de la session, bien joué.", "C'est terminé, beau travail.", "Session finie, bien roulé."],
    "i_m_podium": ["Tu es sur le podium !", "Podium, garde ça !", "Tu es dans le top trois !"],
    "i_m_tour_invalide": ["Tour non compté, attention aux limites de piste.", "Ton tour ne compte pas, limites de piste.", "Tour supprimé, reste dans les lignes blanches."],
    "i_m_limites": ["Avertissement limites de piste.", "Attention aux limites de piste, encore une et c'est la pénalité.", "Reste dans la piste, tu prends des avertissements."],
    "i_m_pneus_froids": ["Pneus froids, attention.", "Les pneus sont encore froids, doucement.", "Attention, pas encore de grip, pneus froids."],
    "i_m_pneus_uses": ["Pneus très usés.", "Tes pneus sont finis, prudence.", "Les pneus sont à bout."],
    "i_m_freins_chauds": ["Freins trop chauds.", "Tes freins chauffent, freine plus tôt.", "Attention, freins brûlants."],
    "i_m_rentre": ["Rentre aux stands ce tour.", "Box, box ce tour.", "Ce tour, tu rentres aux stands."],
    "i_m_pit_ok": ["Arrêt terminé, go go go !", "C'est bon, repars !", "Arrêt fini, envoie !"],
    "i_m_sortie": ["Bonne sortie des stands, attention en sortie.", "Attention à la ligne blanche en sortie.", "Tu ressors, attention au trafic."],
    "i_m_bonne_speciale": ["Bonne spéciale, concentre-toi.", "Allez, bonne spéciale !", "On y va, écoute bien les notes."],
    "i_m_fin_speciale": ["Fin de la spéciale, bien joué.", "Spéciale terminée, beau boulot.", "C'est fini, bien roulé."],
    "i_m_degage": ["Dégagé.", "C'est dégagé.", "Plus personne."],
}


def wheels(a, fmt):
    """Une valeur par roue (AVG, AVD, ARG, ARD) ou None si une roue manque."""
    if not a or len(a) < 4 or any(v is None for v in a[:4]):
        return None
    return [k for w, v in zip(WHL, a) for k in [w] + fmt(v)]


def info(D):
    b = D.get("board") or []
    i = next((k for k, r in enumerate(b) if r.get("me")), -1)
    me = b[i] if i >= 0 else None
    bh = b[i + 1] if 0 <= i < len(b) - 1 else None
    lapT = D.get("best") if (D.get("best") or 0) > 0 else D.get("last") if (D.get("last") or 0) > 0 else None
    left = D.get("lapsLeft")
    if left is None and D.get("lapsTotal"):
        left = D["lapsTotal"] - (D.get("lapsDone") or 0)
    if left is None and D.get("sessionLeft") is not None and lapT:
        left = math.ceil(D["sessionLeft"] / lapT)
    fl = D.get("fuelLaps")
    if fl is None and D.get("fuel") is not None and (D.get("fuelPerLap") or 0) > 0:
        fl = D["fuel"] / D["fuelPerLap"]
    best_race = min((r for r in b if (r.get("b") or 0) > 0), key=lambda r: r["b"], default=None)
    return {"left": left, "fuelLaps": fl, "bestRace": best_race, "n": D.get("numCars") or len(b) or None,
            "gapAhead": me.get("i") if me and i > 0 else None, "gapBehind": bh.get("i") if bh else None,
            "gapLeader": me.get("g") if me and i > 0 else None}


def answer(qid, D, st=None):
    I = info(D)
    g = D.get
    if qid == "tours":
        L = I["left"]
        if L is None:
            return NA
        if 1 <= L <= 5:
            return ["i_l_reste_%d" % round(L)]
        return ["i_l_il_te_reste"] + num(L) + pl(L, "i_u_tour", "i_u_tours")
    if qid == "temps":
        if g("sessionLeft") is None:
            return NA
        m = round(g("sessionLeft") / 60)
        return ["i_l_il_reste"] + num(m, True) + pl(m, "i_u_minute", "i_u_minutes") if m >= 1 else ["i_l_il_reste"] + num(g("sessionLeft"), True) + ["i_u_secondes"]
    if qid == "best":
        return ["i_l_ton_meilleur"] + tm(g("best")) if (g("best") or 0) > 0 else NA
    if qid == "last":
        if not (g("last") or 0) > 0:
            return NA
        out = ["i_l_ton_dernier"] + tm(g("last"))
        if (g("best") or 0) > 0 and g("last") - g("best") > 0.05:
            out += ["i_u_plus"] + gap(g("last") - g("best"))
        return out
    if qid == "lap":
        return ["i_l_tu_es_dans_tour"] + num(g("lap")) + (["i_u_sur"] + num(g("lapsTotal")) if g("lapsTotal") else []) if g("lap") else NA
    if qid == "pos":
        if not g("pos"):
            return NA
        if g("pos") == 1:
            return ["i_m_tete"]
        return ["i_l_tu_es", "i_u_p"] + num(g("pos")) + (["i_u_sur"] + num(I["n"]) if I["n"] else [])
    if qid == "ahead":
        if g("pos") == 1:
            return ["i_m_tete"]
        return ["i_l_devant_a"] + gap(I["gapAhead"]) if I["gapAhead"] is not None else NA
    if qid == "behind":
        return ["i_l_derriere_a"] + gap(I["gapBehind"]) if I["gapBehind"] is not None else NA
    if qid == "leader":
        if g("pos") == 1:
            return ["i_m_tete"]
        return ["i_l_leader_a"] + gap(I["gapLeader"]) if I["gapLeader"] is not None else NA
    if qid == "bestrace":
        return ["i_l_meilleur_course"] + tm(I["bestRace"]["b"]) if I["bestRace"] else NA
    if qid == "fuel":
        if not g("fuel"):
            return NA
        return ["i_l_il_te_reste"] + num(g("fuel")) + pl(g("fuel"), "i_u_litre", "i_u_litres") + \
            (["i_l_environ"] + num(math.floor(I["fuelLaps"])) + pl(I["fuelLaps"], "i_u_tour", "i_u_tours") if I["fuelLaps"] is not None else [])
    if qid == "conso":
        return ["i_l_tu_consommes"] + dec(g("fuelPerLap")) + ["i_u_litres", "i_l_par_tour"] if (g("fuelPerLap") or 0) > 0 else NA
    if qid == "finish":
        if I["fuelLaps"] is None or I["left"] is None:
            return NA
        m = I["fuelLaps"] - I["left"]
        if m >= 0.3:
            return ["i_m_fuel_ok", "i_l_avec"] + num(max(1, math.floor(m))) + pl(m, "i_u_tour", "i_u_tours") + ["i_l_de_marge"]
        if m >= 0:
            return ["i_m_fuel_juste"]
        return ["i_m_fuel_manque", "i_l_il_manque"] + num(math.ceil(-m * (g("fuelPerLap") or 0))) + ["i_u_litres"]
    if qid == "tyret":
        w = wheels(g("tyreT"), num)
        return ["i_l_temp"] + w + ["i_u_degres"] if w else NA
    if qid == "tyrep":
        a = g("tyreP")
        w = wheels(a, dec)
        return ["i_l_pressions"] + w + ["i_u_psi" if a[0] > 10 else "i_u_bar"] if w else NA
    if qid == "wear":                                      # 1.0 = pneu neuf (meme convention que rsim.js) -> % d'usure
        w = wheels(g("tyreWear"), lambda v: num(max(0, (1 - v) * 100 if v <= 1 else 100 - v)) + ["i_u_pct"])
        return ["i_l_usure"] + w if w else NA
    if qid == "delta":                                     # tour en cours vs meilleur tour
        v = g("delta")
        return ["i_l_tu_reprends" if v < 0 else "i_l_tu_perds"] + gap(v) if v is not None else NA
    if qid == "dmg":
        v = [g("dmgEngine"), g("dmgTrans"), g("dmgAero")]
        if all(x is None for x in v):
            return NA
        if all((x or 0) < 2 for x in v):
            return ["i_m_aucun_degat"]
        return [k for key, x in zip(["i_l_moteur", "i_l_transmission", "i_l_aero"], v) if x is not None
                for k in [key] + num(x) + ["i_u_pct"]]
    if qid == "brakes":
        f, r = avg(g("brakeT"), 0, 1), avg(g("brakeT"), 2, 3)
        return ["i_l_freins_avant"] + num(f) + ["i_u_degres", "i_l_arriere"] + num(r) + ["i_u_degres"] if f is not None and r is not None else NA
    if qid == "engine":
        if g("water") is None:
            return NA
        return ["i_l_eau"] + num(g("water")) + ["i_u_degres"] + (["i_l_huile"] + num(g("oil")) + ["i_u_degres"] if g("oil") is not None else [])
    if qid == "tc":
        v = g("tc") or g("tcLvl")
        return ["i_l_tc"] + num(v) if v is not None else NA
    if qid == "abs":
        v = g("abs") or g("absLvl")
        return ["i_l_abs"] + num(v) if v is not None else NA
    if qid == "bb":
        return ["i_l_repartition"] + dec(g("bb")) if g("bb") is not None else NA
    if qid == "track":
        if g("roadT") is None:
            return NA
        return ["i_l_piste"] + num(g("roadT")) + ["i_u_degres"] + (["i_l_air"] + num(g("airT")) + ["i_u_degres"] if g("airT") is not None else [])
    if qid == "weather":
        if g("rain") is not None:
            t = answer("track", D)
            return ["i_m_pluie" if g("rain") > 0.05 else "i_m_pas_pluie"] + (t if t != NA else [])
        return answer("track", D)
    if qid == "chrono":
        return ["i_l_ton_chrono"] + tm(g("cur")) if (g("cur") or 0) > 0 else NA
    if qid == "distleft":
        L, p = g("trackLen"), g("lapPct")
        if not L or p is None:
            return NA
        m = L * (1 - p)
        return ["i_l_il_reste"] + dec(m / 1000) + ["i_u_km"] if m >= 1000 else ["i_l_il_reste"] + num(round(m / 10) * 10) + ["i_u_metres"]
    if qid == "progress":
        return ["i_l_tu_as_fait"] + num(g("lapPct") * 100) + ["i_u_pct"] if g("lapPct") is not None else NA
    if qid == "speed":
        return ["i_l_vitesse"] + num(g("speed")) + ["i_u_kmh"] if g("speed") is not None else NA
    if qid == "point":
        out = ["i_m_point"]
        for q in ("pos", "ahead", "behind", "tours", "fuel"):
            a = answer(q, D)
            if a != NA:
                out += a
        return out if len(out) > 1 else NA
    st = st or {}
    if qid == "lapsdone":
        n = g("lapsDone") if g("lapsDone") is not None else (g("lap") - 1 if g("lap") else None)
        return ["i_l_tu_as_fait"] + num(n) + pl(n, "i_u_tour", "i_u_tours") if n is not None else NA
    if qid == "fuelneed":                                  # litres a remettre pour finir (+ 1 tour de marge)
        pt, L = g("fuelPerLap") or 0, I["left"]
        if not pt or L is None or g("fuel") is None:
            return NA
        need = (L + 1) * pt - g("fuel")
        if need <= 0:
            return ["i_m_fuel_ok"]
        return ["i_l_il_faut_mettre"] + num(math.ceil(need)) + pl(need, "i_u_litre", "i_u_litres") + ["i_l_pour_finir"]
    if qid == "pitwindow":                                 # quand rentrer pour l'essence
        fl = I["fuelLaps"]
        if fl is None:
            return NA
        if I["left"] is not None and fl >= I["left"] + 0.3:
            return ["i_m_fuel_ok"]
        out = ["i_l_tu_peux_tenir"] + num(max(0, math.floor(fl))) + pl(fl, "i_u_tour", "i_u_tours")
        return out + (["i_l_rentre_au_tour"] + num(g("lap") + max(0, math.floor(fl) - 1)) if g("lap") else [])
    if qid == "avg":                                       # moyenne des derniers tours valides
        L = [t for t in (st.get("laps") or [])[-5:] if t and t > 0]
        return ["i_l_ta_moyenne"] + tm(sum(L) / len(L)) if len(L) >= 2 else NA
    if qid == "vsprev":                                    # dernier tour vs celui d'avant
        L = [t for t in (st.get("laps") or []) if t and t > 0]
        if len(L) < 2:
            return NA
        d = L[-1] - L[-2]
        return (["i_l_plus_rapide_que"] if d < 0 else ["i_l_plus_lent_que"]) + gap(d)
    if qid == "pace":                                      # « comment je m'en sors ? »
        L = [t for t in (st.get("laps") or []) if t and t > 0]
        out = []
        if len(L) >= 3:
            out = ["i_m_bon_rythme"] if L[-1] <= sum(L[-3:]) / 3 + 0.15 else ["i_m_rythme_baisse"]
        for q in ("pos", "delta"):
            a = answer(q, D, st)
            if a != NA:
                out += a
        return out or NA
    if qid in ("trendahead", "trendbehind"):               # l'ecart devant / derriere bouge depuis le tour d'avant ?
        k = "gapAhead" if qid == "trendahead" else "gapBehind"
        now, was = I[k], (st.get("gapsLap") or {}).get(k)
        if now is None or was is None:
            return answer("ahead" if qid == "trendahead" else "behind", D, st)
        d = now - was
        if abs(d) < 0.1:
            return ["i_m_ecart_stable"] + gap(now)
        if qid == "trendahead":
            return (["i_l_tu_reviens"] if d < 0 else ["i_l_il_seloigne"]) + gap(d) + ["i_l_en_un_tour"]
        return (["i_l_il_revient"] if d < 0 else ["i_l_tu_tenfuis"]) + gap(d) + ["i_l_en_un_tour"]
    if qid == "clock":
        t = time.localtime()
        return ["i_l_il_est"] + num(t.tm_hour, True) + pl(t.tm_hour, "i_u_heure", "i_u_heures") + (num(t.tm_min, True) if t.tm_min else [])
    if qid == "cars":
        return ["i_l_vous_etes"] + num(I["n"]) + ["i_u_voitures"] if I["n"] else NA
    if qid == "fps":
        return ["i_l_fps"] + num(g("fps")) + ["i_u_ips"] if g("fps") else NA
    if qid == "ffb":
        return ["i_l_ffb"] + num(g("ffbPct")) + ["i_u_pct"] if g("ffbPct") is not None else NA
    if qid == "topspeed":
        return ["i_l_vmax"] + num(st.get("top")) + ["i_u_kmh"] if st.get("top") else NA
    if qid == "map":
        v = g("map")
        return ["i_l_carto"] + num(v) if v is not None else NA
    if qid == "fuelplan":                                  # « combien d'essence pour la qualif / la course »
        k = fuel_plan_keys(D, (st or {}).get("mem"))
        return k or NA
    if qid == "brief":                                     # « briefing » : rappel de la seance (meteo, pilotes, duree...)
        t = brief_text(D, (st or {}).get("briefItems"), (st or {}).get("mem"))
        return ["#" + t] if t else NA
    if qid == "session" and g("sessionType") in ("hotlap", "timeattack", "trackday", "stage", "warmup"):
        return ["i_m_session_" + {"hotlap": "hotlap", "timeattack": "cam", "trackday": "trackday", "stage": "speciale", "warmup": "warmup"}[g("sessionType")]]
    if qid == "session":
        n = norm(g("sessionName") or g("session") or "")
        if not n:
            return NA
        return ["i_m_session_course" if "race" in n or "course" in n else "i_m_session_qualif" if "qual" in n else "i_m_session_essais"
                if "prac" in n or "essai" in n or "warm" in n else "#Session : " + str(g("sessionName") or g("session"))]
    if qid == "trackname":
        return ["#Tu es sur " + g("track")] if g("track") else NA
    if qid == "carname":
        n = g("carName") or g("car")
        return ["#Tu pilotes la " + n] if n and not str(n).startswith("model_") else NA
    if qid == "thanks":
        return ["i_m_de_rien"]
    if qid == "hello":
        return ["i_m_salut"]
    if qid == "help":
        return ["i_m_aide"]
    if qid == "repeat":
        return (st or {}).get("lastSaid") or ["i_m_pas_compris"]
    if qid == "mute":
        return ["i_m_silence"]
    if qid == "unmute":
        return ["i_m_reparle"]
    return ["i_m_pas_compris"]


def norm(t):
    t = unicodedata.normalize("NFD", str(t or "").lower())
    t = "".join(c for c in t if unicodedata.category(c) != "Mn")
    return re.sub(r"\s+", " ", re.sub(r"[^a-z0-9 ]", " ", t)).strip()


def naturel(s):
    """Texte -> francais parle : decimales a la francaise, temps au tour lisibles, sigles prononcables."""
    s = re.sub(r"(\d)\.(\d)", r"\1,\2", s)
    s = re.sub(r"\b(\d+):(\d{2}),(\d)\d*\b", lambda m: "%s minute%s %s, %s" % (m.group(1), "s" if int(m.group(1)) > 1 else "", int(m.group(2)), m.group(3)), s)
    for a, b in ((" P1", " P un"), ("km/h", "kilomètres-heure"), (" ABS", " A B S"), (" TC ", " T C "), (" s.", " secondes."), ("°", " degrés")):
        s = s.replace(a, b)
    return re.sub(r"\s+", " ", s).strip()


def fuel_plan(D, mem=None):
    """Essence a mettre pour la seance (qualif : juste le temps restant + tour de sortie ; course : tours ou duree + marge).
    -> dict(need, laps, have, delta, fpl, lapT) ou {"miss": "fpl"/"lap"}"""
    g, mem = D.get, mem or {}
    fpl = g("fuelPerLap") or mem.get("fpl") or 0
    lapT = (g("best") or 0) if (g("best") or 0) > 0 else mem.get("lap") or ((g("last") or 0) if (g("last") or 0) > 0 else 0)
    if lapT and mem.get("lap") and lapT > mem["lap"] * 1.3:
        lapT = mem["lap"]
    if fpl <= 0:
        return {"miss": "fpl"}
    t, sl, lt = g("sessionType"), g("sessionLeft") or 0, g("lapsTotal") or 0
    if t == "race" and lt:
        laps = lt - (g("lapsDone") or 0) + 0.5                       # tours restants + demi-tour de marge (formation, ralentissements)
    else:
        if not lapT:
            return {"miss": "lap", "fpl": fpl}
        if sl <= 0:
            return {"miss": "time", "fpl": fpl}
        laps = math.ceil(sl / lapT) + 1              # tours dans le temps (le dernier lance finit apres le drapeau) + tour de sortie
        laps += 0.3 if t in ("qualify", "superpole") else 0.5             # petite marge
    need = math.ceil(laps * fpl + 0.5)
    have = g("fuel") or 0
    return {"need": need, "laps": laps, "have": have, "delta": round(have - need), "fpl": fpl, "lapT": lapT}


def fuel_plan_text(D, mem=None):
    P, t = fuel_plan(D, mem), D.get("sessionType")
    if P.get("miss") == "fpl":
        return "Je n'ai pas encore ta consommation ici : fais un tour et je te calcule l'essence"
    if P.get("miss") == "lap":
        return "Fais un tour chrono, je te calcule l'essence juste pour la séance"
    if P.get("miss"):
        return ""
    n = int(math.floor(P["laps"]))
    w = "pour la qualif" if t in ("qualify", "superpole") else "pour la course" if t == "race" else "pour la séance"
    txt = "Essence %s : %d litres, de quoi faire %d tours" % (w, P["need"], n) + (" avec le tour de sortie" if t in ("qualify", "superpole") else "")
    if P["have"] > 0:
        if P["delta"] > 2:
            txt += ". Tu en as %d : enlève %d litres" % (round(P["have"]), P["delta"]) + (", tu seras plus léger" if t in ("qualify", "superpole") else "")
        elif P["delta"] < -1:
            txt += ". Tu en as %d : rajoute %d litres" % (round(P["have"]), -P["delta"])
        else:
            txt += ". C'est bon, tu as ce qu'il faut"
    return txt


def fuel_plan_keys(D, mem=None):
    """Meme strategie essence, en cles enregistrables (ta voix)."""
    P, t = fuel_plan(D, mem), D.get("sessionType")
    if P.get("miss") == "fpl":
        return ["i_s_besoin_conso"]
    if P.get("miss") == "lap":
        return ["i_s_besoin_chrono"]
    if P.get("miss"):
        return []
    q = t in ("qualify", "superpole")
    k = ["i_l_s_qualif" if q else "i_l_s_course" if t == "race" else "i_l_s_seance"] + num(P["need"]) + ["i_u_litres", "i_l_s_dequoi"] + num(int(P["laps"])) + ["i_u_tours"]
    if q:
        k += ["i_l_s_sortie"]
    if P["have"] > 0:
        if P["delta"] > 2:
            k += ["i_l_s_tu_en_as"] + num(P["have"]) + ["i_l_s_enleve"] + num(P["delta"]) + ["i_u_litres"] + (["i_s_leger"] if q else [])
        elif P["delta"] < -1:
            k += ["i_l_s_tu_en_as"] + num(P["have"]) + ["i_l_s_rajoute"] + num(-P["delta"]) + ["i_u_litres"]
        else:
            k += ["i_s_ok"]
    return k


SES_KEY = {"race": "course", "qualify": "qualif", "practice": "essais", "warmup": "warmup", "hotlap": "hotlap", "timeattack": "cam",
           "trackday": "trackday", "stage": "speciale", "superpole": "superpole", "free": "libre"}


def brief_keys(D, items=None, mem=None):
    """Briefing en cles (pour ta voix enregistree). Le nom du circuit n'y est pas (impossible a enregistrer d'avance)."""
    it = dict(BRIEF_DEFAULT, **(items or {}))
    g, t, k = D.get, D.get("sessionType") or "", []
    sk = SES_KEY.get(t)
    if it["type"] and sk:
        k.append("i_b_" + sk)
        if t == "stage" and (g("trackLen") or 0) > 500:
            k += dec(g("trackLen") / 1000) + ["i_u_km"]
    n = g("numCars") or (len(g("board")) if g("board") else 0)
    if it["cars"] and t != "stage":
        if n > 1:
            k += num(n) + ["i_l_pilotes_piste"]
        elif n == 1 and t in ("hotlap", "timeattack", "practice", "superpole"):
            k.append("i_b_seul")
    if it["time"] and t != "stage":
        lt, sl = g("lapsTotal"), g("sessionLeft")
        if t == "race" and lt:
            k += num(lt) + ["i_u_tours"]
        elif sl and sl > 30:
            m = max(1, round(sl / 60))
            k += num(m, True) + pl(m, "i_u_minute", "i_u_minutes") + ["i_l_de_course" if t == "race" else "i_l_de_seance"]
    if it["temps"] and g("airT") is not None and g("roadT") is not None and (g("airT") or g("roadT")):
        k += ["i_l_b_air"] + num(g("airT")) + ["i_u_degres", "i_l_b_piste"] + num(g("roadT")) + ["i_u_degres"]
    if it["temps"] and g("rain"):
        k.append("i_b_pluie")
    if it["pos"] and t in ("race", "formation") and g("pos"):
        k += ["i_l_tu_pars"] + num(g("pos")) + ((["i_u_sur"] + num(n)) if n > 1 else [])
    if it["fuel"] and t in ("qualify", "superpole", "race"):
        k += fuel_plan_keys(D, mem)
    if it["tip"] and sk and t != "stage":
        k.append("i_b_tip_" + sk)
    return k


BRIEF_ITEMS = {"type": "Type de séance et circuit", "car": "Voiture", "cars": "Nombre de pilotes", "time": "Durée / nombre de tours",
               "temps": "Températures air et piste", "pos": "Position de départ", "fuel": "Essence", "tip": "Petit conseil"}
BRIEF_DEFAULT = {"type": True, "car": False, "cars": True, "time": True, "temps": True, "pos": True, "fuel": True, "tip": True}


def _fr(v, nd=0):
    return ("%d" % round(v)) if nd == 0 else ("%.*f" % (nd, v)).replace(".", ",")


def brief_text(D, items=None, mem=None):
    """Briefing de debut de seance, en phrases naturelles (voix Windows)."""
    it = dict(BRIEF_DEFAULT, **(items or {}))
    g = D.get
    t, name, out = g("sessionType") or "", g("sessionName") or "", []
    trk = (g("track") or "").replace(" · ", ", ")
    if it["type"]:
        if t == "stage":
            tl = g("trackLen") or 0
            out.append("Spéciale" + (" de " + _fr(tl / 1000, 1) + " kilomètres" if tl > 500 else "") + (" : " + trk if trk else ""))
        elif name:
            out.append(name + (" à " + trk if trk else ""))
        elif trk:
            out.append("On roule à " + trk)
    if it["car"] and (g("carName") or g("car")) and not str(g("car")).startswith("model_"):
        out.append("Tu pilotes la " + (g("carName") or g("car")))
    n = g("numCars") or (len(g("board")) if g("board") else 0)
    if it["cars"] and t != "stage":
        if n > 1:
            out.append("%d pilotes en piste" % n)
        elif n == 1 and t in ("hotlap", "timeattack", "practice", "superpole"):
            out.append("Tu es seul en piste")
    if it["time"] and t != "stage":
        lt, sl = g("lapsTotal"), g("sessionLeft")
        if t == "race" and lt:
            out.append("%d tours" % lt)
        elif sl and sl > 30:
            m = round(sl / 60)
            out.append(("%d minutes" % m if m >= 2 else "Une minute") + (" de course" if t == "race" else " de séance"))
    if it["temps"]:
        a, r = g("airT"), g("roadT")
        if a is not None and r is not None and (a or r):
            out.append("Air %s degrés, piste %s degrés" % (_fr(a), _fr(r)))
        elif a:
            out.append("Il fait %s degrés" % _fr(a))
        if g("rain"):
            out.append("Attention, il pleut")
    if it["pos"] and t in ("race", "formation") and g("pos"):
        out.append("Tu pars en position %d" % g("pos") + (" sur %d" % n if n > 1 else ""))
    if it["fuel"] and t in ("qualify", "superpole", "race") and fuel_plan(D, mem).get("need"):
        out.append(fuel_plan_text(D, mem))
    elif it["fuel"] and t in ("qualify", "superpole") and (g("fuel") or 0) > 0:
        out.append(fuel_plan_text(D, mem) or "%s litres à bord" % _fr(g("fuel")))
    elif it["fuel"] and t != "stage" and (g("fuel") or 0) > 0:
        fpl, fuel = g("fuelPerLap") or (mem or {}).get("fpl") or 0, g("fuel")
        if fpl > 0:
            fl = fuel / fpl
            out.append("Essence pour %s tours" % _fr(fl))
        else:
            out.append("%s litres d'essence à bord" % _fr(fuel))
    if it["tip"]:
        tip = {"race": "Prudence au premier virage. Bonne course !", "qualify": "Pneus froids au premier tour. Bonne qualif !",
               "practice": "Bon roulage !", "warmup": "Bon warm-up !", "hotlap": "À toi de jouer, je surveille le chrono.",
               "timeattack": "Contre-la-montre : à toi de jouer !", "trackday": "Attention au trafic. Bon trackday !",
               "superpole": "Un seul tour, donne tout !", "hotstint": "Régularité avant tout.", "free": "Bonne balade !",
               "drift": "Fais fumer les pneus !"}.get(t)
        if tip:
            out.append(tip)
    return ". ".join(x.rstrip(".!") if not x.endswith(("!", "?")) else x for x in out).replace("!.", "!").strip()


SPOT_KEYS = ("i_m_collision", "i_m_gauche", "i_m_droite", "i_m_gauche_droite", "i_m_trois_front", "i_m_degage", "i_m_degage_g", "i_m_degage_d",
             "i_m_double_g", "i_m_double_d", "i_m_toujours_la", "i_m_approche_g", "i_m_approche_d")


DASH_WORDS = ("dash", "écran", "affiche")
DASH_AUTO = {"delta": "auto:delta", "classement": "auto:board", "voiture": "auto:stats", "circuit": "auto:map", "carte": "auto:map", "radar": "auto:radar"}
NUM_WORDS = {"un": 1, "une": 1, "deux": 2, "trois": 3, "quatre": 4, "cinq": 5, "six": 6, "sept": 7, "huit": 8, "neuf": 9, "dix": 10}


GAMES_VOICE = {        # cle : (noms dits, nom affiche)
    "raceroom": (("raceroom", "race room", "rid room", "r three e"), "RaceRoom"),
    "acr": (("assetto corsa rally", "assetto corsa rallye", "assetto rally", "assetto rallye", "a c r", "acr", "rallye", "le rallye", "jeu de rallye",
             "a c rallye", "corsa rallye", "corsa rally"), "Assetto Corsa Rally"),
    "ac": (("assetto corsa", "a c", "content manager"), "Assetto Corsa"),
    "acc": (("assetto corsa competizione", "a c c", "acc"), "ACC"),
    "evo": (("assetto corsa evo", "a c evo", "evo"), "AC EVO"),
    "lmu": (("le mans ultimate", "le mans", "l m u"), "Le Mans Ultimate"),
    "ams2": (("automobilista", "automobilista deux", "a m s deux"), "Automobilista 2"),
    "dr2": (("dirt rally", "dirt rally deux", "dirt"), "DiRT Rally 2.0"),
    "wrc": (("w r c", "e a w r c", "wrc"), "EA WRC"),
    "wrcg": (("wrc generations", "w r c generations"), "WRC Generations"),
    "beamng": (("beamng", "beam", "beam n g"), "BeamNG.drive"),
}
GAME_OPEN = ("lance", "ouvre", "démarre", "allume")
GAME_CLOSE = ("ferme", "quitte", "arrête", "coupe")


OPEN_ON = ("play", "plaie", "plait", "plais", "ecoute", "ecoute moi", "a l ecoute", "ouvre le micro", "micro ouvert", "go")
OPEN_OFF = ("pause", "stop", "coupe le micro", "micro ferme", "repos", "silence radio")


def game_phrases():
    return {v + " " + n for names, _ in GAMES_VOICE.values() for n in names for v in GAME_OPEN + GAME_CLOSE}


def dash_phrases(favs):
    """Phrases de commande d'ecran pour la reconnaissance vocale."""
    out = {"page " + w for w in NUM_WORDS} | {"page suivante", "page précédente", "dash auto", "dash principal", "écran principal"}
    for w in DASH_WORDS:
        out |= {w + " " + n for n in DASH_AUTO} | {w + " " + f["say"] for f in favs}
    return out


class Watcher:
    """Messages automatiques : compare la trame a la precedente (meme regles que ING.watcher en JS)."""

    def __init__(self):
        self.prev, self.said, self.spot = None, {}, ""

    def once(self, k, ms):
        now = time.time() * 1000
        if k in self.said and now - self.said[k] < ms:
            return False
        self.said[k] = now
        return True

    def __call__(self, D):
        out, P = [], self.prev
        self.prev = dict(D)
        if not P or D.get("paused"):
            return out
        I = info(D)
        g, pg = D.get, P.get
        sf, psf = g("sectorFlags") or [], pg("sectorFlags") or []
        for k, f in enumerate(sf):
            if f and not (psf[k] if k < len(psf) else 0) and self.once("y%d" % k, 20000):
                out.append((3, ["i_m_jaune_s%d" % (k + 1)]))
        if g("flagYellow") and not pg("flagYellow") and not any(sf) and self.once("y", 20000):
            out.append((3, ["i_m_jaune"]))
        if not g("flagYellow") and pg("flagYellow") and self.once("g", 15000):
            out.append((2, ["i_m_vert"]))
        if g("flagBlue") and not pg("flagBlue") and self.once("b", 25000):
            out.append((3, ["i_m_bleu"]))
        if g("flagBlack") and not pg("flagBlack"):
            out.append((3, ["i_m_noir"]))
        if g("flagWhite") and not pg("flagWhite") and self.once("w", 30000):
            out.append((2, ["i_m_blanc"]))
        if g("flagChecker") and not pg("flagChecker"):
            out.append((3, ["i_m_damier"]))
        if g("safetyCar") and not pg("safetyCar"):
            out.append((3, ["i_m_sc"]))
        if g("spotDanger") and not pg("spotDanger") and self.once("coll", 2500):         # contact imminent
            out.append((5, ["i_m_collision"]))
        if (g("spotNearId") or 0) != (pg("spotNearId") or 0) and g("spotNearId") and not (g("spot") or ""):   # nouvelle voiture en approche (une fois)
            out.append((4, ["i_m_approche_g" if g("spotNear") == "left" else "i_m_approche_d"]))
        if (g("spotPassId") or 0) != (pg("spotPassId") or 0) and g("spotPassId"):                         # elle passe devant
            out.append((4, ["i_m_double_g" if g("spotPass") == "left" else "i_m_double_d"]))
        sp = g("spot") or ""
        if sp != self.spot:
            was, self.spot = self.spot, sp
            if sp == "left" and self.once("sp_l", 5000):              # pas de rafale quand la voiture fait l'accordeon
                out.append((4, ["i_m_gauche"]))
            elif sp == "right" and self.once("sp_r", 5000):
                out.append((4, ["i_m_droite"]))
            elif sp == "both" and self.once("sp_b", 5000):
                out.append((4, ["i_m_gauche_droite"]))
            elif not sp and was and self.once("sp_c", 5000):
                out.append((4, ["i_m_degage_g" if was == "left" else "i_m_degage_d" if was == "right" else "i_m_degage"]))
        if g("lap") != pg("lap") and g("lap"):
            if I["left"] == 1 and self.once("last", 60000):
                out.append((3, ["i_m_dernier_tour"]))
            elif I["left"] == 2 and self.once("two", 60000):
                out.append((2, ["i_m_deux_tours"]))
            if (g("last") or 0) > 0 and (g("best") or 0) > 0 and abs(g("last") - g("best")) < 0.002 and (not pg("best") or g("best") < pg("best")):
                out.append((2, ["i_l_meilleur_perso"] + tm(g("best"))))
        if g("lapInvalid") and not pg("lapInvalid") and g("lap") == pg("lap") and self.once("inv%s" % g("lap"), 90000):   # « lap will not count »
            out.append((3, ["i_m_tour_invalide"]))
        elif (g("cutWarn") or 0) > (pg("cutWarn") or 0) and self.once("cut", 8000):                                  # avertissement limites de piste
            out.append((3, ["i_m_limites"]))
        race = g("sessionType") in ("race", "formation") or (not g("sessionType") and "race" in str(g("session") or "").lower())
        if race and g("pos") and pg("pos") and g("pos") != pg("pos") and self.once("pos", 4000):   # en essais / qualif : pas de places gagnees / perdues
            out.append((2, ["i_l_tu_gagnes_p" if g("pos") < pg("pos") else "i_l_tu_perds_p", "i_u_p"] + num(g("pos"))))
        if g("sessionLeft") is not None and pg("sessionLeft") is not None:
            if pg("sessionLeft") > 300 >= g("sessionLeft"):
                out.append((2, ["i_m_cinq_min"]))
            if pg("sessionLeft") > 60 >= g("sessionLeft"):
                out.append((2, ["i_m_une_min"]))
        if I["fuelLaps"] is not None and I["left"] is not None and g("lap") != pg("lap"):
            if I["fuelLaps"] < 1.3 and I["left"] > I["fuelLaps"] and self.once("fuelin", 120000):
                out.append((3, ["i_m_fuel_rentrer"]))
            elif I["fuelLaps"] < 3.5 and I["left"] > I["fuelLaps"] and self.once("fuel3", 300000):
                out.append((2, ["i_l_essence_pour"] + num(math.floor(I["fuelLaps"])) + pl(I["fuelLaps"], "i_u_tour", "i_u_tours")))
        if g("inPit") and not pg("inPit") and not g("limiter") and self.once("lim", 30000):
            out.append((3, ["i_m_limiteur"]))
        if not g("inPit") and pg("inPit") and self.once("out", 30000):
            out.append((2, ["i_m_sortie"]))
        lp, plp, tl = g("lapPct"), pg("lapPct"), g("trackLen") or 0
        if lp is not None and plp is not None and not g("board"):           # rallye
            if plp < 0.01 <= lp and (g("speed") or 0) > 5 and self.once("rs", 60000):
                out.append((2, ["i_m_bonne_speciale"]))
            if plp < 0.5 <= lp and self.once("rmid", 60000):
                out.append((2, ["i_m_mi_speciale"]))
            if tl > 3000 and plp < 1 - 1000 / tl <= lp and self.once("rkm", 60000):
                out.append((2, ["i_m_dernier_km"]))
            if plp < 0.995 <= lp and self.once("rfin", 60000):
                out.append((2, ["i_m_fin_speciale"]))
        tf = avg(g("tyreT"), 0, 1)
        if tf is not None and tf > 105 and self.once("tyreh", 120000):
            out.append((1, ["i_m_pneus_av_chauds"]))
        if g("water") is not None and g("water") > 110 and self.once("eng", 180000):
            out.append((2, ["i_m_moteur_chaud"]))
        return out


class Engineer:
    @property
    def WAKE(self):                                       # mot pour appeler l'ingenieur (choisi dans le menu, « ingénieur » par defaut)
        return norm(self.voice.cfg.get("ingWake") or "ingénieur") or "ingenieur"

    def wake_raw(self):
        return (self.voice.cfg.get("ingWake") or "ingénieur").strip().lower()

    def __init__(self, base, voice, mic=None, learner=None):
        self.base, self.voice, self.mic, self.learner = base, voice, mic, learner
        self.cat = self._load()
        self.watch = Watcher()
        self.D = {}
        self.st = {"lastSaid": None, "muted": False}
        self.on, self.status, self.heard, self.armed = False, "", "", 0.0
        self.retry, self.busy = 0.0, False                 # prochain essai de demarrage ; installation en cours
        self.q = queue.Queue(maxsize=400)
        self.rec = None
        try:
            import coach
            self.coach = coach.Coach(base)                 # debrief / conseils de pilotage
        except Exception:
            self.coach = None
        self.on_act = None                                 # server.State.action (changer d'ecran a la voix)
        self.macros = None                                 # macros.Macros (commandes vocales -> touches), branche par server.py
        self.texts = {x["key"]: x.get("text", "") for sec in ("words", "msgs", "links") for x in self.cat.get(sec, []) if isinstance(x, dict) and x.get("key")}
        try:
            if os.environ.get("RSIM_LITE"):               # RSIM Dash leger : pas de voix d'ingenieur, juste l'ecoute des macros
                raise ImportError("lite")
            import tts
            self.tts = tts.TTS(base)
            tts.VOL[0] = float(voice.cfg.get("ingVolume", 1.0) or 1.0)
            self.tts.set(voice.cfg.get("ttsVoice") or None, voice.cfg.get("ttsRate", 0), voice.cfg.get("ttsEngine"),
                         voice.cfg.get("ttsPiper"), voice.cfg.get("ttsRadio", False))
        except Exception:
            self.tts = None
        self.track = {"lap": None, "laps": [], "top": 0.0, "topLap": 0.0}
        self.ses = {"key": None, "since": 0.0, "done": False, "lap": None, "recent": {}, "text": ""}
        self.mem_f = os.path.join(base, "ing_memoire.json")       # conso + temps au tour par jeu / circuit / voiture (garde entre les sessions)
        try:
            with open(self.mem_f, encoding="utf-8") as f:
                self.mem = json.load(f)
        except Exception:
            self.mem = {}
        self.fuel_at = None
        self.sub = {"id": 0, "text": "", "t": 0, "prio": 0}

    def _load(self):
        try:
            with open(os.path.join(self.base, "web", "ingenieur.json"), encoding="utf-8") as f:
                return json.load(f)
        except Exception:
            try:
                with open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "web", "ingenieur.json"), encoding="utf-8") as f:
                    return json.load(f)
            except Exception:
                return {"questions": []}

    # ---------------------------------------------------------------- reglages (dans voices.json)
    def pid(self):
        c = self.voice.cfg
        if not c.get("ingOn"):
            return None
        pid = c.get("ingPid")
        if pid and self.voice.preset(pid):
            return pid
        lst = [p for p in self.voice.listing() if p.get("kind") == "ing"]
        return lst[0]["id"] if lst else None

    def mode(self):
        """auto = ta voix, et la voix Windows pour ce que tu n'as pas enregistre ; mine = ta voix seulement ; tts = voix Windows seulement."""
        m = self.voice.cfg.get("ingVoice", "auto")
        return m if m in ("auto", "mine", "tts") else "auto"

    def can_speak(self):
        return bool(self.pid()) or (self.mode() != "mine" and bool(self.tts) and self.tts.available() and self.voice.cfg.get("ingOn"))

    def to_text(self, keys):
        """Cles -> phrase naturelle pour la voix de synthese (variantes au hasard, ponctuation)."""
        import random
        out = []
        for k in keys:
            if k.startswith("#"):
                t = k[1:]
            else:
                alt = TTS_ALT.get(k)
                if alt:                                                # jamais la meme variante deux fois de suite
                    prev = self.st.setdefault("altLast", {}).get(k)
                    t = random.choice([a for a in alt if a != prev] or alt)
                    self.st["altLast"][k] = t
                t = t if alt else TTS_FIX.get(k, self.texts.get(k) or (k[3:] if k.startswith("i_x") else ""))
            t = t.strip()
            if not t:
                continue
            seg = t[0].isupper() or k in ("i_l_environ", "i_l_rentre_au_tour", "i_l_avec")     # debut d'un morceau de phrase
            if out and seg and not out[-1].endswith((".", "!", "?", ",", ":")):
                out[-1] += ","
            if out and out[-1].endswith(",") and len(t) > 1 and t[0].isupper() and not t.split()[0].isupper():
                t = t[0].lower() + t[1:]                               # « …, tu reprends » (sigles gardes : TC, ABS)
            out.append(t)
        s = naturel(" ".join(out).replace(" ,", ","))
        return s + ("" if s.endswith((".", "!", "?")) else ".")

    def has_voice(self, pid, keys):
        """Toutes les cles ont un enregistrement (mot ou phrase) dans ta voix ? (meme parcours que Voice.clips)"""
        if any(k.startswith("#") for k in keys):
            return False
        from analysis import phrase_key
        d, i, n = self.voice.pdir(pid), 0, len(keys)
        while i < n:
            for j in range(n, i + 1, -1):
                if os.path.isfile(os.path.join(d, phrase_key(keys[i:j]) + ".wav")):
                    i = j
                    break
            else:
                if not os.path.isfile(os.path.join(d, keys[i] + ".wav")) and not os.path.isfile(os.path.join(d, keys[i] + "__v2.wav")):
                    return False
                i += 1
        return True

    def speaking(self):
        return self.voice.playing or bool(self.tts and self.tts.speaking)

    def match(self, text):
        t, best, bl = norm(text), None, 0
        for q in self.cat.get("questions", []):
            for s in q.get("says", []):
                n = norm(s)
                if n and n in t and len(n) > bl:
                    best, bl = q["id"], len(n)
        return best

    def say(self, keys, pid=None, prio=2):
        pid = pid or self.pid()
        if not keys:
            return 0
        if self.st["muted"] and prio < 4 and keys[0] not in ("i_m_reparle",):
            return 0
        m = self.mode()
        if len(keys) == 1 and keys[0] in SPOT_KEYS:          # spotter : instantane (son pret d'avance, coupe le reste)
            f = None
            if pid and m != "tts":
                f = self.voice.pick(self.voice.pdir(pid), keys[0])
            if not f and m != "mine" and self.tts:
                f = self.tts.spot_file(keys[0])
            if f:
                from tts import play_now, wav_dur
                play_now(f)
                self.sub = {"id": self.sub["id"] + 1, "text": self.texts.get(keys[0], ""), "t": time.time(), "prio": prio, "spot": wav_dur(f) or 1.0, "start": time.time()}
                return 1
        self.st["lastSaid"] = keys
        txt = self.to_text(keys)                     # meme phrase pour la voix et pour le sous-titre (overlay radio)
        n, own = 0, False
        if any(k.startswith("#") for k in keys) and self.tts and self.tts.available():     # phrase libre (briefing...) : voix Windows
            n = 1 if self.tts.say(txt) else 0
        elif pid and m != "tts" and (m == "mine" or self.has_voice(pid, keys)):
            n = self.voice.say(pid, keys)
            own = bool(n)
            if not n and m == "mine":
                self.heard = "(aucun enregistrement de ta voix pour : %s)" % " ".join(k for k in keys[:6] if not k.startswith("#"))
            if not n and m != "mine" and self.tts and self.tts.say(txt):
                n = 1
        elif m != "mine" and self.tts and self.tts.say(txt):      # voix Windows (secours / choix)
            n = 1
        if n and own:                                     # ta voix : sous-titre affiche quand le son demarre (voir subtitle)
            self.sub = {"id": self.sub["id"] + 1, "text": txt, "t": time.time(), "prio": prio, "own": True}
        return n

    def subtitle(self):
        """Overlay radio : la phrase n'est donnee QU'AU MOMENT ou elle est dite (meme debut, meme duree que le son)."""
        now, S, T = time.time(), self.sub, self.tts
        out = None
        if S.get("spot") and now - S["start"] < S["spot"] + 0.2:                          # annonce du spotter
            out = {"id": "s%d" % S["id"], "text": S["text"], "elapsed": now - S["start"], "dur": S["spot"], "speaking": True}
        elif T and T.playing and T.cur:                                                   # voix de synthese
            out = {"id": "t%d" % T.cur_id, "text": T.cur, "elapsed": now - T.cur_t, "dur": T.cur_dur, "speaking": True}
        elif S.get("own") and self.voice.playing:                                         # ta voix
            S.setdefault("start", now)
            out = {"id": "v%d" % S["id"], "text": S["text"], "elapsed": now - S["start"], "dur": None, "speaking": True}
        if out:
            self.sub_last = dict(out, speaking=False)
            return out
        L = dict(getattr(self, "sub_last", None) or {"id": "", "text": ""})
        L["speaking"] = False
        return L

    def game_cmd(self, t):
        """« ferme raceroom », « lance assetto corsa rally » -> ferme / lance le jeu sur le PC."""
        t = norm(t)
        w = t.split(" ", 1)
        if len(w) < 2:
            return False
        verb, name = w[0], w[1].strip()
        op = "open" if verb in [norm(x) for x in GAME_OPEN] else "close" if verb in [norm(x) for x in GAME_CLOSE] else None
        if not op:
            return False
        name = re.sub(r"^(le|la|les|l|du|de)\s+", "", name)
        key = next((k for k, (names, _) in GAMES_VOICE.items() if name in [norm(n) for n in names]), None)
        if not key:                                    # mots manquants ou mal entendus : le jeu dont on reconnait le plus de mots
            tw = set(name.replace("rallye", "rally").split())
            best = (0, 0, None)
            for k, (names, _) in GAMES_VOICE.items():
                for n in names:
                    aw = set(norm(n).replace("rallye", "rally").split())
                    hit = len(tw & aw)
                    if hit and (hit / len(aw), hit) > best[:2]:
                        best = (hit / len(aw), hit, k)
            key = best[2] if best[0] >= 0.5 else None
        if not key or not getattr(self, "on_act", None):
            if op:
                self.say(["i_m_jeu_inconnu"], prio=4)
            return bool(op)
        self.say(["i_m_jeu_ouvre" if op == "open" else "i_m_jeu_ferme"], prio=4)
        try:
            self.on_act("game_%s:%s" % (op, key))
        except Exception:
            pass
        return True

    def dash_cmd(self, t):
        """« page trois », « dash delta », « écran classement », « dash dirt rally » (liste perso) -> change l'ecran du dash."""
        t = norm(t)
        act = None
        w = t.split()
        if len(w) >= 2 and w[0] == "page":
            n = NUM_WORDS.get(w[1]) or (int(w[1]) if w[1].isdigit() else None)
            act = "page_set:%d" % n if n else "page_next" if w[1].startswith("suiv") else "page_prev" if w[1].startswith("prec") else None
        elif w and w[0] in ("dash", "ecran", "affiche"):
            name = " ".join(w[1:])
            if name in ("auto", "principal"):
                act = "page_set:1"
            elif name in DASH_AUTO:
                act = "page_ref:" + DASH_AUTO[name]
            else:
                fav = next((f for f in (self.voice.cfg.get("ingDashes") or []) if norm(f["say"]) == name), None)
                if fav:
                    act = "dash_auto" if fav["id"] == "auto" else "dash:" + fav["id"]
        if not act or not getattr(self, "on_act", None):
            return False
        try:
            self.on_act(act)
        except Exception:
            return False
        self.say(["i_m_recu"], prio=4)
        return True

    def radio_cmd(self, t):
        """« lance la radio », « radio reggae », « mets le son à 70 pour cent »... (radio.py) ; aussi « capture d'écran »"""
        cap = getattr(self, "capture", None)
        if cap and re.search(r"\bcapture\b|photo de l.?ecran", norm(t)):
            ok = False
            try:
                ok = cap()
            except Exception:
                ok = False
            self.say(["#" + ("Capture faite." if ok else "Capture impossible.")], prio=4)
            return True
        r = getattr(self, "radio", None)
        if not r:
            return False
        try:
            txt = r.cmd(t)
        except Exception:
            txt = None
        if not txt:
            return False
        self.say(["#" + txt], prio=4)
        return True

    def ask(self, text):
        """Texte reconnu (ou tape) -> reponse dite. Renvoie la question comprise."""
        if self.dash_cmd(text) or self.radio_cmd(text) or self.game_cmd(text):       # aussi depuis le champ « Lui demander »
            return "dash"
        qid = self.match(text)
        keys = answer(qid, self.D, self.st) if qid else ["i_m_pas_compris"]
        if qid == "coach":                                   # debrief : ou je perds du temps, virage par virage
            keys = ["#" + (self.coach.advice() if self.coach else "Coach indisponible")]
        if qid == "mute":
            self.say(keys, prio=4)
            self.st["muted"] = True
        elif qid == "unmute":
            self.st["muted"] = False
            self.say(keys, prio=4)
        else:
            self.say(keys, prio=4)
        return qid

    # ---------------------------------------------------------------- en course
    def tick(self, d):
        if os.environ.get("RSIM_LITE"):                   # leger : micro ouvert seulement pour les macros vocales
            macro_on = bool(self.macros and self.macros.enabled())
            if not macro_on:
                if self.on:
                    self.stop()
                return
            if not self.on and not self.busy and time.time() >= self.retry:
                self.start()
            return
        return self._tick(d)

    def _tick(self, d):
        """Chaque trame : messages automatiques + ecoute du micro tant que l'ingenieur est active."""
        self.D = d
        self._track(d)
        if self.coach:
            try:
                self.coach.feed(d)
            except Exception:
                pass
        if self.tts and self.mode() != "mine" and time.time() > getattr(self, "spot_chk", 0):   # sons du spotter prets d'avance
            self.spot_chk = time.time() + 5
            self.tts.cache_spot({k: self.texts.get(k) or k for k in SPOT_KEYS})
        pid = self.pid()
        macro_on = bool(self.macros and self.macros.enabled())      # l'ecoute sert aussi aux macros, meme sans voix d'ingenieur
        if (not self.can_speak() and not macro_on) or not d.get("connected", True):
            if self.on:
                self.stop()
            return
        if not self.on and not self.busy and time.time() >= self.retry:
            self.start()
        self._session(d)
        if self.voice.cfg.get("ingAuto", True):
            msgs = sorted(self.watch(d), key=lambda m: -m[0])
            for prio, keys in msgs[:2]:
                if prio >= 3 or not self.speaking():
                    self.say(keys, pid, prio)

    def idle(self):
        """Pas de jeu lance : on garde l'ecoute (« tom lance raceroom »), sans messages automatiques."""
        macro_on = bool(self.macros and self.macros.enabled())
        if not self.can_speak() and not macro_on:
            if self.on:
                self.stop()
            return
        if not self.on and not self.busy and time.time() >= self.retry:
            self.start()

    def _session(self, d):
        """Nouvelle seance (jeu / circuit / voiture / type, ou tour remis a zero) -> briefing apres 4 s de donnees stables."""
        S, now = self.ses, time.time()
        key = "%s|%s|%s|%s" % (d.get("game"), d.get("track"), d.get("car"), d.get("sessionType"))
        lap = d.get("lap") or 0
        if key != S["key"] or (S["lap"] is not None and lap < S["lap"] and lap <= 1):
            S.update(key=key, since=now, done=False)
        S["lap"] = lap
        self.st["briefItems"] = self.voice.cfg.get("ingBriefItems") or {}
        if S["done"] or d.get("paused") or now - S["since"] < 4 or not self.voice.cfg.get("ingBrief", True):
            return
        S["done"] = True
        if now - S["recent"].get(key, 0) < 600 and lap > 1:            # meme seance retrouvee (alt-tab, reconnexion) : pas de 2e briefing
            return
        S["recent"][key] = now
        self.brief()

    def brief(self, force=False):
        mk = "%s|%s|%s" % (self.D.get("game"), self.D.get("track"), self.D.get("car"))
        t = brief_text(self.D, self.voice.cfg.get("ingBriefItems") or {}, self.mem.get(mk))
        empty = not t
        if empty and force:
            t = "Aucune séance en cours. Lance une séance et je te fais le briefing"
        self.ses["text"] = t
        if t and (force or self.can_speak()):
            ks, pid = (["i_b_aucune"] if empty else brief_keys(self.D, self.voice.cfg.get("ingBriefItems") or {}, self.mem.get(mk))), self.pid()
            if ks and pid and self.mode() != "tts" and self.has_voice(pid, ks):          # tout est enregistre : ta voix
                self.say(ks, prio=4 if force else 3)
            else:
                self.say(["#" + t], prio=4 if force else 3)
        return t

    def _track(self, d):
        """Historique pour les questions : temps des tours, vitesse de pointe, ecarts au tour precedent."""
        T, lap = self.track, d.get("lap")
        sp = d.get("speed") or 0
        T["topLap"] = max(T["topLap"], sp)
        mk = "%s|%s|%s" % (d.get("game"), d.get("track"), d.get("car"))
        self.st["mem"] = self.mem.get(mk) or {}
        if lap != T["lap"]:
            self._remember(d, mk, T["lap"], lap)
            if T["lap"] is not None and lap and (d.get("last") or 0) > 0 and (not T["laps"] or T["laps"][-1] != d["last"]):
                T["laps"] = (T["laps"] + [d["last"]])[-20:]
            if T["lap"] is not None and (lap or 0) < (T["lap"] or 0):      # nouvelle session
                T["laps"], T["top"] = [], 0.0
            I = info(d)
            self.st["gapsLap"] = {"gapAhead": I["gapAhead"], "gapBehind": I["gapBehind"]}
            T["lap"], T["topLap"] = lap, sp
        T["top"] = max(T["top"], T["topLap"])
        self.st["laps"], self.st["top"] = T["laps"], round(T["top"])

    def _remember(self, d, mk, prev, lap):
        """Fin de tour : conso reelle + temps au tour types memorises (pour l'essence de la prochaine qualif / course)."""
        fuel, fa = d.get("fuel") or 0, self.fuel_at
        self.fuel_at = (lap, fuel) if fuel > 0 else None
        if prev is None or not lap or lap != (prev or 0) + 1 or not d.get("track"):
            return
        m = self.mem.setdefault(mk, {})
        used = (fa[1] - fuel) if fa and fa[0] == prev else 0
        fpl = d.get("fuelPerLap") or 0
        if fpl <= 0 and 0.2 < used < 30 and not d.get("inPit"):
            fpl = used
        if 0 < fpl < 30:
            m["fpl"] = round(fpl if not m.get("fpl") else m["fpl"] * 0.7 + fpl * 0.3, 3)
        lt = d.get("last") or 0
        if lt > 20 and (not m.get("lap") or lt < m["lap"] * 1.08):          # tour propre (pas un tour de sortie ou avec erreur)
            m["lap"] = round(lt if not m.get("lap") else min(m["lap"] * 0.7 + lt * 0.3, max(lt, m["lap"] * 0.97)), 3)
        m["t"] = int(time.time())
        try:
            with open(self.mem_f, "w", encoding="utf-8") as f:
                json.dump(self.mem, f, ensure_ascii=False)
        except Exception:
            pass

    def model_dir(self):
        tools = os.path.join(self.base, "tools")
        if os.path.isdir(tools):
            for fn in sorted(os.listdir(tools)):
                if fn.lower().startswith("vosk-model") and os.path.isdir(os.path.join(tools, fn)):
                    return os.path.join(tools, fn)
        return None

    def _fail(self, msg, wait=20):
        """Demarrage impossible : on garde le message et on reessaie plus tard (les messages automatiques marchent quand meme)."""
        self.on, self.status, self.retry = False, msg, time.time() + wait

    def _install(self, what):
        """Installe Vosk (pip) ou le modele francais (40 Mo) en arriere-plan, une seule fois."""
        try:
            if what == "vosk":
                self.status = "Installation de Vosk (reconnaissance vocale)…"
                subprocess.run([sys.executable, "-m", "pip", "install", "--quiet", "vosk"], capture_output=True,
                               stdin=subprocess.DEVNULL, creationflags=0x08000000 if sys.platform == "win32" else 0, timeout=600)
                import importlib
                importlib.invalidate_caches()
            else:
                import tempfile
                import urllib.request
                import zipfile
                self.status = "Téléchargement du modèle vocal français (40 Mo)…"
                tools = os.path.join(self.base, "tools")
                os.makedirs(tools, exist_ok=True)
                tmp = os.path.join(tempfile.gettempdir(), "vosk-fr.zip")
                urllib.request.urlretrieve(MODEL_URL, tmp)
                with zipfile.ZipFile(tmp) as z:
                    z.extractall(tools)
            self.status = "Installé : démarrage de l'écoute…"
        except Exception as e:
            self.status = "Installation impossible (%s)" % e
        finally:
            self.busy, self.retry = False, time.time() + 3

    def start(self):
        self.on = True
        try:
            import vosk
        except Exception:
            if getattr(sys, "frozen", False):
                return self._fail("Vosk absent de cette version de RSIM.exe : lance start.bat (ou reconstruis avec build_exe.bat)", 3600)
            self.on, self.busy = False, True
            threading.Thread(target=self._install, args=("vosk",), daemon=True).start()
            return
        md = self.model_dir()
        if not md:
            self.on, self.busy = False, True
            threading.Thread(target=self._install, args=("model",), daemon=True).start()
            return
        if not self.mic:
            return self._fail("Pas de micro : seuls les messages automatiques marchent")
        vosk.SetLogLevel(-1)
        phrases = {s.lower() for q in self.cat.get("questions", []) for s in q.get("says", [])}
        wk = self.wake_raw()
        phrases |= dash_phrases(self.voice.cfg.get("ingDashes") or []) | game_phrases()
        phrases |= {"capture", "capture d'écran", "capture d'ecran", "fais une capture", "prends une capture", "photo de l'écran"}
        if getattr(self, "radio", None):                                                         # « lance la radio reggae », « son à soixante-dix pour cent »
            try:
                import radio as _radio
                phrases |= _radio.phrases(self.radio)
            except Exception:
                pass
        oc = {"play", "plaie", "écoute", "écoute moi", "à l'écoute", "ouvre le micro", "micro ouvert", "go", "pause", "stop", "coupe le micro", "repos", "silence radio"}
        grammar = sorted(phrases | {wk} | {wk + " " + s for s in phrases | oc})        # « ingénieur chrono » dit d'une traite
        if self.macros:                                                                         # « tc plus deux », « démarrage »...
            mg = set(self.macros.grammar())
            grammar = sorted(set(grammar) | mg | {wk + " " + s for s in mg})
        try:
            self.rec = vosk.KaldiRecognizer(vosk.Model(md), 16000, json.dumps(grammar + ["[unk]"], ensure_ascii=False))
        except Exception as e:
            return self._fail("Vosk : %s" % e)
        try:
            self.rec.SetWords(True)                                  # confiance par mot (filtre des macros)
        except Exception:
            pass
        self.mic.pref = self.voice.cfg.get("micName", "")
        self.mic.err = ""
        if self._audio not in self.mic.listeners:      # une seule ecoute (sinon le son arrive en double et tout est dit 2-3 fois)
            self.mic.listeners.append(self._audio)
            self.mic.acquire()
        self.gen = getattr(self, "gen", 0) + 1          # l'ancien fil d'ecoute (arret / relance rapide) s'arrete de lui-meme
        try:
            while True:
                self.q.get_nowait()
        except Exception:
            pass
        threading.Thread(target=self._work, args=(self.gen,), daemon=True).start()
        self.status = "j'écoute : dis « Ingénieur… » puis ta question"

    def stop(self):
        if not self.on:
            return
        self.on = False
        if self.mic and self._audio in self.mic.listeners:
            self.mic.listeners.remove(self._audio)
            self.mic.release()
        self.status = "arrêté"

    def _audio(self, t, buf, fmt):
        try:
            self.q.put_nowait((buf, fmt))
        except queue.Full:
            pass

    def _work(self, gen=None):
        from analysis import Learner
        rec = self.rec
        while self.on and (gen is None or gen == getattr(self, "gen", gen)):
            try:
                buf, fmt = self.q.get(timeout=0.5)
            except queue.Empty:
                continue
            if self.speaking():                        # on ne s'ecoute pas soi-meme (haut-parleurs)
                continue
            try:
                if rec.AcceptWaveform(Learner.to16k(buf, fmt)):
                    res = json.loads(rec.Result())
                    cf = [w.get("conf", 1.0) for w in res.get("result", []) if "conf" in w]
                    self.hear(res.get("text", ""), sum(cf) / len(cf) if cf else 1.0)
            except Exception as e:
                self.status = "erreur Vosk : %s" % e

    def hear(self, text, conf=1.0):
        t = norm(text)
        if not t:
            return
        if os.environ.get("RSIM_LITE"):                   # leger : seulement les macros (« tc plus deux », « phares »...)
            m = self.macros
            if m and m.enabled():
                w = self.WAKE
                if m.need_wake() and w not in t:
                    return
                if m.handle(t.split(w, 1)[1].strip() if w in t else t, conf):
                    self.heard = text
                    now_ = time.time()                     # sous-titre a l'ecran : ce que tu as dit (2,5 s)
                    self.sub = {"id": self.sub.get("id", 0) + 1, "text": "🎙 « %s »" % text, "t": now_, "prio": 2, "spot": 2.5, "start": now_}
            return
        now = time.time()
        m = self.macros
        if self.WAKE in t:                                     # « tom play » / « tom pause » : micro ouvert (plus besoin du mot d'appel)
            rest = t.split(self.WAKE, 1)[1].strip()
            if rest in OPEN_ON or rest in OPEN_OFF:
                self.open = rest in OPEN_ON
                self.heard = text
                print("  > Ingénieur : micro %s" % ("ouvert (play)" if self.open else "en pause"))
                self.say(["#Je t'écoute." if self.open else "#Micro en pause."], prio=4)
                return
        if getattr(self, "open", False) and self.WAKE not in t:   # micro ouvert : tout ce qui est reconnu est une commande
            if m and m.enabled() and m.handle(t, conf):
                self.heard = text
                return
            if self.dash_cmd(t) or self.radio_cmd(t) or self.game_cmd(t):
                self.heard = text
                return
            if self.match(t):
                self.heard = text
                print("  > Ingénieur entend :", text)
                self.ask(t)
            return                                             # bruit / phrase inconnue : on ne dit rien
        if m and m.enabled():                                  # commandes vocales -> macros clavier (avant les questions)
            wake = self.WAKE in t
            rest = t.split(self.WAKE, 1)[1].strip() if wake else t
            if (wake or now < self.armed or not m.need_wake()) and rest and m.handle(rest, conf):
                self.heard, self.armed = text, 0
                return
        if self.WAKE in t:
            rest = t.split(self.WAKE, 1)[1].strip()
            self.heard = text
            print("  > Ingénieur entend :", text)
            if rest and (self.dash_cmd(rest) or self.radio_cmd(rest) or self.game_cmd(rest)):
                return
            if rest and self.match(rest):
                self.ask(rest)
            else:
                self.armed = now + 6                   # « Ingenieur ? » ... la question juste apres
            return
        if now < self.armed:
            self.heard = text
            self.armed = 0
            if not self.dash_cmd(t) and not self.radio_cmd(t) and not self.game_cmd(t):
                self.ask(t)

    def state(self):
        st = self.status
        if self.mic and self.mic.err and self.on:
            st = "Micro indisponible : %s" % self.mic.err
        elif self.voice.cfg.get("ingOn") and not self.pid() and not self.can_speak():
            st = "Aucune voix d'ingénieur : enregistre ta voix (mode GT3) ou choisis la voix Windows ci-dessous"
        if time.time() > getattr(self, "mics_t", 0):                          # liste des micros : rafraichie toutes les 10 s
            try:
                from capture import list_mics
                self.mics_l = list_mics()
            except Exception:
                self.mics_l = []
            self.mics_t = time.time() + 10
        mics = getattr(self, "mics_l", [])
        return {"on": bool(self.voice.cfg.get("ingOn")), "auto": bool(self.voice.cfg.get("ingAuto", True)), "pid": self.pid(),
                "listening": self.on and bool(self.rec) and not (self.mic and self.mic.err), "status": st, "heard": self.heard,
                "muted": self.st["muted"], "mics": mics, "mic": self.voice.cfg.get("micName", ""), "micUsed": getattr(self.mic, "used", ""),
                "voiceMode": self.mode(), "wake": self.wake_raw(), "open": bool(getattr(self, "open", False)) and self.on, "volume": float(self.voice.cfg.get("ingVolume", 1.0) or 1.0), "dashes": self.voice.cfg.get("ingDashes") or [], "brief": bool(self.voice.cfg.get("ingBrief", True)), "briefItems": dict(BRIEF_DEFAULT, **(self.voice.cfg.get("ingBriefItems") or {})),
                "briefLabels": BRIEF_ITEMS, "briefText": self.ses.get("text", ""), "session": self.D.get("sessionName") or "", "tts": self.tts.state() if self.tts else {"available": False}}
