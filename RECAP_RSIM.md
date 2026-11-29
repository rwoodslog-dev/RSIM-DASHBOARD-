# RSIM Dashboard — récap technique & prompt de reprise

> À coller tel quel au début d'une nouvelle conversation (avec Claude ou un autre assistant) pour reprendre le développement.

---

## 1. Prompt de reprise

Tu es mon lead dev sur **RSIM Dashboard**, une appli de sim racing que je développe seul (style SimHub / SimDashboard).
Le PC Windows (dossier `C:\rsim-dash`) fait tourner un **serveur Python sans dépendance** (stdlib) qui lit la télémétrie des jeux et sert des pages web aux téléphones/tablettes en Wi-Fi local (port 8888). Il y a aussi une **appli Android (APK, WebView)** et un **RSIM.exe** (pywebview) côté PC.

Règles de travail :
- Réponses courtes et directes, en français. Pas de théorie, du code.
- Ne donne que les blocs modifiés avec leur emplacement exact, jamais l'appli entière.
- Ne casse aucune fonctionnalité existante (liste ci-dessous). Teste avant de livrer.
- Fichiers perso à ne jamais publier (dépôt public) : voir `.gitignore`.
- Mon matériel : PC Windows, AMD RX 5600 XT, écran 1080p 240 Hz, base Moza R12 V2 + G29 modifié, clavier **AZERTY**. Button box sur **iPad 8 (2160×1620, 4:3)**, dash sur téléphone Android.
- Jeux : AC Rally (principal), Le Mans Ultimate, ACC, Assetto Corsa, AMS2, RaceRoom, AC EVO.

Le détail de l'architecture est dans la suite de ce document.

---

## 2. Architecture

```
Jeu (mémoire partagée)  ─►  telemetry.py (adaptateurs, 60 Hz)  ─►  server.py (State.publish)
                                                                     │  SSE /api/stream (trames JSON)
                                                                     │  WebSocket /ws (actions)
                                                                     ▼
                          Téléphone / tablette : web/live.html (canvas) — dash voiture, button box, télécommande
                          PC : web/hub.html (panneau « Dash ») — gestion dashs, appareils, réglages
Actions (boutons) ─► server.py ─► inputs.py (SendInput clavier/scancodes) ─► jeu
```

### Fichiers Python (racine)
| Fichier | Rôle |
|---|---|
| `server.py` | Serveur HTTP + SSE + WS, `State` (trame courante, profils, assignations), toutes les routes `/api/*`, actions (`key:`, `keydown:`, `keyup:`, `ctr:`, `relaunch_admin`…) |
| `telemetry.py` | Adaptateurs jeux : `AcFamily` (AC / ACC / AC Rally, `acpmf_*`), `LMUNative` (mémoire `LMU_Data` native, sans plugin), `LMU` (ancien plugin rF2), `AMS2`, `R3E`, `Demo`. Ordre : `ADAPTERS = [LMUNative, AcFamily, LMU, AMS2, R3E]`. Anti-faux positifs : signature figée (`dead_pid` / `dead`) → pas de reconnexion tant que les données ne bougent pas |
| `inputs.py` | Envoi de touches (scancodes, combos `LCTRL+NUM1`, `VK_X` = lettre selon disposition AZERTY). Pavé numérique envoyé en VK+scancode (indépendant du Verr. Num). Détection jeu lancé en admin (UIPI) → `BLOCKED`. Contient aussi `Hotkeys` (raccourcis globaux, ex `hotkeys.py`) |
| `shimport.py` | Import des dashs SimHub (`.simhubdash`, `.zip`, `.rar` via unrar-cffi / 7-Zip / WinRAR / tar), polices partagées `simhub/_polices`, classement par jeu (`games`, `gameLabel`, `match`) |
| `recorder.py` | Enregistrement des runs/tours (telemetry/runs, 30 Hz) |
| `analysis.py` | Analyse type RaceData (virages, conseils, carte de la piste + contour enregistré) + classe `TrackMaps` (ex `trackmap.py`) : tracé des circuits appris en roulant (positions de toutes les voitures rangées par distance du tour), `telemetry/circuits/<jeu_circuit>.json`, figé à 97 % |
| `devices.py` | Appareils connectés (`devices.json`) : adresse `/d/<code>`, rôle (dash / box / remote), mode auto/manuel, jeux Steam installés, scan matériel PC (PowerShell CIM) + niveau GPU 1-4 |
| `optimize.py` | Réglages auto des jeux (sauvegarde + restauration) : LMU (Config_DX11.ini + Settings.JSON + synchro touches keyboard.json ↔ box), AC Rally / ACC (GameUserSettings.ini Unreal + menuSettings.json), AC (video.ini), AMS2 (graphicsconfigdx11.xml), RaceRoom (graphics_options.xml). Ne modifie que des clés existantes, refuse si le jeu tourne |
| `optimize.py` (suite) | Classe `FpsMon` (ex `fpsmon.py`) : FPS du jeu via `tools/PresentMon.exe` (Intel, MIT) : colonne `msBetweenPresents`, FPS 1 s + 1 % low 10 s. Nécessite RSIM en admin |
| `capture.py` | Capture vidéo ffmpeg (ddagrab + AMF) + son du jeu (WASAPI loopback, ex `loopback.py`) |
| `ffb.py` | Profils FFB (lecture fichiers jeux / Pit House) |
| `rsim_app.py` | Lanceur pywebview → `RSIM.exe` |

