// Copie l'appli web (../web) dans www/ pour l'embarquer dans l'APK, avec ce qu'il faut pour le hors-ligne :
// dashs SimHub (../simhub) et instantane des donnees (pack.json, fait par "python server.py --pack web/pack.json").
const fs = require("fs"), path = require("path");
const root = path.join(__dirname, ".."), dst = path.join(__dirname, "www");
fs.rmSync(dst, { recursive: true, force: true });
fs.cpSync(path.join(root, "web"), dst, { recursive: true });
if (fs.existsSync(path.join(root, "simhub"))) fs.cpSync(path.join(root, "simhub"), path.join(dst, "simhub"), { recursive: true });
console.log("web + simhub -> www copie" + (fs.existsSync(path.join(dst, "pack.json")) ? " (pack hors-ligne inclus)" : " (pas de pack.json : hors-ligne sans donnees)"));
