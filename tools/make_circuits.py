# Genere web/circuits.json : circuits / rallyes officiels de chaque jeu (sans mods), pour l'onglet Entrainement.
# Noms seulement (aucune image, aucun fichier du jeu). w = article Wikipedia francais (photo chargee par le telephone).
# Sources : traxion.gg, onlineracedriver.com, coachdaveacademy.com, ea.com (listes officielles, dec. 2026).
import json
import os

T = lambda n, w=None, *a: {"n": n, **({"w": w} if w else {}), **({"a": list(a)} if a else {})}

SPA = T("Spa-Francorchamps", "Circuit de Spa-Francorchamps", "spa")
MONZA = T("Monza", "Autodromo national de Monza", "monza")
IMOLA = T("Imola", "Autodromo Enzo e Dino Ferrari", "imola")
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
INTER = T("Interlagos", "Autódromo José Carlos Pace", "interlagos")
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
        T("Oschersleben", "Motorsport Arena Oschersleben", "oschersleben"), T("Ningbo", None, "ningbo"), T("Nogaro", "Circuit Paul-Armagnac", "nogaro"),
        NOS, T("Norisring", "Norisring", "norisring"), NUR, PR, T("RaceRoom Hillclimb", None, "hillclimb"), RBR, RAM,
        T("Sachsenring", "Sachsenring", "sachsenring"), T("Salzburgring", "Salzburgring", "salzburg"), T("Scandinavian Raceway", "Anderstorp Raceway", "scandinavian", "anderstorp"),
        T("Shanghai", "Circuit international de Shanghai", "shanghai"), SIL, T("Slovakia Ring", "Slovakia Ring", "slovakia"),
        T("Sonoma", "Sonoma Raceway", "sonoma"), SUZ, T("Assen", "TT Circuit Assen", "assen"), T("Motegi", "Twin Ring Motegi", "motegi"),
        T("Våler", None, "valer"), WG, LAG, T("Zhejiang", None, "zhejiang"), T("Zhuhai", "Circuit international de Zhuhai", "zhuhai")]},
    "AC EVO": {"disc": "gt3", "tracks": [
        IMOLA, BH, SPA, COTA, DON, FUJI, KYA, LAG, BAT, RBR, SUZ, NOS, NUR, OUL, ATL, MONZA, WG, PR, SEB]},
    "AC Rally": {"disc": "rally", "tracks": [
        T("Alsace · Vallée de Munster", None, "munster"), T("Alsace · Saverne", None, "saverne"), T("Grèce · Elatia", None, "elatia", "zeli"),
        T("Grèce · Loutraki", None, "loutraki", "theodori"), T("Monte-Carlo · Col de Turini", None, "turini", "bollene", "peira"),
        T("Monte-Carlo · Sisteron", None, "sisteron", "geniez", "mezien"), T("Pays de Galles · Hafren North", None, "hafren_north", "cwmbiga", "fedw", "banc_gwyn"),
        T("Pays de Galles · Hafren South", None, "hafren_south", "bidno", "severn"), T("Livigno (glace)", None, "livigno")]},
    "EA WRC": {"disc": "rally", "tracks": [
        T("Monte-Carlo", "Rallye Monte-Carlo", "monte"), T("Suède", "Rallye de Suède", "sweden", "suede"), T("Mexique", "Rallye du Mexique", "mexico", "mexique"),
        T("Croatie", "Rallye de Croatie", "croatia", "croatie"), T("Portugal", "Rallye du Portugal", "portugal"), T("Italie (Sardaigne)", "Rallye d'Italie", "sardegna", "italy", "italie"),
        T("Kenya (Safari)", "Safari Rally", "kenya", "safari"), T("Estonie", "Rallye d'Estonie", "estonia"), T("Finlande", "Rallye de Finlande", "finland"),
        T("Grèce (Acropole)", "Rallye de l'Acropole", "greece", "acropolis"), T("Chili", "Rallye du Chili", "chile"), T("Japon", "Rallye du Japon", "japan"),
        T("Europe centrale", "Central European Rally", "central"), T("Pologne", "Rallye de Pologne", "poland"), T("Lettonie", None, "latvia"),
        T("Océanie (fictif)", None, "oceania"), T("Ibérie (fictif)", None, "iberia"), T("Scandia (fictif)", None, "scandia"),
        T("Pacifico (fictif)", None, "pacifico"), T("Mediterraneo (fictif)", None, "mediterraneo")]},
    "DiRT Rally 2.0": {"disc": "rally", "tracks": [
        T("Argentine", None, "argentina"), T("Australie", None, "australia"), T("Nouvelle-Zélande", None, "new_zealand"), T("Pologne", None, "poland"),
        T("Espagne", None, "spain"), T("USA (Nouvelle-Angleterre)", None, "usa", "new_england"), T("Monte-Carlo", None, "monte"), T("Suède", None, "sweden"),
        T("Pays de Galles", None, "wales"), T("Grèce", None, "greece"), T("Finlande", None, "finland"), T("Allemagne", None, "germany"), T("Écosse", None, "scotland")]},
}

out = {"v": 1, "made": "2026-12-07", "games": GAMES}
p = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "web", "circuits.json")
json.dump(out, open(p, "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))
print("ok", sum(len(g["tracks"]) for g in GAMES.values()))