### Pages web (`web/`)
| Fichier | Rôle |
|---|---|
| `live.html` | Afficheur principal (canvas). Résout le profil (auto / verrouillé), dessine dash ou box, gère les touchers, sous-pages (`subpage:N`), popups ABS/TC/BB, carrousel d'attente, badge FPS, bannière « touches bloquées », mode appareil (`?dev=`), adaptation 4:3 (`adaptDash`) |
| `device.html` | Première ouverture d'un appareil : choix du rôle, nom, raccourci écran d'accueil (manifest dynamique `/device.webmanifest?dev=`) |
| `hub.html` | Panneau PC : onglets Appareils, Mes dashs (RSIM ensemble / SimHub par jeu), Voitures, Écran d'attente, PC & jeux (scan + réglages auto + touches à assigner) |
| `rsim.js` | **Moteur de rendu regroupé** (sections `/* ==== xxx.js ==== */` dans l'ordre) : `dash.js` (familles, aides canvas), `custom.js` + `widgets.js` (dashs perso / button box : button, switch, knob, value, label, lamp, leds, gear, pad, stick, **board**, **trackmap**…), `dash169.js` + `dash169b.js` (dashs 16:9), `dashcars.js` (voitures réelles + popups), `simhub.js` (moteur SimHub : NCalc → JS, `root`, `GameRawData.*` LMU, TimeSpan), `multi.js` (multi-pages) |
| `analyse.html`, `telemetry.html`, `remote.html`, `index.html`, `api.js`, `qrcode.js` | Analyse, télémétrie, télécommande, accueil, accès API (APK), QR codes |

### Données
- `buttonboxes/bbg_*.json` : button box d'origine par jeu (acr, ac, acc, ams2, lmu, r3e). Pages : **Box · Course · Circuit · Caméra · Voiture · Manette** (ACR : Box, Manette, Photo, Effets).
- `dashboards/` : dashs / box perso (copies utilisateur, prioritaires).
- `simhub/<id>/` : dashs SimHub importés (`dash.json`, images, polices, `rsim.json` = id, titre, games, gameLabel, match, bind, add…). 11 dashs LMGT3 « Tous les jeux » + dashs AC Rally.
- `ecran_attente/<jeu>/` : photos du carrousel + `_logo.png`.
- `telemetry/` : runs, circuits, `derniere_trame.json` (debug toutes les 5 s).
- `sauvegardes_jeux/` et `Le Mans Ultimate\UserData\rsim_sauvegardes\` : sauvegardes des réglages jeux.
- Fichiers perso (gitignore) : assignments.json, seen_cars.json, bindings.json, devices.json, compteurs.json, telemetry/, videos/, photos/, ecran_attente/, sauvegardes_jeux/, tools/PresentMon.exe, capture.json, launchers.json, ffb_profiles.json, RSIM.exe, rsim.log.


### Modules MODE RALLY / MODE GT3 (phase 1 faite)
- `index.html` = menu principal : tuiles **Mode Rally** / **Mode GT3** + transversal (Télécommande, FFB, Galerie, Boutons volant, Panneau PC). Remet le mode à zéro.
- `mode.html?m=rally|gt3` = accueil du module : Dash, Button box, Télémétrie (+ tuiles « bientôt » : Pacenotes, Voix copilote, Overlay / Circuits & trajectoires, Ingénieur vocal, « Eh ingénieur »). Jeux du module surlignés, alerte si le jeu lancé appartient à l'autre module.
- Mode mémorisé (`localStorage.rsimMode`, ou `?mode=` sur n'importe quelle page) → `api.js` pose `html[data-mode]`, expose `RSIMAPI.mode / modeOfGame(g) / inMode(p) / setMode(m)` et renvoie les boutons « ⌂ Menu » vers l'accueil du module (sauf `data-main`).
- DA dans `theme.css` (`html[data-mode=rally]` bleu #1f5bff / rouge / blanc ; `gt3` violet #8b3dff / vert / blanc ; variables `--r`, `--r2`, `--rgb`, `--rgb2`).
- Classement côté serveur : `mode_of(p)` / `game_mode(game)` (`server.py`). Champ `"mode"` ("rally" / "gt3" / "both") dans `rsim.json`, `cars.json` ou un dash/box JSON pour forcer ; sinon deviné (rally|rallye|dirt|wrc|rbr|r5 → rally ; catégories Minimaliste / Ingénieur / dashs perso, `universal`, `bb_stream`, `bb_switches` → both ; reste → gt3). `cars.json` (profils), `/api/dashboards` et `/api/state` renvoient `mode`.
- Filtrés par module : listes de `hub.html` (Mes dashs, sélecteurs), choix de dash dans `live.html`, liste des box `buttonbox.html`, sessions `telemetry.html`. La résolution auto du dash (jeu + voiture) n'est PAS filtrée.


### Mode hors-ligne (phase 2 faite)
- `web/offline.js` (chargé par `api.js` seulement hors-ligne) simule le PC dans le navigateur : intercepte `fetch("api/…")`, `cars.json` et `EventSource("api/stream")` (trames démo 30 Hz = `telemetry.Demo` + `State.publish`, `resolve()` jeu+voiture porté en JS), actions de box (pages, `ctr:`, `dash:`…), dashs/box modifiés et pages enregistrés en local (`localStorage.rsimOffState`). Voiture de démo par module (`RSIMOFF.CARS`, choix dans `mode.html`). Bandeau « Hors-ligne · démo » (sauf live/remote).
- Hors-ligne si : aucun PC enregistré (hors page servie par le PC), PC injoignable (APK : ping raté → `sessionStorage.rsimOff`, retour auto quand le PC répond, ping 15 s), ou `?offline` (marche aussi sur le PC pour tester ; `?online` annule). `needsSetup` toujours false : plus de redirection forcée vers Paramètres.
- Données hors-ligne : `GET /api/offline/pack` (= `build_pack(st)` : cars, dashs, box, pages, bindings, compteurs, sessions + 400 tours max, circuits, FFB) → IndexedDB `rsim/kv/pack` via Paramètres > Hors-ligne > Synchroniser (`RSIMAPI.sync()`). Sinon pack embarqué `web/pack.json` (`python server.py --pack web/pack.json`, fait par le build APK ; gitignore).
- APK : `copy-web.js` embarque aussi `simhub/` ; workflow APK génère le pack.
- Aperçu web (artifact claude.ai) : mêmes pages + `shb/<id>.json` (un dash SimHub = un fichier, images/polices en data: URI, `pack._shb = true` ; chargeur SimHub de `rsim.js` passe par `RSIMOFF.simhub(id)`).
- `api.js` : stockage en mémoire si localStorage/sessionStorage indisponible.


### Télémétrie par spéciale (phase 3 faite)
- `recorder.RunRecorder` enregistre maintenant `time` (départ lancé → arrivée) et `dist` dans chaque run (`telemetry/runs/`).
- `analysis.stages(folder)` / `GET /api/stages` : spéciales (jeu + spéciale) → voitures → runs ; run **complet** = ≥ 97 % de la plus longue distance faite sur la spéciale (sinon abandon / restart) ; `best` / `last` par voiture. `analysis.run_info` met en cache temps + distance (anciens runs recalculés).
- `analysis.compare(folder, a, b, lock)` (`/api/analysis?a=&b=&lock=`) : en plus, par virage `note` (note de copilote **estimée** : rayon au point de corde via le tracé → 6/5/4/3/2/1/épingle, `serre` / `s'ouvre` / `long` ; sans tracé : vitesse de corde), `radius`, `gearA/B`, `steerA/B` (braquage maxi en degrés volant = steer normalisé × lock/2) ; conseils `rapport` et `volant` ; courbes `strA/strB`. Détection des virages corrigée pour les virages à rayon constant (plateaux de vitesse).
- `analyse.html` : en Mode Rally (tuile Télémétrie) → liste « Tes spéciales » (meilleur, dernier, écart, abandons, bouton « Dernier vs meilleur ») ; réglage « Volant ° » (`localStorage.rsimLock`, 540 par défaut) ; notes sur la carte ; panneaux Volant (°) et Rapport ; lien direct `analyse.html?a=…&b=…`. Listes filtrées par module (Rally = spéciales, GT3 = tours).
- Hors-ligne : le pack contient `api/stages` + l'analyse « dernier vs meilleur » de chaque voiture/spéciale (offline.js la retrouve quel que soit le réglage volant).


### Pacenotes (phase 4 faite)
- `analysis.py` (fin) : `parse_calls` (mots reconnus → annonces « gauche 4 serre », « 4 gauche » remis dans l'ordre, distances « 100 » collées à la note d'avant, « ne coupe pas »), `Learner` (son du PC via `capture.Loopback.listeners` → 16 kHz mono → Vosk avec vocabulaire limité `PN_WORDS`, file + thread ; optionnel : `pip install vosk` + modèle FR dans `tools/vosk-model-*`), `Pacenotes` (fichiers `telemetry/pacenotes/<jeu_speciale>.json` : `trk` tracé de référence tous les 5 m, `calls` annonces apprises, `notes` [{id, at, text, orig, src jeu/auto/toi, edited, corner, call}]).
- Construction (`build`) depuis le meilleur run complet : annonce du jeu → 1er virage de même sens dans les 450 m qui suivent ; dangers sans direction → pas de virage ; virages sans annonce → note estimée (phase 3). Les notes modifiées sont gardées quand on refait.
- En course (jeux rallye) : `State.publish` → `pn.feed` : distance dans la spéciale par calage sur le tracé (fenêtre locale, recherche globale si > 40 m = restart) sinon vitesse intégrée ; trame `pn = {d, len, learn, next:[{t, in, id}×3]}`. Apprentissage : action `pn_learn` (bouton de box) ou `POST /api/pacenotes/learn` ; fin de spéciale → annonces calées sur la distance → notes.
- API : `GET /api/pacenotes`, `/api/pacenotes/stage?k=` ou `?game=&track=` (crée les notes si absentes), `/api/pacenotes/status` ; `POST /api/pacenotes/build {game, track, reset}`, `/api/pacenotes/edit {k, id, text | restore | delete | add:{at,text}}`.
- `web/pacenotes.html` (tuile Pacenotes du Mode Rally, lien « 🗺 Notes » dans les spéciales de `analyse.html`, lien direct `?game=&track=`) : tracé avec notes (jeu / estimée / modifiée / danger), liste, éditeur (sens, 1-6/épingle, serre/s'ouvre/long/court/très, dangers, texte libre), « Remettre » la note d'origine, supprimer, ajouter en touchant le tracé, refaire depuis le meilleur run, interrupteur d'apprentissage.
- Widget `pacenotes` (prochaines notes + distance, texte ajusté) + catalogue « Rallye » de l'éditeur (`pn.d` = distance spéciale). Box AC Rally : nouvelle page **Notes** (bouton « 🗺 NOTES ▶ » à côté de MANETTE).
- Hors-ligne : notes synchronisées dans le pack, modifiables sur le téléphone (gardées en local), la voiture de démo « roule » la spéciale synchronisée (trame `pn`).


### Overlay des notes sur le PC (phase 5 faite)
- `web/overlay.html` : uniquement des **flèches**, 5 thèmes (`style`) : `classic` (RSIM, bleu → rouge sous `warn` m), `arcade` (néon, contours épais, penché, pulse), `elegant` (traits fins, verre dépoli, italique), `real` (façon WRC : couleur selon la difficulté 1 rouge → 6 vert, pastille du chiffre), `sign` (panneau routier jaune en losange) ; épingle = demi-tour, danger = triangle ; disposition en rangée (paysage) ou en colonne (portrait : la note qui arrive en grand, les suivantes en lignes) ; `?phone` = écran de notes plein écran sur le téléphone (portrait ou paysage, écran gardé allumé) ; lit `api/stream` (`frame.pn`), relit `api/overlay` toutes les 1,5 s ; `?demo&style=&scale=&opacity=&count=` = aperçu.
- Réglages des notes gardés : PC → `overlay.json` ; téléphone / hors-ligne → `offline.js` (`api/overlay` GET/POST dans `rsimOffState.ov`) + copie `localStorage.rsimOv`. Aperçu de Pacenotes = écran 1280×720 réduit, `overlay.html?embed` piloté par `postMessage` (style, taille, opacité, nombre, position) → la taille se voit en direct sans recharger.
- Écran « 📱 Notes sur ce téléphone » (`overlay.html?phone`) : remplit l'écran (portrait / paysage), toucher = plein écran + barre (5 thèmes, A− / A+, 🔊 voix on/off), réglages dans `localStorage.rsimPhone` (thème de Pacenotes par défaut) ; **voix sur le téléphone** : voix active du jeu (`api/voices` cfg.active, sinon la 1re voix), mêmes règles que le PC (avance = max(minlead, vitesse × lead), phrases entières puis mots, gap / rate), relancée au restart.
- `server.py` : `overlay.json` (gitignore) `{on, locked, style, scale, opacity, count, warn, pos (top/topleft/topright/left/right/bottom/custom), x, y}`, `GET/POST /api/overlay`, actions `overlay` / `overlay_lock` (boutons de box possibles), `overlay_set()` appelle `APP["overlay"]`.
- `rsim_app.py` (RSIM.exe) : fenêtre pywebview « RSIM Notes » sans bord, transparente, toujours devant ; taille selon le design, position selon le preset ou déplacée à la main (déverrouillée, `events.moved` → `pos: custom`) ; verrouillée = clics au travers (Win32 `WS_EX_TRANSPARENT`, hors barre des tâches) ; rouverte au démarrage si elle était active. Jeu en plein écran fenêtré.
- Réglages dans `pacenotes.html` (carte « Notes par-dessus le jeu », ancre `#overlay`, tuile « Overlay notes » du Mode Rally) : afficher, verrouiller / déplacer, design, position, taille, opacité, nombre de notes, aperçu sur un décor. Marche depuis le téléphone (télécommande de l'overlay).
- L'affichage natif des notes du jeu se coupe dans le menu HUD du jeu (clé de config inconnue pour AC Rally → pas automatisé).


### Voix de copilote perso (phase 6 faite)
- `web/voix.html` (tuile « Voix copilote » du Mode Rally ; lien `?id=<voix>&v=prompt|word|list|test`) :
  - **Prompteur (texte complet)** : les 43 lignes (`VOICE_VOCAB` : sens, chiffres 1-6/épingle, précisions, dangers, distances 30→300, liaisons, phrases de spéciale) ; on lit tout d'une traite avec une pause d'1 s ; la ligne en cours avance toute seule (détection de voix en direct : bruit de fond + 12 dB, fin à 0,35 s de silence) ; à l'arrêt, découpage auto (trames 10 ms) → morceaux assignés dans l'ordre.
  - **Mot par mot** : le mot en grand, enregistrement auto au silence, passage au suivant ; refaire / réécouter.
  - **Vérifier / corriger** : chaque ligne avec son morceau, ← → pour décaler l'assignation (ligne + suivantes), 🎙 refaire une ligne, ✕ effacer, « Enregistrer tout ».
  - **Tester une note** : compose « droite 3 serre · 100 » → enchaînement des enregistrements (ici ou sur le PC).
  - Importer un enregistrement (fichier audio, ex. dictaphone du téléphone) au lieu du micro ; micro seulement en contexte sécurisé (RSIM.exe en localhost, APK) — sinon message.
  - Clips : mono 24 kHz 16 bits, normalisés, fondu 12 ms (`toClip`).
- `analysis.py` : `VOICE_VOCAB`, `note_keys(texte)` (note → clés), classe `Voice` : `voices/<id>/preset.json + <clé>.wav`, `voices.json` `{on, active: {jeu: id}, lead (s), minlead (m)}`, export / import `.zip`, lecture sur le PC (WAV enchaînés + 60 ms de blanc → `winsound.PlaySound`, file d'attente), `tick()` appelé par `Pacenotes.feed` : chaque note dite une fois quand elle est à `max(minlead, vitesse × lead)` m, reprise au restart.
- API : `GET /api/voices` (presets, cfg, vocab), `/api/voices/preset?id=`, `/api/voices/export?id=` (.zip), `/voices/<id>/<clé>.wav` ; `POST /api/voices/preset`, `/api/voices/clip {id, key, wav | delete}`, `/api/voices/delete`, `/api/voices/cfg`, `/api/voices/test {id, text}`, `/api/voices/import {zip}`.
- **Voix naturelle (phrases)** : 4 textes au choix dans `voix.html` : *Mots seuls* (46), *Phrases* (71 : sens × 1-6/épingle × rien/serre/s'ouvre/long, dangers, « dans X mètres »), *Notes de mes spéciales* (chaque note distincte des pacenotes, avec sa distance), *Mes phrases* (ajoutées à la main, ex. « attention danger dans 400 mètres »). Clé d'une phrase = `p_` + clés des mots (`p_droite_n3_serre_d100`), fichier `<clé>.wav`, liste perso dans `preset.json.phrases`. Lecture (PC `Voice.clips` et téléphone `resolve`) : la plus longue phrase enregistrée d'abord, sinon les mots. Silences de fin plus longs pour les phrases (0,8 s) pour ne pas couper aux virgules.
- **Liste unique** (remplace les 4 listes) : `script()` = notes de mes spéciales → phrases de base (notes, dangers « sur crête », « attention glissant »…, « dans X mètres ») → mes phrases → mots seuls (secours), ~133 lignes ; le prompteur repart à la 1re ligne manquante (ou à la ligne touchée), les morceaux sont attribués à partir de là (`PEND.start`). 54 mots (+ sur, jusqu'à, intérieur, extérieur, glissant, pierres, ornières, eau). Onglet Tester : aperçu « Ce que tu verras en jeu » = `overlay.html?embed` piloté par `postMessage({pn, style})` (flèches / bandeau / pile, flèche d'épingle en demi-tour).
- **Partage** (bouton « Partager » de chaque voix, PC et téléphone) : `voix.html` fabrique le .zip lui-même (`zipMake`, sans compression : preset.json + un .wav par ligne) et l'envoie par le menu de partage du téléphone (`navigator.share`, WhatsApp, Drive…) ou le télécharge ; « Importer une voix (.zip) » lit les zips du téléphone ET du PC (deflate via `DecompressionStream`) et recrée la voix via l'API (marche aussi hors-ligne). `/api/voices/export|import` restent côté PC.
- **Enchaînement** : silences coupés à la lecture (4 % du max, 12 ms gardés), `gap` ms entre deux morceaux (−80 à +150, négatif = fondu croisé), `rate` vitesse 80-140 % ; réglages dans `voices.json` (`gap`, `rate`), curseurs dans « En course » et « Tester ».
- Hors-ligne : voix enregistrées sur le téléphone (IndexedDB, sons en data: URL) ; lecture en course et export/import = PC.
- La voix du copilote du jeu se coupe dans le menu son du jeu (clé de config AC Rally inconnue → pas automatisé ; à garder pour « Apprendre les notes »).

---

## 3. Fonctionnalités en place (à ne pas casser)

- **Dashs voiture** : familles réelles (i20, Polo, Lancia…), dashs SimHub importés avec bascule auto Road/Stage, clignotants, phares, popups ABS/TC/BB au style de chaque dash, mode placement manuel.
- **Button box** : boutons/touches, compteurs persistants (`ctr:`), molette essuie-glace, N/R, pad tactile, joysticks (mode photo), sous-pages, synchro touches LMU.
- **Pages Course / Circuit** : classement en direct (LMU complet, AMS2 partiel), carte du circuit avec toutes les voitures.
- **Appareils** : une adresse par appareil (`http://IP:8888/d/1`…), QR code, rôle modifiable depuis le PC, box auto selon le jeu détecté.
- **Écran d'attente** : carrousel de photos par jeu + logo, dash affiché seulement en jeu (voiture + moteur/vitesse, 4 s de marge).
- **Import SimHub** : multi-fichiers, .rar, polices, rangement par jeu, « Tous les jeux ».
- **Télémétrie / analyse** : runs, comparaison, carte piste, conseils.
- **Capture vidéo** 60 fps + son du jeu, montage TikTok.
- **Réglages auto** graphismes (6 jeux) + touches (LMU), sauvegarde/restauration.
- **FPS** du jeu sur la button box (PresentMon, RSIM en admin).
- **Adaptation d'écran** : box 16:9 réorganisée en 4:3 (iPad) sans déformation.

---

## 4. Points d'attention / connus

- **Touches** : si le jeu tourne en admin (EAC), RSIM doit aussi être en admin (bannière + bouton « Relancer en admin »). LMU n'accepte pas F13-F24 → touches normales utilisées (², ), =, *, <, :, !, Arrêt défil, Menu, KP Entrée, Ctrl droit). Noms AZERTY : SEMICOLON = **M**, APOS = **ù**, COMMA = **;**, LBRACKET = **^**, RBRACKET = **$**.
- **LMU** : activer *Enable Plugins* dans le jeu pour `LMU_Data`. Modèle de voiture lu (`mVehicleModel`) pour choisir le dash (le nom = équipe).
- **AC Rally** : pas de `cur` ni `lapPct` ; statut 0 → pause détectée par paquets physiques figés.
- **RaceRoom** : FPS < 70 même en contre-la-montre → suspicion Radeon Chill / FRTC (à vérifier).
- **ACC / AC / R3E** : pas de classement complet via mémoire partagée (ACC nécessiterait l'API broadcasting UDP).
- Démo : `start.bat demo` (ou `python server.py --demo`) (classement, circuit, FPS factices pour tester l'affichage).

## 5. Pistes suivantes

- **Refonte Rally / GT3** — décidé : pas de compte Google pour l'instant (tout en local, presets en .zip) ; reconnaissance vocale sur PC avec Vosk (modèle FR dans `tools/`, optionnel) ; pacenotes apprises en roulant (son du jeu via loopback + Vosk à vocabulaire limité, note rattachée à la distance puis au virage), courbure du tracé en complément. Phases restantes : synchro des voix PC ↔ téléphone, coupure auto du copilote du jeu (clé de config à trouver), adaptateurs DR2 / EA WRC (UDP) / RBR, GT3 (visualiseur apex/freinage, ingénieur vocal, « Eh ingénieur »).

- Classement ACC (broadcasting UDP) et R3E (DriverData).
- Synchro des touches box ↔ jeu pour ACC / AC / AMS2 / R3E (lire leurs fichiers de commandes).
- Réglages auto pilotés par les FPS mesurés (ajustement en boucle).
- Boutons manquants box LMU : anti-roulis arrière, migration freins, régénération.
- Rétro-éclairage orange du dash Lancia avec les phares.
