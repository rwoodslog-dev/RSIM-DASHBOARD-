package com.rsim33.rsim;

import android.content.Intent;
import android.content.pm.ActivityInfo;
import android.os.VibrationEffect;
import android.os.Vibrator;
import android.webkit.JavascriptInterface;
import android.net.Uri;
import android.os.Build;
import android.os.Bundle;
import android.view.KeyEvent;
import android.view.View;
import android.view.Window;
import android.view.WindowInsets;
import android.view.WindowInsetsController;
import android.view.WindowManager;

import android.content.SharedPreferences;

import com.getcapacitor.BridgeActivity;

import androidx.activity.result.ActivityResultLauncher;
import androidx.activity.result.PickVisualMediaRequest;
import androidx.activity.result.contract.ActivityResultContracts;
import android.graphics.Bitmap;
import android.graphics.BitmapFactory;
import android.graphics.Matrix;
import android.util.Base64;
import org.json.JSONArray;
import java.util.ArrayList;
import java.util.List;

import org.json.JSONObject;

import java.io.BufferedInputStream;
import java.io.ByteArrayOutputStream;
import java.io.File;
import java.io.FileOutputStream;
import java.io.InputStream;
import java.net.HttpURLConnection;
import java.net.URL;
import java.util.zip.ZipEntry;
import java.util.zip.ZipInputStream;

/* RSIM : vrai plein ecran (barres Android cachees, y compris la zone de la camera / encoche).
   Glisser depuis le bord fait reapparaitre les barres quelques secondes. */
public class MainActivity extends BridgeActivity {
    private volatile boolean VOLNAV = false;

    @Override
    public boolean dispatchKeyEvent(KeyEvent e) {
        int k = e.getKeyCode();
        if (VOLNAV && (k == KeyEvent.KEYCODE_VOLUME_UP || k == KeyEvent.KEYCODE_VOLUME_DOWN)) {
            int dd = k == KeyEvent.KEYCODE_VOLUME_UP ? 1 : -1;               // appui et relachement : permet l'appui long sur volume - (verrouillage)
            if (e.getAction() == KeyEvent.ACTION_DOWN && e.getRepeatCount() == 0)
                getBridge().getWebView().evaluateJavascript("window.rsimVolEv?rsimVolEv(" + dd + ",1):(window.rsimVol&&rsimVol(" + dd + "))", null);
            else if (e.getAction() == KeyEvent.ACTION_UP)
                getBridge().getWebView().evaluateJavascript("window.rsimVolEv&&rsimVolEv(" + dd + ",0)", null);
            return true;                                                    // le volume ne bouge pas pendant le dash
        }
        return super.dispatchKeyEvent(e);
    }

