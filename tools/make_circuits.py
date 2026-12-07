# Genere web/circuits.json : circuits / rallyes officiels de chaque jeu (sans mods), pour l'onglet Entrainement.
# Noms seulement (aucune image, aucun fichier du jeu). w = article Wikipedia francais (photo chargee par le telephone).
# Sources : traxion.gg, onlineracedriver.com, coachdaveacademy.com, ea.com (listes officielles, dec. 2026).
import json
import os

T = lambda n, w=None, *a: {"n": n, **({"w": w} if w else {}), **({"a": list(a)} if a else {})}

SPA = T("Spa-Francorchamps", "Circuit de Spa-Francorchamps", "spa")
MONZA = T("Monza", "Autodromo national de Monza", "monza")
IMOLA = T("Imola", "Autodromo Enzo e Dino Ferrari", "imola", "enzo_e_dino")
BH = T("Brands Hatch", "Brands Hatch", "brands")
NUR = T("Nürburgring GP", "Nürburgring", "nurburgring", "nuerburgring")
NOS = T("Nürburgring Nordschleife", "Nordschleife", "nordschleife")
SIL = T("Silverstone", "Circuit de Silverstone", "silverstone")
ZAN = T("Zandvoort", "Circuit de Zandvoort", "zandvoort")
BAR = T("Barcelona-Catalunya", "Circuit de Barcelone-Catalogne", "barcelona", "catalunya")
RBR = T("Red Bull Ring", "Red Bull Ring", "red_bull", "spielberg")
LAG = T("Laguna Seca", "WeatherTech Raceway Laguna Seca", "laguna")
BAT = T("Mount Panorama (Bathurst)", "Circuit de Mount Panorama", "bathurst", "panorama")
SUZ = T("Suzuka", "Circuit de Suzuka", "suzuka")
KYA = T("Kyalami", "Circuit de Kyalami", "kyalami")
DON = T("Donington Park", "Donington Park", "donington")
OUL = T("Oulton Park", "Oulton Park", "oulton")
WG = T("Watkins Glen", "Watkins Glen International", "watkins")
COTA = T("Circuit of the Americas", "Circuit des Amériques", "americas", "cota")
INDY = T("Indianapolis", "Indianapolis Motor Speedway", "indianapolis", "indy")
PR = T("Paul Ricard", "Circuit Paul-Ricard", "paul_ricard", "ricard", "castellet")
SEB = T("Sebring", "Sebring International Raceway", "sebring")
FUJI = T("Fuji Speedway", "Fuji Speedway", "fuji")
LEMANS = T("Le Mans (La Sarthe)", "Circuit de la Sarthe", "le_mans", "sarthe")
PORT = T("Portimão (Algarve)", "Autódromo Internacional do Algarve", "portimao", "algarve")
INTER = T("Interlagos", "Autódromo José Carlos Pace", "interlagos", "jose_carlos_pace")
ATL = T("Road Atlanta", "Road Atlanta", "atlanta")
HUN = T("Hungaroring", "Hungaroring", "hungaroring")
ZOL = T("Zolder", "Circuit Zolder", "zolder")
MIS = T("Misano", "Misano World Circuit Marco Simoncelli", "misano")
VAL = T("Valencia (Ricardo Tormo)", "Circuit Ricardo Tormo", "valencia", "tormo")
HOCK = T("Hockenheim", "Hockenheimring", "hockenheim")
DAY = T("Daytona", "Daytona International Speedway", "daytona")
RAM = T("Road America", "Road America", "road_america")

