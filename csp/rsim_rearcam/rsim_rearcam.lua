-- RSIM - camera de recul en qualite native : CSP dessine la vue arriere de la voiture (ac.GeometryShot)
-- et l'enregistre en JPEG dans out/ ; RSIM Dash l'envoie au telephone (dash CarPlay).
-- Rendu seulement en marche arriere, ou quand le telephone la demande (want.txt ecrit par RSIM).
-- Reglages : config.ini (ecrit par RSIM depuis le telephone).

local outDir = __dirname .. '/out'
local cfgFile = __dirname .. '/config.ini'
local wantFile = __dirname .. '/want.txt'
io.createDir(outDir)

local C = { W = 1280, H = 720, FPS = 20, FOV = 120, BACK = 2.2, HEIGHT = 0.85, PITCH = 18, QUALITY = 1, LOD = 3 }
local function loadCfg()
  local ok, ini = pcall(ac.INIConfig.load, cfgFile)
  if not ok or not ini then return end
  for k, v in pairs(C) do C[k] = ini:get('CAM', k, v) end
end
loadCfg()

local shot, shotKey
local function makeShot()
  if shot then shot:dispose() end
  shot = ac.GeometryShot(ac.findNodes('sceneRoot:yes'), vec2(C.W, C.H), 1, false, render.AntialiasingMode.CMAA)
  shot:setSky(true)
  shot:setParticles(true)
  shot:setTransparentPass(true)
  shot:setClippingPlanes(0.05, 2000)
  shot:setShadersType(C.QUALITY >= 1 and render.ShadersType.Main or render.ShadersType.SimplifiedWithLights)
  shot:setMaxLayer(C.LOD)
  shotKey = C.W .. 'x' .. C.H .. ':' .. C.QUALITY .. ':' .. C.LOD
end

-- vue du dessus (GPS « vue reelle » du telephone) : la vraie route du jeu (asphalte, vibreurs, marquages) et la voiture
local T = { W = 1280, H = 720, FPS = 15, FOV = 50, ALT = 60, TILT = 0, AHEAD = 0.25 }
local function loadTop()
  local ok, ini = pcall(ac.INIConfig.load, cfgFile)
  if not ok or not ini then return end
  for k, v in pairs(T) do T[k] = ini:get('TOP', k, v) end
end
loadTop()
local tshot, tkey, tseq, taccT, wantTop, tLast = nil, '', 0, 0, 0, 0
local function topUpdate(dt, car)
  if os.time() >= wantTop + 4 then
    if tshot and os.time() > tLast + 30 then tshot:dispose(); tshot = nil end
    return
  end
  taccT = taccT + dt
  if taccT < 1 / math.max(5, math.min(30, T.FPS)) then return end
  taccT = 0
  local key = T.W .. 'x' .. T.H
  if not tshot or tkey ~= key then
    if tshot then tshot:dispose() end
    tshot = ac.GeometryShot(ac.findNodes('sceneRoot:yes'), vec2(T.W, T.H), 1, false, render.AntialiasingMode.CMAA)
    tshot:setSky(true); tshot:setParticles(true); tshot:setTransparentPass(true)   -- ciel : reflets justes sur la carrosserie (sinon voiture blanchatre)
    pcall(function () tshot:setOriginalLighting(true) end)                            -- eclairage du jeu (vraie couleur de la peinture)
    tshot:setClippingPlanes(1, 3000); tshot:setShadersType(render.ShadersType.Main); tshot:setMaxLayer(3)
    tkey = key
  end
  local fl = vec3(car.look.x, 0, car.look.z)
  if fl:length() < 0.01 then fl = vec3(0, 0, 1) end
  fl = fl:normalize()
  local t = math.rad(math.max(0, math.min(82, T.TILT)))
  local upW = vec3(0, 1, 0)
  local dir = (fl * math.sin(t) - upW * math.cos(t)):normalize()
  local camUp = (fl * math.cos(t) + upW * math.sin(t)):normalize()
  local target = car.position + fl * (T.ALT * T.AHEAD)
  tshot:update(target - dir * T.ALT, dir, camUp, T.FOV)
  tseq = tseq + 1
  local name = (tseq % 2 == 0) and 'top_a.jpg' or 'top_b.jpg'
  tshot:save(outDir .. '/' .. name, ac.ImageFormat.JPG)
  io.save(outDir .. '/seq_top.txt', tseq .. ' ' .. name)
  tLast = os.time()
end

local acc, cfgT, seq, wantUntil, lastShot = 0, 10, 0, 0, 0
local active = false

-- etat de la voiture pour les dashs RSIM (AC n'envoie pas les phares / clignotants dans sa memoire partagee)
local stT, lastSt = 0, ''
local function b(f) local ok, v = pcall(f); return (ok and v) and 1 or 0 end
local function writeState(dt)
  stT = stT + dt
  if stT < 0.1 then return end
  stT = 0
  local car = ac.getCar(0)
  if not car then return end
  local hl = b(function() return car.headlightsActive end)
  local lb = b(function() return car.lowBeams end)
  local s = string.format('%d %d %d %d %d %d %d', hl, (hl == 1 and lb == 0) and 1 or 0,
    b(function() return car.turningLeftLights end), b(function() return car.turningRightLights end),
    b(function() return car.hazardLights end), b(function() return car.turningLightsActivePhase end), os.time())
  if s ~= lastSt then lastSt = s; io.save(outDir .. '/state.txt', s) end   -- os.time() change chaque seconde : fichier toujours frais
end

function script.update(dt)
  writeState(dt)
  cfgT = cfgT + dt
  if cfgT > 1 then
    cfgT = 0
    loadCfg()
    loadTop()
    wantUntil = tonumber(io.load(wantFile) or '') or 0
    wantTop = tonumber(io.load(__dirname .. '/want_top.txt') or '') or 0
  end
  local car = ac.getCar(0)
  if not car then return end
  topUpdate(dt, car)
  active = car.gear == -1 or os.time() < wantUntil + 4
  if not active then
    if shot and os.time() > lastShot + 30 then shot:dispose(); shot = nil end
    return
  end
  acc = acc + dt
  if acc < 1 / math.max(5, math.min(60, C.FPS)) then return end
  acc = 0
  if not shot or shotKey ~= C.W .. 'x' .. C.H .. ':' .. C.QUALITY .. ':' .. C.LOD then makeShot() end
  local p = math.rad(C.PITCH)
  local dir = car.look * -math.cos(p) - car.up * math.sin(p)
  local pos = car.position - car.look * C.BACK + car.up * C.HEIGHT
  shot:update(pos, dir, car.up, C.FOV)
  seq = seq + 1
  local name = (seq % 2 == 0) and 'a.jpg' or 'b.jpg'
  shot:save(outDir .. '/' .. name, ac.ImageFormat.JPG)
  io.save(outDir .. '/seq.txt', seq .. ' ' .. name)
  lastShot = os.time()
end

function windowMain()
  ui.text(active and 'Caméra active (envoyée au téléphone)' or 'En attente : marche arrière ou téléphone')
  ui.text(string.format('%dx%d · %d img/s · FOV %d°', C.W, C.H, C.FPS, C.FOV))
  if shot then ui.image(shot, vec2(400, 400 * C.H / C.W)) end
end