    @Override
    public void onCreate(Bundle savedInstanceState) {
        updPrepare();                                                       // avant Capacitor : quelle version des pages charger
        super.onCreate(savedInstanceState);
        setRequestedOrientation(ActivityInfo.SCREEN_ORIENTATION_USER);        // libre (portrait ou paysage) ; le dash verrouille lui-meme le paysage
        immersive();
        /* galerie du telephone (selecteur de photos Android) : remplace <input type=file accept=image> dans les pages */
        pick1 = registerForActivityResult(new ActivityResultContracts.PickVisualMedia(), uri -> {
            List<Uri> l = new ArrayList<>(); if (uri != null) l.add(uri); pickDone(l); });
        pickN = registerForActivityResult(new ActivityResultContracts.PickMultipleVisualMedia(30), this::pickDone);
        // pont accessible aussi depuis les pages servies par le PC : window.RSIMNative.orient("landscape-secondary")
        getBridge().getWebView().addJavascriptInterface(new Object() {
            @JavascriptInterface
            public void orient(String o) {
                final int v = "landscape-secondary".equals(o) ? ActivityInfo.SCREEN_ORIENTATION_REVERSE_LANDSCAPE
                        : "portrait-primary".equals(o) ? ActivityInfo.SCREEN_ORIENTATION_PORTRAIT
                        : "portrait-secondary".equals(o) ? ActivityInfo.SCREEN_ORIENTATION_REVERSE_PORTRAIT
                        : "off".equals(o) ? ActivityInfo.SCREEN_ORIENTATION_USER : ActivityInfo.SCREEN_ORIENTATION_LANDSCAPE;
                runOnUiThread(() -> setRequestedOrientation(v));
            }

            @JavascriptInterface
            public void vibrate(int ms) {          // retour haptique des boutons (clics, button box...)
                try {
                    Vibrator vb = (Vibrator) getSystemService(VIBRATOR_SERVICE);
                    if (vb != null && vb.hasVibrator()) {
                        if (Build.VERSION.SDK_INT >= 26) vb.vibrate(VibrationEffect.createOneShot(Math.max(1, ms), 255));
                        else vb.vibrate(ms);
                        return;
                    }
                } catch (Exception e) { /* pas d'autorisation : on passe au retour haptique systeme */ }
                runOnUiThread(() -> {
                    try { getBridge().getWebView().performHapticFeedback(android.view.HapticFeedbackConstants.VIRTUAL_KEY); } catch (Exception e) { }
                });
            }

            /* window.RSIMNative.pickImage("id", multiple) -> ouvre la galerie ; reponse : window.__rsimPick("id", ["data:image/...", ...]) */
            @JavascriptInterface
            public void pickImage(String id, boolean multiple) {
                runOnUiThread(() -> {
                    try {
                        pickId = id;
                        PickVisualMediaRequest r = new PickVisualMediaRequest.Builder()
                                .setMediaType(ActivityResultContracts.PickVisualMedia.ImageOnly.INSTANCE).build();
                        if (multiple) pickN.launch(r); else pick1.launch(r);
                    } catch (Exception e) { pickDone(new ArrayList<>()); }
                });
            }

            @JavascriptInterface
            public void volNav(boolean on) { VOLNAV = on; }

            /* reglages gardes par l'appli elle-meme (communs a toutes les pages, celles du telephone comme celles servies par le PC) */
            @JavascriptInterface public String pref(String k) { return getSharedPreferences("rsc", MODE_PRIVATE).getString(k, ""); }
            @JavascriptInterface public void setPref(String k, String v) { getSharedPreferences("rsc", MODE_PRIVATE).edit().putString(k, v).apply(); }
            @JavascriptInterface public String getPref(String k) { return getSharedPreferences("rsc", MODE_PRIVATE).getString(k, ""); }

            /* connexion Google : la page s'ouvre dans le navigateur du telephone (Google refuse les WebView), retour par rscdashboard://auth */
            @JavascriptInterface
            public void openExternal(String url) {
                runOnUiThread(() -> {
                    try { startActivity(new Intent(Intent.ACTION_VIEW, Uri.parse(url)).addFlags(Intent.FLAG_ACTIVITY_NEW_TASK)); } catch (Exception e) { }
                });
            }        // dash en direct : boutons volume + / - = page suivante / precedente

            /* ---- mises a jour automatiques (Parametres > Mises a jour) ---- */
            @JavascriptInterface
            public String updInfo() {
                try {
                    JSONObject j = new JSONObject();
                    j.put("bundled", bundled()); j.put("build", current()); j.put("ready", up().getInt("ready", 0));
                    j.put("status", ST); j.put("checked", up().getLong("checked", 0)); j.put("applied", up().getLong("applied", 0));
                    j.put("auto", up().getBoolean("auto", true));
                    return j.toString();
                } catch (Exception e) { return "{}"; }
            }
            @JavascriptInterface public void updCheck() { updCheckAsync(true); }
            @JavascriptInterface public void updApply() { runOnUiThread(() -> updApplyNow()); }
            @JavascriptInterface public void updAuto(boolean on) { up().edit().putBoolean("auto", on).apply(); }
            @JavascriptInterface public void updReset() {                 // revenir aux pages livrees avec l'APK
                cap().edit().remove("serverBasePath").apply();
                up().edit().putInt("build", 0).putInt("ready", 0).apply();
                runOnUiThread(() -> { getBridge().setServerAssetPath("public"); getBridge().getWebView().loadUrl("http://localhost/settings.html"); });
            }
        }, "RSIMNative");
        route(getIntent(), 600);                                            // + recherche de mise a jour : onResume
    }

    /* ======== galerie : photos choisies -> data: URL (reduites a 2000 px, tournees selon l'EXIF, PNG si transparence) ======== */
    private ActivityResultLauncher<PickVisualMediaRequest> pick1, pickN;
    private volatile String pickId = "";