GAMES = {
    "Assetto Corsa": {"disc": "gt3", "tracks": [
        T("Magione", "Autodromo dell'Umbria", "magione"), IMOLA, T("Mugello", "Circuit du Mugello", "mugello"), MONZA,
        T("Vallelunga", "Autodromo Vallelunga Piero Taruffi", "vallelunga"), T("Black Cat County", None, "black_cat"),
        SPA, ZAN, T("Drag Strip", None, "drag"), T("Drift", None, "drift"), T("Highlands", None, "highlands"), LAG, NUR, SIL,
        T("Trento-Bondone", None, "trento", "bondone"), NOS, BAR, BH, RBR]},
    "ACC": {"disc": "gt3", "tracks": [
        BAR, BH, HUN, MIS, MONZA, NUR, PR, SIL, SPA, ZAN, ZOL, T("Snetterton", "Snetterton Circuit", "snetterton"), OUL, DON,
        KYA, SUZ, LAG, BAT, IMOLA, VAL, RBR, NOS, WG, COTA, INDY]},
    "Le Mans Ultimate": {"disc": "gt3", "tracks": [
        LEMANS, SPA, MONZA, FUJI, SEB, PORT, T("Bahreïn", "Circuit international de Sakhir", "bahrain", "sakhir"),
        T("Lusail (Qatar)", "Circuit international de Losail", "lusail", "losail", "qatar"), INTER, IMOLA, COTA, SIL, BAR, PR]},
    "Automobilista 2": {"disc": "gt3", "tracks": [
        T("Adelaide", "Circuit urbain d'Adélaïde", "adelaide"), T("Ascurra", None, "ascurra"), T("Auto Club Speedway", "Auto Club Speedway", "auto_club", "fontana"),
        T("Termas de Río Hondo", "Autódromo Termas de Río Hondo", "rio_hondo"), T("Azure Circuit", None, "azure"), BAT, BH,
        T("Brasília", None, "brasilia"), T("Buenos Aires", "Autódromo Juan y Oscar Gálvez", "buenos_aires"), T("Buskerud", None, "buskerud"),
        T("Cadwell Park", "Cadwell Park", "cadwell"), T("Campo Grande", None, "campo_grande"),
        T("Canadian Tire Motorsport Park", "Canadian Tire Motorsport Park", "mosport", "canadian_tire"), T("Cascais (Estoril)", "Circuit d'Estoril", "cascais", "estoril"),
        T("Cascavel", None, "cascavel"), BAR, T("Cleveland", None, "cleveland"), T("Córdoba", None, "cordoba"), T("Curitiba", None, "curitiba"),
        T("Curvelo", None, "curvelo"), DAY, DON, T("Gateway (WWT Raceway)", "World Wide Technology Raceway", "gateway"),
        T("Goiânia", None, "goiania"), T("Granja Viana", None, "granja"), T("Guaporé", None, "guapore"), HOCK, T("Ibarra", None, "ibarra"),
        IMOLA, INDY, INTER, T("Jacarepaguá", "Autódromo Internacional Nelson Piquet (Rio de Janeiro)", "jacarepagua"),
        T("Jerez", "Circuit de Jerez", "jerez"), SUZ, KYA, LAG, LEMANS, T("Londrina", None, "londrina"),
        T("Long Beach", "Circuit urbain de Long Beach", "long_beach"), T("Montréal", "Circuit Gilles-Villeneuve", "montreal"), MONZA, NUR, NOS,
        T("Ortona", None, "ortona"), OUL, RAM, ATL, T("Salvador", None, "salvador"), T("Santa Cruz do Sul", None, "santa_cruz"), SEB, SIL,
        T("Snetterton", "Snetterton Circuit", "snetterton"), SPA, T("Speedland", None, "speedland"), RBR, T("Tarumã", None, "taruma"),
        T("Tykki", None, "tykki"), T("Velo Città", None, "velo_citta", "velocitta"), T("Velopark", None, "velopark"),
        T("Virginia International Raceway", "Virginia International Raceway", "virginia"), WG]},
    "RaceRoom": {"disc": "gt3", "tracks": [
        T("Lakeview Hillclimb", None, "lakeview"), PORT, T("RaceRoom Raceway", None, "raceroom_raceway"), T("Sepang", "Circuit international de Sepang", "sepang"),
        T("Stowe Circuit", None, "stowe"), T("AVUS", "AVUS", "avus"), T("Autodrom Most", "Autodrom Most", "most"), BAT,
        T("Bilster Berg", "Bilster Berg", "bilster"), BH, T("Brno", "Circuit de Brno", "brno"), T("Chang (Buriram)", "Chang International Circuit", "chang", "buriram"),
        T("Charade", "Circuit de Charade", "charade"), T("Paul-Ville", None, "paul_ville"), ZAN, ZOL, DAY, DON,
        T("Dubai Autodrome", "Dubai Autodrome", "dubai"), T("Estoril", "Circuit d'Estoril", "estoril"), T("Falkenberg", None, "falkenberg"),
        T("Fliegerhorst Diepholz", None, "diepholz"), T("Gelleråsen Arena", None, "gelleras", "karlskoga"), HOCK, HUN, IMOLA, INDY, INTER,
        T("Knutstorp", "Ring Knutstorp", "knutstorp"), T("Lausitzring", "Lausitzring", "lausitz"), T("Macao", "Circuit de Guia", "macau", "macao"),
        T("Mantorp Park", "Mantorp Park", "mantorp"), T("Mid-Ohio", "Mid-Ohio Sports Car Course", "mid_ohio"), MONZA,
        T("Moscow Raceway", "Moscow Raceway", "moscow"), T("MotorLand Aragón", "MotorLand Aragón", "aragon"),
        T("Oschersleben", "Motorsport Arena Oschersleben", "oschersleben"), T("Ningbo", None, "ningbo"), T("Nogaro", "Circuit Paul-Armagnac", "nogaro", "paul_armagnac"),
        NOS, T("Norisring", "Norisring", "norisring"), NUR, PR, T("RaceRoom Hillclimb", None, "hillclimb"), RBR, RAM,
        T("Sachsenring", "Sachsenring", "sachsenring"), T("Salzburgring", "Salzburgring", "salzburg"), T("Scandinavian Raceway", "Anderstorp Raceway", "scandinavian", "anderstorp"),
        T("Shanghai", "Circuit international de Shanghai", "shanghai"), SIL, T("Slovakia Ring", "Slovakia Ring", "slovakia"),
        T("Sonoma", "Sonoma Raceway", "sonoma"), SPA, SUZ, T("Assen", "TT Circuit Assen", "assen"), T("Motegi", "Twin Ring Motegi", "motegi"),
        T("Våler", None, "valer"), WG, LAG, T("Zhejiang", None, "zhejiang"), T("Zhuhai", "Circuit international de Zhuhai", "zhuhai")]},
    "AC EVO": {"disc": "gt3", "tracks": [
        IMOLA, BH, SPA, COTA, DON, FUJI, KYA, LAG, BAT, RBR, SUZ, NOS, NUR, OUL, ATL, MONZA, WG, PR, SEB]},
    "AC Rally": {"disc": "rally", "tracks": [
        T("Alsace · Vallée de Munster", None, "munster"), T("Alsace · Saverne", None, "saverne"), T("Grèce · Elatia", None, "elatia", "zeli"),
        T("Grèce · Loutraki", None, "loutraki", "theodori"), T("Monte-Carlo · Col de Turini", None, "turini", "bollene", "peira"),
        T("Monte-Carlo · Sisteron", None, "sisteron", "geniez", "mezien"), T("Pays de Galles · Hafren North", None, "hafren_north", "cwmbiga", "fedw", "banc_gwyn"),
        T("Pays de Galles · Hafren South", None, "hafren_south", "bidno", "severn"), T("Livigno (glace)", None, "livigno")]},
}

