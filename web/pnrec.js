/* RSIM · enregistrement des vraies notes, phrase par phrase (prompteur de Pacenotes).
   Micro en continu : une phrase dite puis ~0,8 s de silence = une phrase enregistree, on passe a la suivante. WAV mono 24 kHz normalise. */
"use strict";
window.PNREC = (() => {
  const OUT_SR = 24000;
  const db = x => { let s = 0; for (let i = 0; i < x.length; i++) s += x[i] * x[i]; return 10 * Math.log10(s / Math.max(1, x.length) + 1e-10); };
  const A = { ctx: null, stream: null, proc: null, buf: [], sr: 48000 };
  async function start(onSeg, onLevel, silence) {
    if (!window.isSecureContext || !navigator.mediaDevices || !navigator.mediaDevices.getUserMedia)
      throw new Error("Micro indisponible ici : ouvre Pacenotes dans RSIM sur le PC ou dans l'appli Android.");
    stop();
    const mid = localStorage.getItem("rsimMic") || "";
    try { A.stream = await navigator.mediaDevices.getUserMedia({ audio: Object.assign({ echoCancellation: false, noiseSuppression: false, autoGainControl: false }, mid ? { deviceId: { exact: mid } } : {}) }); }
    catch (e) { if (mid) { localStorage.removeItem("rsimMic"); return start(onSeg, onLevel, silence); } throw new Error(e.name === "NotAllowedError" ? "Accès au micro refusé." : e.message); }
    A.ctx = new (window.AudioContext || window.webkitAudioContext)(); A.sr = A.ctx.sampleRate;
    const src = A.ctx.createMediaStreamSource(A.stream); A.proc = A.ctx.createScriptProcessor(2048, 1, 1);
    let floor = null, cal = [], voiced = 0, sil = 0, inSeg = false, seg = [], pre = [];
    const gap = silence || 0.8;
    A.proc.onaudioprocess = e => {
      const x = new Float32Array(e.inputBuffer.getChannelData(0)), d = db(x), dt = x.length / A.sr;
      if (cal.length < 8) { cal.push(d); if (cal.length === 8) floor = cal.slice().sort((a, b) => a - b)[3]; onLevel && onLevel(d, -100, false); return; }
      const thr = Math.max(floor + 12, -55); onLevel && onLevel(d, thr, inSeg);
      if (!inSeg) { pre.push(x); if (pre.length > 6) pre.shift(); }
      if (d > thr) { voiced += dt; sil = 0; if (!inSeg && voiced > 0.08) { inSeg = true; seg = pre.slice(); pre = []; } }
      else { sil += dt; if (!inSeg) { voiced = 0; floor = floor * 0.97 + Math.min(d, floor + 6) * 0.03; } }
      if (inSeg) { seg.push(x); if (sil > gap) { inSeg = false; voiced = 0; const n = seg.reduce((a, c) => a + c.length, 0), y = new Float32Array(n); let o = 0;
        seg.forEach(c => { y.set(c, o); o += c.length; }); seg = []; const cut = Math.max(0, n - Math.round(A.sr * (sil - 0.15)));
        if (cut > A.sr * 0.25) onSeg(y.subarray(0, cut), A.sr); } }
    };
    src.connect(A.proc); A.proc.connect(A.ctx.destination);
  }
  /* une seule prise continue de `sec` secondes (phrase de depart au prompteur) ; onFrame(t, dB) cale l'affichage sur l'horloge du micro */
  async function take(sec, onFrame) {
    if (!window.isSecureContext || !navigator.mediaDevices || !navigator.mediaDevices.getUserMedia)
      throw new Error("Micro indisponible ici : ouvre Notes dans RSIM sur le PC ou dans l'appli Android.");
    stop();
    const mid = localStorage.getItem("rsimMic") || "";
    try { A.stream = await navigator.mediaDevices.getUserMedia({ audio: Object.assign({ echoCancellation: false, noiseSuppression: false, autoGainControl: false }, mid ? { deviceId: { exact: mid } } : {}) }); }
    catch (e) { if (mid) { localStorage.removeItem("rsimMic"); return take(sec, onFrame); } throw new Error(e.name === "NotAllowedError" ? "Accès au micro refusé." : e.message); }
    A.ctx = new (window.AudioContext || window.webkitAudioContext)(); A.sr = A.ctx.sampleRate;
    const src = A.ctx.createMediaStreamSource(A.stream); A.proc = A.ctx.createScriptProcessor(1024, 1, 1);
    const need = Math.round(sec * A.sr), out = new Float32Array(need); let n = 0;
    return new Promise(res => {
      A.proc.onaudioprocess = e => {
        if (n >= need) return;
        const x = e.inputBuffer.getChannelData(0), k = Math.min(x.length, need - n);
        out.set(x.subarray(0, k), n); n += k;
        onFrame && onFrame(n / A.sr, db(x));
        if (n >= need) { const sr = A.sr; stop(); res({ x: out, sr }); }
      };
      src.connect(A.proc); A.proc.connect(A.ctx.destination);
    });
  }
  function stop() {
    try { A.proc && A.proc.disconnect(); } catch (e) {}
    try { A.stream && A.stream.getTracks().forEach(t => t.stop()); } catch (e) {}
    try { A.ctx && A.ctx.close(); } catch (e) {}
    A.proc = A.stream = A.ctx = null;
  }
  async function wav(x, sr) {                         /* morceau -> mono 24 kHz normalise -> WAV 16 bits (base64) */
    let pk = 0; for (let i = 0; i < x.length; i++) pk = Math.max(pk, Math.abs(x[i]));
    const g = pk > 0 ? 0.9 / pk : 1, len = Math.max(1, Math.round(x.length * OUT_SR / sr));
    const oc = new OfflineAudioContext(1, len, OUT_SR), b0 = oc.createBuffer(1, x.length, sr), ch = b0.getChannelData(0);
    for (let i = 0; i < x.length; i++) ch[i] = x[i] * g;
    const fade = Math.min(x.length >> 2, Math.round(sr * 0.012)); for (let i = 0; i < fade; i++) { ch[i] *= i / fade; ch[x.length - 1 - i] *= i / fade; }
    const s = oc.createBufferSource(); s.buffer = b0; s.connect(oc.destination); s.start();
    const y = (await oc.startRendering()).getChannelData(0), b = new ArrayBuffer(44 + y.length * 2), v = new DataView(b);
    const W = (o, str) => { for (let i = 0; i < str.length; i++) v.setUint8(o + i, str.charCodeAt(i)); };
    W(0, "RIFF"); v.setUint32(4, 36 + y.length * 2, true); W(8, "WAVE"); W(12, "fmt "); v.setUint32(16, 16, true); v.setUint16(20, 1, true); v.setUint16(22, 1, true);
    v.setUint32(24, OUT_SR, true); v.setUint32(28, OUT_SR * 2, true); v.setUint16(32, 2, true); v.setUint16(34, 16, true); W(36, "data"); v.setUint32(40, y.length * 2, true);
    for (let i = 0; i < y.length; i++) v.setInt16(44 + i * 2, Math.max(-1, Math.min(1, y[i])) * 32767, true);
    let bin = ""; const u8 = new Uint8Array(b); for (let i = 0; i < u8.length; i += 0x8000) bin += String.fromCharCode.apply(null, u8.subarray(i, i + 0x8000));
    return "data:audio/wav;base64," + btoa(bin);
  }
  return { start, take, stop, wav, get on() { return !!A.stream; } };
})();