    private void pickDone(List<Uri> uris) {
        final String id = pickId == null ? "" : pickId;
        new Thread(() -> {
            JSONArray out = new JSONArray();
            for (Uri u : uris) {
                try { String d = imgData(u); if (d != null) out.put(d); } catch (Throwable e) { /* image illisible : ignoree */ }
            }
            final String js = "window.__rsimPick&&window.__rsimPick(" + JSONObject.quote(id) + "," + out.toString() + ")";
            runOnUiThread(() -> getBridge().getWebView().evaluateJavascript(js, null));
        }).start();
    }

    private String imgData(Uri u) throws Exception {
        String mime = getContentResolver().getType(u);
        BitmapFactory.Options o = new BitmapFactory.Options(); o.inJustDecodeBounds = true;
        try (InputStream in = getContentResolver().openInputStream(u)) { BitmapFactory.decodeStream(in, null, o); }
        if (o.outWidth <= 0) return null;
        int M = 2000, ss = 1;
        while (Math.max(o.outWidth, o.outHeight) / (ss * 2) >= M) ss *= 2;
        BitmapFactory.Options o2 = new BitmapFactory.Options(); o2.inSampleSize = ss;
        Bitmap b;
        try (InputStream in = getContentResolver().openInputStream(u)) { b = BitmapFactory.decodeStream(in, null, o2); }
        if (b == null) return null;
        int rot = 0;
        if (Build.VERSION.SDK_INT >= 24) try (InputStream in = getContentResolver().openInputStream(u)) {
            int or = new android.media.ExifInterface(in).getAttributeInt(android.media.ExifInterface.TAG_ORIENTATION, 1);
            rot = or == 6 ? 90 : or == 3 ? 180 : or == 8 ? 270 : 0;
        } catch (Exception e) { }
        float k = Math.min(1f, (float) M / Math.max(b.getWidth(), b.getHeight()));
        if (k < 1f || rot != 0) {
            Matrix m = new Matrix(); m.postScale(k, k); if (rot != 0) m.postRotate(rot);
            Bitmap b2 = Bitmap.createBitmap(b, 0, 0, b.getWidth(), b.getHeight(), m, true);
            if (b2 != b) { b.recycle(); b = b2; }
        }
        boolean png = b.hasAlpha() || (mime != null && (mime.contains("png") || mime.contains("gif") || mime.contains("webp")));
        ByteArrayOutputStream bo = new ByteArrayOutputStream();
        b.compress(png ? Bitmap.CompressFormat.PNG : Bitmap.CompressFormat.JPEG, 90, bo);
        b.recycle();
        return "data:image/" + (png ? "png" : "jpeg") + ";base64," + Base64.encodeToString(bo.toByteArray(), Base64.NO_WRAP);
    }

    /* ======== mises a jour : les pages web sont telechargees depuis le site GitHub, sans reinstaller l'APK ========
       version.json (numero = nombre de commits) + update.zip (dossier web complet). Le code Android lui-meme
       (cette classe) ne change qu'en reinstallant l'APK. */
    private static final String UPD = "https://rwoodslog-dev.github.io/RSIM-DASHBOARD-/";
    private static volatile String ST = "";
    private SharedPreferences up() { return getSharedPreferences("rsimUpdate", MODE_PRIVATE); }
    private SharedPreferences cap() { return getSharedPreferences("CapWebViewSettings", MODE_PRIVATE); }

    private int bundled() {                                                  // version embarquee dans l'APK
        try (InputStream in = getAssets().open("public/version.json")) { return new JSONObject(read(in)).optInt("build", 0); }
        catch (Exception e) { return 0; }
    }
    private int current() { int b = up().getInt("build", 0); return Math.max(b, bundled()); }

    private void updPrepare() {
        try {
            SharedPreferences.Editor ce = cap().edit();
            int b = up().getInt("build", 0), r = up().getInt("ready", 0);
            File dl = new File(getFilesDir(), "web/" + r);
            if (r > b && r > bundled() && new File(dl, "index.html").exists()) {          // telechargee la fois d'avant : appliquee maintenant
                ce.putString("serverBasePath", dl.getAbsolutePath());
                up().edit().putInt("build", r).putLong("applied", System.currentTimeMillis()).apply(); b = r;
            }
            String p = cap().getString("serverBasePath", null);
            if (p != null && new File(p, "index.html").exists() && !new File(p, "simhub").exists())    // version deja appliquee sans les dashs SimHub
                copyAssets("public/simhub", new File(p, "simhub"));
            if (b <= bundled() || p == null || !new File(p, "index.html").exists()) {      // APK plus recent (reinstalle) : pages de l'APK
                ce.remove("serverBasePath"); up().edit().putInt("build", 0).apply();
            }
            android.content.pm.PackageInfo pi = getPackageManager().getPackageInfo(getPackageName(), 0);   // Capacitor : "meme APK" -> garde le dossier
            ce.putString("lastBinaryVersionCode", Integer.toString(Build.VERSION.SDK_INT >= 28 ? (int) pi.getLongVersionCode() : pi.versionCode))
              .putString("lastBinaryVersionName", pi.versionName).apply();
        } catch (Exception e) { /* au pire : pages de l'APK */ }
    }