# RaceRoom : liste officielle (web/catalogue_r3e.json, genere depuis les donnees Sector3) a la place de la liste manuelle
def _n(x):
    import re as _r, unicodedata as _u
    x = _u.normalize("NFD", x.lower())
    return _r.sub(r"[^a-z0-9]+", "_", "".join(c for c in x if _u.category(c) != "Mn")).strip("_")


_r3e = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "web", "catalogue_r3e.json")
if os.path.isfile(_r3e):
    known = {}
    for g in GAMES.values():
        for t in g["tracks"]:
            for a in [_n(t["n"])] + t.get("a", []):
                known.setdefault(a, t)
    known.pop("highlands", None)
    keys = sorted(known, key=len, reverse=True)
    ren = {"Circuit de Pau-Ville": "Pau-Ville", "Autódromo Fernanda Pires da Silva": "Estoril", "Guia Circuit": "Macao",
           "Vålerbanen": "Våler", "Anderstorp Motorbana": "Scandinavian Raceway", "Falkenbergs Motorbana": "Falkenberg"}
    lst, seen = [], set()
    for tr in json.load(open(_r3e, encoding="utf-8"))["tracks"]:
        full = tr["n"]
        base = ren.get(full.split(" - ")[0], full.split(" - ")[0])
        nf = _n(full)
        hit = next((known[k] for k in keys if len(k) > 3 and (k in nf or k in _n(base))), None)
        t = hit or known.setdefault("__" + _n(base), T(base, None, _n(base)))
        if id(t) not in seen:
            seen.add(id(t))
            lst.append(t)
    GAMES["RaceRoom"]["tracks"] = lst


