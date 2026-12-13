-- RSIM - cameras rendues par CSP pour le telephone (dash CarPlay) :
--   * camera de recul en qualite native (marche arriere, ou quand le telephone la demande : want.txt)
--   * vue du dessus / poursuite pour le GPS « vue reelle » (want_top.txt)
--   * etat de la voiture (phares, clignotants) pour les dashs (out/state.txt)
-- Rendu en haute dynamique puis exposition / contraste / saturation / gamma (fenetre de reglages dans le jeu).
-- config.ini : ecrit par RSIM depuis le telephone (cadrage, zoom). user.ini : tes reglages faits dans la fenetre.

local outDir = __dirname .. '/out'
local cfgFile = __dirname .. '/config.ini'
local userFile = __dirname .. '/user.ini'
local wantFile = __dirname .. '/want.txt'
io.createDir(outDir)

-- ---------------------------------------------------------------- reglages
local C = { W = 1280, H = 720, FPS = 20, FOV = 120, BACK = 2.2, HEIGHT = 0.85, PITCH = 18, QUALITY = 1, LOD = 3 }       -- recul (telephone)
local T = { W = 1280, H = 720, FPS = 15, FOV = 50, ALT = 60, TILT = 0, AHEAD = 0.25 }                                      -- GPS (telephone)
local DEF = {
  TOP = { EXP_DAY = 0.45, EXP_NIGHT = 1.0, CONTRAST = 1.05, SAT = 1.1, GAMMA = 1.0, TONEMAP = 1, HDR = 1,
          FOV = 50, FOV3D = 62, AHEAD = 0.25, AHEAD3D = 0.45, TILT3D = 74, RES = 1280, FPS = 15, SHADERS = 1, LOD = 3, SKY = 1 },
  REAR = { EXP_DAY = 0.6, EXP_NIGHT = 1.0, CONTRAST = 1.0, SAT = 1.0, GAMMA = 1.0, TONEMAP = 1, HDR = 1 },
}
local U = { TOP = {}, REAR = {} }
for s, t in pairs(DEF) do for k, v in pairs(t) do U[s][k] = v end end

local function loadCfg()
  local ok, ini = pcall(ac.INIConfig.load, cfgFile)
  if ok and ini then
    for k, v in pairs(C) do C[k] = ini:get('CAM', k, v) end
    for k, v in pairs(T) do T[k] = ini:get('TOP', k, v) end
  end
end
local function loadUser()
  local ok, ini = pcall(ac.INIConfig.load, userFile)
  if ok and ini then for s, t in pairs(DEF) do for k, v in pairs(t) do U[s][k] = ini:get(s, k, v) end end end