    private void copyAssets(String path, File dst) {                          // copie un dossier des assets de l'APK
        try {
            String[] list = getAssets().list(path);
            if (list == null || list.length == 0) {
                dst.getParentFile().mkdirs();
                try (InputStream in = getAssets().open(path); FileOutputStream o = new FileOutputStream(dst)) { byte[] b = new byte[65536]; int n; while ((n = in.read(b)) > 0) o.write(b, 0, n); }
                return;
            }
            dst.mkdirs();
            for (String n : list) copyAssets(path + "/" + n, new File(dst, n));
        } catch (Exception e) { /* dossier absent : rien */ }
    }

    private static volatile boolean BUSY = false;
    private void updCheckAsync(final boolean manual) {
        if (BUSY) return; BUSY = true;
        new Thread(() -> {
            try {
                ST = "Recherche…";
                JSONObject v = new JSONObject(read(open(UPD + "version.json?t=" + System.currentTimeMillis())));
                int nb = v.optInt("build", 0);
                up().edit().putLong("checked", System.currentTimeMillis()).apply();
                if (nb <= current()) { ST = "À jour"; return; }
                if (up().getInt("ready", 0) == nb && new File(getFilesDir(), "web/" + nb + "/index.html").exists()) { ST = "Prête"; autoApply(manual); return; }
                ST = "Téléchargement de la version " + nb + "…";
                File tmp = new File(getFilesDir(), "web/tmp"), dst = new File(getFilesDir(), "web/" + nb);
                del(tmp); tmp.mkdirs();
                try (ZipInputStream z = new ZipInputStream(new BufferedInputStream(open(UPD + "update.zip?t=" + nb)))) {
                    ZipEntry e; byte[] buf = new byte[65536];
                    String root = tmp.getCanonicalPath() + File.separator;
                    while ((e = z.getNextEntry()) != null) {
                        File f = new File(tmp, e.getName());
                        if (!f.getCanonicalPath().startsWith(root)) continue;              // securite : pas de sortie du dossier
                        if (e.isDirectory()) { f.mkdirs(); continue; }
                        f.getParentFile().mkdirs();
                        try (FileOutputStream o = new FileOutputStream(f)) { int n; while ((n = z.read(buf)) > 0) o.write(buf, 0, n); }
                    }
                }
                if (!new File(tmp, "index.html").exists()) { ST = "Échec : paquet incomplet"; return; }
                if (!new File(tmp, "simhub").exists()) copyAssets("public/simhub", new File(tmp, "simhub"));   // dashs SimHub livres avec l'APK
                del(dst); if (!tmp.renameTo(dst)) { ST = "Échec : écriture"; return; }
                File[] old = new File(getFilesDir(), "web").listFiles();                    // menage : garde l'actuelle et la nouvelle
                if (old != null) for (File f : old) { String n = f.getName(); if (!n.equals("" + nb) && !n.equals("" + up().getInt("build", 0))) del(f); }
                up().edit().putInt("ready", nb).apply();
                ST = "Prête";
                autoApply(manual);
            } catch (Exception e) { ST = "Pas de connexion internet (" + e.getClass().getSimpleName() + ")"; }
            finally { BUSY = false; }
        }).start();
    }

    /* appliquee tout de suite si on est sur le menu ou les parametres, sinon a la prochaine ouverture (pas de coupure en pleine course) */
    private void autoApply(boolean manual) {
        runOnUiThread(() -> {
            String u = String.valueOf(getBridge().getWebView().getUrl());
            if (manual || u.matches(".*/(index\\.html.*|settings\\.html.*|mode\\.html.*)?$")) updApplyNow();
        });
    }