# fictifs : jamais de vue satellite (trace du jeu sur fond noir)
FICTIF = {"black_cat_county", "drag_strip", "drift", "highlands", "azure_circuit", "raceroom_raceway", "lakeview_hillclimb", "stowe_circuit",
          "twin_forest", "genting_highlands", "raceroom_hillclimb", "velo_citta", "tykki", "buskerud", "ortona"}
# demi-hauteur de la vue satellite (km) : le circuit entier tient dans l'image (defaut 1,3 km)
KM = {"nurburgring_nordschleife": 6.5, "le_mans_la_sarthe": 4.2, "spa_francorchamps": 2.2, "mount_panorama_bathurst": 1.6, "daytona": 1.5,
      "road_america": 1.8, "suzuka": 1.5, "silverstone": 1.6, "monza": 1.7, "circuit_of_the_americas": 1.5, "paul_ricard": 1.7, "sebring": 1.6,
      "fuji_speedway": 1.4, "trento_bondone": 4.0, "watkins_glen": 1.4, "indianapolis": 1.4, "auto_club_speedway": 1.2, "bahrein": 1.6,
      "lusail_qatar": 1.4, "interlagos": 1.1, "imola": 1.3, "barcelona_catalunya": 1.3, "hockenheim": 1.3, "nurburgring_gp": 1.2,
      "brands_hatch": 1.0, "laguna_seca": 0.9, "magione": 0.7, "oulton_park": 1.0, "snetterton": 1.0, "donington_park": 1.0,
      "cadwell_park": 1.0, "zolder": 1.1, "zandvoort": 1.1, "mugello": 1.2, "vallelunga": 1.0, "macao": 1.4, "long_beach": 1.0,
      "adelaide": 1.2, "montreal": 1.6, "norisring": 0.7, "avus": 4.5, "salzburgring": 1.2, "knutstorp": 0.7, "falkenberg": 0.7,
      "mantorp_park": 0.8, "gelleraasen_arena": 0.8, "valer": 0.5, "nogaro": 0.8, "charade": 1.2, "scandinavian_raceway": 1.0}


# centre impose quand l'article Wikipedia pointe ailleurs (ex. Nordschleife -> stand du GP)
CENTRE = {"nurburgring_nordschleife": [50.357, 6.966], "le_mans_la_sarthe": [47.925, 0.212]}


def nk(n):
    import unicodedata
    n = unicodedata.normalize("NFD", n.lower())
    n = "".join(c for c in n if unicodedata.category(c) != "Mn")
    import re as _r
    return _r.sub(r"[^a-z0-9]+", "_", n).strip("_")


CIRC, GL = {}, {}
for g, d in GAMES.items():
    ids = []
    for t in d["tracks"]:
        i = nk(t["n"])
        c = CIRC.setdefault(i, {"n": t["n"], "d": d["disc"]})
        if t.get("w") and i not in FICTIF and d["disc"] == "gt3":
            c["w"] = t["w"]
        if t.get("a"):
            c["a"] = sorted(set(c.get("a", []) + t["a"]))
        if i in KM:
            c["km"] = KM[i]
        if i in CENTRE:
            c["c"] = CENTRE[i]
        if i in FICTIF:
            c["f"] = 1
        ids.append(i)
    GL[g] = {"disc": d["disc"], "ids": ids}
out = {"v": 2, "made": "2026-12-07", "circuits": CIRC, "games": GL}
p = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "web", "circuits.json")
json.dump(out, open(p, "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))
print("ok", len(CIRC), "circuits uniques,", sum(len(g["ids"]) for g in GL.values()), "entrees jeu", sum(1 for c in CIRC.values() if c.get("w")), "avec satellite")