end
local function saveUser()
  local L = {}
  for _, s in ipairs({ 'TOP', 'REAR' }) do
    L[#L + 1] = '[' .. s .. ']'
    local keys = {}
    for k in pairs(DEF[s]) do keys[#keys + 1] = k end
    table.sort(keys)
    for _, k in ipairs(keys) do L[#L + 1] = k .. '=' .. tostring(U[s][k]) end
    L[#L + 1] = ''
  end
  io.save(userFile, table.concat(L, '\n'))
end
loadCfg(); loadUser()

-- ---------------------------------------------------------------- exposition jour / nuit
local function smooth(a, b, x) local t = math.max(0, math.min(1, (x - a) / (b - a))); return t * t * (3 - 2 * t) end
local function dayFactor()
  local ok, h = pcall(function () return ac.getSim().timeHours end)
  if not ok or not h then return 1 end
  return smooth(6, 9, h) * (1 - smooth(17.5, 20.5, h))
end
local function exposure(S) local d = dayFactor(); return S.EXP_NIGHT + (S.EXP_DAY - S.EXP_NIGHT) * d end

-- ---------------------------------------------------------------- rendu HDR -> image reglee
local SHADER = [[
float4 main(PS_IN pin) {
  float3 c = txIn.SampleLevel(samLinearSimple, pin.Tex, 0).rgb * gExp;
  if (gTone > 0.5) c = saturate((c * (2.51 * c + 0.03)) / (c * (2.43 * c + 0.59) + 0.14));
  float l = dot(c, float3(0.2126, 0.7152, 0.0722));
  c = lerp(float3(l, l, l), c, gSat);
  c = (c - 0.5) * gCon + 0.5;
  c = pow(saturate(c), 1.0 / max(0.2, gGam));
  return float4(c, 1);
}]]

local function newShot(w, h, hdr)
  local root, size = ac.findNodes('sceneRoot:yes'), vec2(w, h)
  if hdr then
    local ok, s = pcall(function () return ac.GeometryShot(root, size, 1, false, render.AntialiasingMode.CMAA, render.TextureFormat.R16G16B16A16.Float) end)
    if ok and s then return s, true end
  end
  return ac.GeometryShot(root, size, 1, false, render.AntialiasingMode.CMAA), false
end

local function grade(shot, canvas, S)
  if not canvas then return false end
  local ok = pcall(function ()
    canvas:updateWithShader({ textures = { txIn = shot },
      values = { gExp = exposure(S), gCon = S.CONTRAST, gSat = S.SAT, gGam = S.GAMMA, gTone = S.TONEMAP },
      shader = SHADER, cacheKey = 7731 })
  end)
  return ok
end

local function saveFrame(shot, canvas, S, path)
  if grade(shot, canvas, S) then canvas:save(path, ac.ImageFormat.JPG) else shot:save(path, ac.ImageFormat.JPG) end
end

-- ---------------------------------------------------------------- etat de la voiture (dashs RSIM)
local stT, lastSt = 0, ''
local function b(f) local ok, v = pcall(f); return (ok and v) and 1 or 0 end
local function writeState(dt)
  stT = stT + dt
  if stT < 0.1 then return end
  stT = 0
  local car = ac.getCar(0)
  if not car then return end
  local hl = b(function () return car.headlightsActive end)
  local lb = b(function () return car.lowBeams end)
  local s = string.format('%d %d %d %d %d %d %d', hl, (hl == 1 and lb == 0) and 1 or 0,
    b(function () return car.turningLeftLights end), b(function () return car.turningRightLights end),
    b(function () return car.hazardLights end), b(function () return car.turningLightsActivePhase end), os.time())
  if s ~= lastSt then lastSt = s; io.save(outDir .. '/state.txt', s) end   -- os.time() change chaque seconde : fichier toujours frais
end

-- ---------------------------------------------------------------- camera de recul
local shot, shotKey, rcanvas, rhdr
local function makeShot()
  if shot then shot:dispose() end
  if rcanvas then rcanvas:dispose(); rcanvas = nil end
  shot, rhdr = newShot(C.W, C.H, U.REAR.HDR == 1)
  shot:setSky(true); shot:setParticles(true); shot:setTransparentPass(true)
  pcall(function () shot:setOriginalLighting(true) end)
  shot:setClippingPlanes(0.05, 2000)
  shot:setShadersType(C.QUALITY >= 1 and render.ShadersType.Main or render.ShadersType.SimplifiedWithLights)
  shot:setMaxLayer(C.LOD)
  pcall(function () rcanvas = ui.ExtraCanvas(vec2(C.W, C.H)) end)
  shotKey = C.W .. 'x' .. C.H .. ':' .. C.QUALITY .. ':' .. C.LOD .. ':' .. U.REAR.HDR
end

-- ---------------------------------------------------------------- vue du dessus / poursuite (GPS « vue reelle »)
local tshot, tkey, tseq, taccT, wantTop, tLast, tcanvas, thdr = nil, '', 0, 0, 0, 0, nil, false
local winAt = -100
local function topUpdate(dt, car)
  local preview = os.clock() < winAt + 1
  if os.time() >= wantTop + 4 and not preview then
    if tshot and os.time() > tLast + 30 then tshot:dispose(); tshot = nil; if tcanvas then tcanvas:dispose(); tcanvas = nil end end
    return
  end
  taccT = taccT + dt
  if taccT < 1 / math.max(5, math.min(30, U.TOP.FPS)) then return end
  taccT = 0
  local W = math.floor(math.max(320, math.min(1920, U.TOP.RES)) / 2) * 2
  local H = math.floor(W * 9 / 16 / 2) * 2
  local key = W .. 'x' .. H .. ':' .. U.TOP.SHADERS .. ':' .. U.TOP.LOD .. ':' .. U.TOP.SKY .. ':' .. U.TOP.HDR
  if not tshot or tkey ~= key then
    if tshot then tshot:dispose() end
    if tcanvas then tcanvas:dispose(); tcanvas = nil end
    tshot, thdr = newShot(W, H, U.TOP.HDR == 1)
    tshot:setSky(U.TOP.SKY == 1); tshot:setParticles(true); tshot:setTransparentPass(true)
    pcall(function () tshot:setOriginalLighting(true) end)
    tshot:setClippingPlanes(1, 3000)
    tshot:setShadersType(U.TOP.SHADERS == 1 and render.ShadersType.Main or render.ShadersType.SimplifiedWithLights)
    tshot:setMaxLayer(U.TOP.LOD)
    pcall(function () tcanvas = ui.ExtraCanvas(vec2(W, H)) end)
    tkey = key
  end
  local chase = T.TILT > 30
  local fl = vec3(car.look.x, 0, car.look.z)
  if fl:length() < 0.01 then fl = vec3(0, 0, 1) end
  fl = fl:normalize()
  local t = math.rad(math.max(0, math.min(82, chase and U.TOP.TILT3D or T.TILT)))
  local upW = vec3(0, 1, 0)
  local dir = (fl * math.sin(t) - upW * math.cos(t)):normalize()
  local camUp = (fl * math.cos(t) + upW * math.sin(t)):normalize()
  local target = car.position + fl * (T.ALT * (chase and U.TOP.AHEAD3D or U.TOP.AHEAD))
  tshot:update(target - dir * T.ALT, dir, camUp, chase and U.TOP.FOV3D or U.TOP.FOV)
  if os.time() < wantTop + 4 then
    tseq = tseq + 1
    local name = (tseq % 2 == 0) and 'top_a.jpg' or 'top_b.jpg'
    saveFrame(tshot, tcanvas, U.TOP, outDir .. '/' .. name)
    io.save(outDir .. '/seq_top.txt', tseq .. ' ' .. name)
  else
    grade(tshot, tcanvas, U.TOP)                    -- apercu dans la fenetre seulement
  end
  tLast = os.time()
end

-- ---------------------------------------------------------------- boucle
local acc, cfgT, seq, wantUntil, lastShot = 0, 10, 0, 0, 0
local active = false

function script.update(dt)
  writeState(dt)
  cfgT = cfgT + dt
  if cfgT > 1 then
    cfgT = 0
    loadCfg()
    wantUntil = tonumber(io.load(wantFile) or '') or 0
    wantTop = tonumber(io.load(__dirname .. '/want_top.txt') or '') or 0
  end
  local car = ac.getCar(0)
  if not car then return end
  topUpdate(dt, car)
  active = car.gear == -1 or os.time() < wantUntil + 4 or os.clock() < winAt + 1
  if not active then
    if shot and os.time() > lastShot + 30 then shot:dispose(); shot = nil end
    return
  end
  acc = acc + dt
  if acc < 1 / math.max(5, math.min(60, C.FPS)) then return end
  acc = 0
  if not shot or shotKey ~= C.W .. 'x' .. C.H .. ':' .. C.QUALITY .. ':' .. C.LOD .. ':' .. U.REAR.HDR then makeShot() end
  local p = math.rad(C.PITCH)
  local dir = car.look * -math.cos(p) - car.up * math.sin(p)
  local pos = car.position - car.look * C.BACK + car.up * C.HEIGHT
  shot:update(pos, dir, car.up, C.FOV)
  if car.gear == -1 or os.time() < wantUntil + 4 then
    seq = seq + 1
    local name = (seq % 2 == 0) and 'a.jpg' or 'b.jpg'
    saveFrame(shot, rcanvas, U.REAR, outDir .. '/' .. name)
    io.save(outDir .. '/seq.txt', seq .. ' ' .. name)
  else
    grade(shot, rcanvas, U.REAR)
  end
  lastShot = os.time()
end

-- ---------------------------------------------------------------- fenetre de reglages (dans le jeu)
local tab = 1
local function sl(S, k, label, mn, mx, fmt)
  local v, ch = ui.slider('##' .. label, S[k], mn, mx, label .. ' : ' .. fmt)
  if ch then S[k] = v; saveUser() end
end
local function cb(S, k, label)
  if ui.checkbox(label, S[k] == 1) then S[k] = S[k] == 1 and 0 or 1; saveUser() end
end
local function reset(s)
  if ui.button('Valeurs par défaut##' .. s) then for k, v in pairs(DEF[s]) do U[s][k] = v end; saveUser() end
end

function windowMain()
  winAt = os.clock()
  local d = dayFactor()
  ui.text(string.format('Heure du jeu : %s  ·  exposition utilisée : %.2f', d > 0.5 and 'jour' or (d > 0.05 and 'aube / crépuscule' or 'nuit'), exposure(tab == 1 and U.TOP or U.REAR)))
  if ui.button(tab == 1 and '▶ GPS vue réelle' or 'GPS vue réelle') then tab = 1 end
  ui.sameLine()
  if ui.button(tab == 2 and '▶ Caméra de recul' or 'Caméra de recul') then tab = 2 end
  ui.separator()
  local S = tab == 1 and U.TOP or U.REAR
  local img = tab == 1 and (tcanvas or tshot) or (rcanvas or shot)
  local wW = ui.availableSpaceX()
  if img then ui.image(img, vec2(wW, wW * 9 / 16)) else ui.text('Aperçu : en attente du rendu…') end
  ui.separator()
  ui.text('Lumière')
  sl(S, 'EXP_DAY', 'Exposition jour', 0.05, 2.5, '%.2f')
  sl(S, 'EXP_NIGHT', 'Exposition nuit', 0.05, 4, '%.2f')
  sl(S, 'CONTRAST', 'Contraste', 0.5, 1.8, '%.2f')
  sl(S, 'SAT', 'Couleurs (saturation)', 0, 2, '%.2f')
  sl(S, 'GAMMA', 'Gamma', 0.5, 2.2, '%.2f')
  cb(S, 'TONEMAP', 'Adoucir les blancs (tonemap)')
  cb(S, 'HDR', 'Rendu haute dynamique (conseillé)')
  if tab == 1 then
    ui.separator()
    ui.text('Vue (le zoom se règle avec + / − sur le téléphone)')
    sl(S, 'FOV', 'Angle vue du dessus', 20, 90, '%.0f°')
    sl(S, 'AHEAD', 'Voiture plus bas (vue dessus)', 0, 0.6, '%.2f')
    sl(S, 'TILT3D', 'Inclinaison poursuite (3D)', 40, 82, '%.0f°')
    sl(S, 'FOV3D', 'Angle poursuite (3D)', 30, 100, '%.0f°')
    sl(S, 'AHEAD3D', 'Voiture plus bas (3D)', 0, 0.8, '%.2f')
    ui.separator()
    ui.text('Qualité')
    sl(S, 'RES', 'Résolution (largeur)', 480, 1920, '%.0f px')
    sl(S, 'FPS', 'Images / seconde', 5, 30, '%.0f')
    sl(S, 'LOD', 'Détails du décor', 1, 5, '%.0f')
    cb(S, 'SHADERS', 'Éclairage complet (sinon plus léger)')
    cb(S, 'SKY', 'Ciel (reflets justes sur la voiture)')
  end
  ui.separator()
  reset(tab == 1 and 'TOP' or 'REAR')
end