    private void updApplyNow() {
        int r = up().getInt("ready", 0);
        File d = new File(getFilesDir(), "web/" + r);
        if (r <= current() || !new File(d, "index.html").exists()) return;
        cap().edit().putString("serverBasePath", d.getAbsolutePath()).apply();
        up().edit().putInt("build", r).putLong("applied", System.currentTimeMillis()).apply();
        ST = "Version " + r + " appliquée";
        getBridge().setServerBasePath(d.getAbsolutePath());                 // Capacitor recharge la page avec la nouvelle version
    }

    private static InputStream open(String u) throws Exception {
        HttpURLConnection c = (HttpURLConnection) new URL(u).openConnection();
        c.setUseCaches(false); c.setConnectTimeout(8000); c.setReadTimeout(20000);
        if (c.getResponseCode() != 200) throw new Exception("HTTP " + c.getResponseCode());
        return c.getInputStream();
    }
    private static String read(InputStream in) throws Exception {
        ByteArrayOutputStream o = new ByteArrayOutputStream(); byte[] b = new byte[8192]; int n;
        while ((n = in.read(b)) > 0) o.write(b, 0, n); in.close(); return o.toString("UTF-8");
    }
    private static void del(File f) {
        File[] l = f.listFiles(); if (l != null) for (File x : l) del(x);
        f.delete();
    }

    /* raccourcis "Télécommande" / "Dash" : ouvre directement la bonne page */
    @Override
    public void onNewIntent(Intent intent) {
        super.onNewIntent(intent);
        setIntent(intent);
        route(intent, 0);
    }

    private void route(Intent it, long delay) {
        if (it == null) return;
        Uri u = it.getData();
        if (u != null && "rscdashboard".equals(u.getScheme()) && "auth".equals(u.getHost())) {      // retour de la connexion Google
            final String frag = u.getEncodedFragment() != null ? "#" + u.getEncodedFragment() : "", q = u.getEncodedQuery() != null ? "&" + u.getEncodedQuery() : "";
            if (getBridge() != null) getBridge().getWebView().postDelayed(() -> getBridge().getWebView().loadUrl("http://localhost/settings.html?auth=1&local" + q + frag), delay);
            return;
        }
        if (u == null || !"rsim".equals(u.getScheme())) return;
        final String page = "remote".equals(u.getHost()) ? "remote.html" : "dash".equals(u.getHost()) ? "live.html?show=live" : null;
        if (page == null || getBridge() == null) return;
        getBridge().getWebView().postDelayed(() -> getBridge().getWebView().loadUrl("http://localhost/" + page), delay);
    }

    @Override
    public void onResume() {
        super.onResume();
        if (up().getBoolean("auto", true) && System.currentTimeMillis() - up().getLong("checked", 0) > 30 * 60000L) updCheckAsync(false);
    }

    @Override
    public void onWindowFocusChanged(boolean hasFocus) {
        super.onWindowFocusChanged(hasFocus);
        if (hasFocus) immersive();
    }

    private void immersive() {
        Window w = getWindow();
        w.addFlags(WindowManager.LayoutParams.FLAG_KEEP_SCREEN_ON);
        if (Build.VERSION.SDK_INT >= 28) {
            WindowManager.LayoutParams lp = w.getAttributes();
            lp.layoutInDisplayCutoutMode = WindowManager.LayoutParams.LAYOUT_IN_DISPLAY_CUTOUT_MODE_SHORT_EDGES;
            w.setAttributes(lp);
        }
        if (Build.VERSION.SDK_INT >= 30) {
            w.setDecorFitsSystemWindows(false);
            WindowInsetsController c = w.getInsetsController();
            if (c != null) {
                c.hide(WindowInsets.Type.statusBars() | WindowInsets.Type.navigationBars());
                c.setSystemBarsBehavior(WindowInsetsController.BEHAVIOR_SHOW_TRANSIENT_BARS_BY_SWIPE);
            }
        } else {
            w.getDecorView().setSystemUiVisibility(View.SYSTEM_UI_FLAG_IMMERSIVE_STICKY | View.SYSTEM_UI_FLAG_FULLSCREEN
                    | View.SYSTEM_UI_FLAG_HIDE_NAVIGATION | View.SYSTEM_UI_FLAG_LAYOUT_STABLE
                    | View.SYSTEM_UI_FLAG_LAYOUT_HIDE_NAVIGATION | View.SYSTEM_UI_FLAG_LAYOUT_FULLSCREEN);
        }
    }
}
