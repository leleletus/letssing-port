package dev.letssing.mic;

import android.app.Activity;
import android.app.AlertDialog;
import android.app.PendingIntent;
import android.content.BroadcastReceiver;
import android.content.Context;
import android.content.Intent;
import android.content.IntentFilter;
import android.content.pm.PackageInstaller;
import android.net.Uri;
import android.os.Build;
import android.os.Handler;
import android.os.Looper;
import android.provider.Settings;
import android.util.Log;

import org.json.JSONArray;
import org.json.JSONObject;

import java.io.ByteArrayOutputStream;
import java.io.File;
import java.io.FileInputStream;
import java.io.FileOutputStream;
import java.io.IOException;
import java.io.InputStream;
import java.io.OutputStream;
import java.net.URL;
import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.util.Locale;
import java.util.regex.Matcher;
import java.util.regex.Pattern;

import javax.net.ssl.HttpsURLConnection;

/**
 * Versiones nuevas de CantaMic. Una vez por arranque (y con el botón de Ajustes) mira la última versión publicada en GitHub; si
 * trae un CantaMic-X.Y.apk más nuevo, lo ofrece. Lo descarga a la caché, comprueba su tamaño y su SHA-256 y lo instala: Android
 * pide confirmación y solo acepta un APK con la misma firma. Sin internet no dice nada.
 */
final class AppUpdate {
    private static final String TAG = "CantaMic";
    private static final String LATEST = "https://api.github.com/repos/" + BuildInfo.UPDATE_REPO + "/releases/latest";
    private static final String DOWNLOADS = "https://github.com/" + BuildInfo.UPDATE_REPO + "/releases/download/";
    private static final Pattern ASSET = Pattern.compile("CantaMic-(\\d{1,4}(?:\\.\\d{1,4}){1,2})\\.apk");
    private static final Pattern DIGEST = Pattern.compile("sha256:([0-9a-f]{64})");
    private static final long MAX_APK = 64L << 20;
    private static final String ACTION = ".INSTALL_STATUS";
    private static final Handler UI = new Handler(Looper.getMainLooper());

    private static boolean checkedThisStart, busy, receiverOn;
    private static File waiting;        // descarga comprobada que espera el permiso de instalar

    /** Una versión publicada más nueva que esta. */
    private static final class Offer {
        String version, url, sha256;
        long size;
    }

    private AppUpdate() {}

    /** Solo en las compilaciones que dicen dónde se publican sus versiones (build.sh, LS_APP_UPDATE_REPO). */
    static boolean enabled() {
        return !BuildInfo.UPDATE_REPO.isEmpty();
    }

    static void onStart(Activity a) {
        if (checkedThisStart || !enabled()) return;
        checkedThisStart = true;
        check(a, false);
    }

    /** loud: lo pidió el usuario, así que también se le dice que no hay nada nuevo o que falló. */
    static void check(Activity a, boolean loud) {
        if (busy) return;
        busy = true;
        final String mine = version(a);
        new Thread(() -> {
            Offer o = null;
            String fail = null;
            try {
                o = latest(mine);
            } catch (Exception e) {
                Log.w(TAG, "versiones nuevas: " + e);
                fail = "No pude mirar si hay una versión nueva. Revisa tu internet.";
            }
            final Offer offer = o;
            final String error = fail;
            UI.post(() -> {
                busy = false;
                if (gone(a)) return;
                if (offer != null) offer(a, offer, mine);
                else if (loud) message(a, "Versión nueva", error != null ? error : "Ya tienes la última versión (" + mine + ").");
            });
        }, "cantamic-update").start();
    }

    /** MainActivity.onResume: el usuario vuelve de dar el permiso de instalar. */
    static void resume(Activity a) {
        File f = waiting;
        if (f == null) return;
        waiting = null;
        if (f.isFile() && a.getPackageManager().canRequestPackageInstalls()) install(a, f);
        else f.delete();
    }

    // --- comprobar ---

    private static Offer latest(String mine) throws Exception {
        HttpsURLConnection c = open(LATEST, 6000, 8000);
        JSONObject r;
        try (InputStream in = c.getInputStream(); ByteArrayOutputStream out = new ByteArrayOutputStream()) {
            copy(in, out, 2 << 20, null);
            r = new JSONObject(new String(out.toByteArray(), StandardCharsets.UTF_8));
        } finally {
            c.disconnect();
        }
        return pick(r, mine);
    }

    /** El CantaMic de esa versión, si es más nuevo que este y se puede comprobar; si no, null. */
    private static Offer pick(JSONObject release, String mine) {
        JSONArray assets = release.optJSONArray("assets");
        for (int i = 0; assets != null && i < assets.length(); i++) {
            JSONObject x = assets.optJSONObject(i);
            if (x == null) continue;
            Matcher name = ASSET.matcher(x.optString("name")), sha = DIGEST.matcher(x.optString("digest"));
            if (!name.matches() || compare(name.group(1), mine) <= 0) continue;
            Offer o = new Offer();
            o.version = name.group(1);
            o.url = x.optString("browser_download_url");
            o.size = x.optLong("size");
            if (!sha.matches() || !o.url.startsWith(DOWNLOADS) || o.size <= 0 || o.size > MAX_APK) continue;
            o.sha256 = sha.group(1);
            return o;
        }
        return null;
    }

    /** Por partes y como números: 2.10 es más nueva que 2.9. */
    private static int compare(String a, String b) {
        String[] x = a.split("\\."), y = b.split("\\.");
        for (int i = 0; i < Math.max(x.length, y.length); i++) {
            int d = part(x, i) - part(y, i);
            if (d != 0) return d;
        }
        return 0;
    }

    private static int part(String[] v, int i) {
        try {
            return i < v.length ? Integer.parseInt(v[i]) : 0;
        } catch (NumberFormatException e) {
            return 0;
        }
    }

    private static void offer(Activity a, Offer o, String mine) {
        new AlertDialog.Builder(a).setTitle("CantaMic " + o.version)
                .setMessage("Hay una versión nueva (tienes la " + mine + "). Se descargan "
                        + String.format(Locale.ROOT, "%.1f", o.size / 1048576.0) + " MB y Android te pedirá confirmar.")
                .setPositiveButton("Actualizar", (d, w) -> download(a, o))
                .setNegativeButton("Ahora no", null).show();
    }

    // --- descargar e instalar ---

    private static void download(Activity a, Offer o) {
        if (busy) return;
        busy = true;
        AlertDialog wait = new AlertDialog.Builder(a).setMessage("Descargando CantaMic " + o.version + "…").setCancelable(false).show();
        Context app = a.getApplicationContext();
        new Thread(() -> {
            File got = null;
            try {
                got = fetch(app, o);
            } catch (Exception e) {
                Log.w(TAG, "descarga de la versión nueva: " + e);
            }
            final File apk = got;
            UI.post(() -> {
                busy = false;
                if (gone(a)) return;
                wait.dismiss();
                if (apk == null) message(a, "No se pudo actualizar", "La descarga falló o no es la publicada. Sigues con tu versión.");
                else install(a, apk);
            });
        }, "cantamic-download").start();
    }

    private static File fetch(Context app, Offer o) throws Exception {
        File apk = new File(app.getCacheDir(), "cantamic-nueva.apk");
        MessageDigest md = MessageDigest.getInstance("SHA-256");
        HttpsURLConnection c = open(o.url, 15000, 30000);
        long n;
        try (InputStream in = c.getInputStream(); OutputStream out = new FileOutputStream(apk)) {
            n = copy(in, out, o.size, md);
        } finally {
            c.disconnect();
        }
        StringBuilder hex = new StringBuilder();
        for (byte b : md.digest()) hex.append(String.format(Locale.ROOT, "%02x", b));
        if (n != o.size || !hex.toString().equals(o.sha256)) {
            apk.delete();
            throw new IOException("no coincide con la publicada (" + n + " bytes)");
        }
        return apk;
    }

    private static void install(Activity a, File apk) {
        if (!a.getPackageManager().canRequestPackageInstalls()) {
            new AlertDialog.Builder(a).setTitle("Permite instalar")
                    .setMessage("Para actualizarse, CantaMic necesita el permiso de instalar apps. Actívalo y vuelve aquí.")
                    .setPositiveButton("Abrir ajustes", (d, w) -> {
                        waiting = apk;
                        a.startActivity(new Intent(Settings.ACTION_MANAGE_UNKNOWN_APP_SOURCES, Uri.parse("package:" + a.getPackageName())));
                    })
                    .setNegativeButton("Cancelar", (d, w) -> apk.delete()).setCancelable(false).show();
            return;
        }
        try {
            commit(a.getApplicationContext(), apk);
        } catch (IOException | RuntimeException e) {
            Log.w(TAG, "instalar la versión nueva: " + e);
            message(a, "No se pudo actualizar", "Android no aceptó la instalación. Sigues con tu versión.");
        } finally {
            apk.delete();       // la sesión de instalación tiene su propia copia
        }
    }

    private static void commit(Context app, File apk) throws IOException {
        listen(app);
        PackageInstaller pi = app.getPackageManager().getPackageInstaller();
        PackageInstaller.SessionParams sp = new PackageInstaller.SessionParams(PackageInstaller.SessionParams.MODE_FULL_INSTALL);
        sp.setAppPackageName(app.getPackageName());
        sp.setSize(apk.length());
        int id = pi.createSession(sp);
        try (PackageInstaller.Session s = pi.openSession(id)) {
            try (InputStream in = new FileInputStream(apk); OutputStream out = s.openWrite("base.apk", 0, apk.length())) {
                copy(in, out, MAX_APK, null);
                s.fsync(out);
            }
            Intent i = new Intent(app.getPackageName() + ACTION).setPackage(app.getPackageName());
            int mutable = Build.VERSION.SDK_INT >= 31 ? PendingIntent.FLAG_MUTABLE : 0;     // el instalador añade su resultado
            s.commit(PendingIntent.getBroadcast(app, id, i, PendingIntent.FLAG_UPDATE_CURRENT | mutable).getIntentSender());
        } catch (IOException | RuntimeException e) {
            pi.abandonSession(id);
            throw e;
        }
    }

    /** Android contesta aquí: primero pide que el usuario confirme; si se instala, cierra la app él mismo. */
    private static void listen(Context app) {
        if (receiverOn) return;
        receiverOn = true;
        BroadcastReceiver r = new BroadcastReceiver() {
            @Override
            public void onReceive(Context c, Intent i) {
                int st = i.getIntExtra(PackageInstaller.EXTRA_STATUS, PackageInstaller.STATUS_FAILURE);
                if (st == PackageInstaller.STATUS_PENDING_USER_ACTION) {
                    Intent ask = i.getParcelableExtra(Intent.EXTRA_INTENT);
                    if (ask != null) app.startActivity(ask.addFlags(Intent.FLAG_ACTIVITY_NEW_TASK));
                } else if (st != PackageInstaller.STATUS_SUCCESS) {
                    Log.w(TAG, "instalación: " + st + " " + i.getStringExtra(PackageInstaller.EXTRA_STATUS_MESSAGE));
                }
            }
        };
        IntentFilter f = new IntentFilter(app.getPackageName() + ACTION);
        if (Build.VERSION.SDK_INT >= 33) app.registerReceiver(r, f, Context.RECEIVER_NOT_EXPORTED);
        else app.registerReceiver(r, f);
    }

    // --- utilidades ---

    static String version(Context c) {
        try {
            return c.getPackageManager().getPackageInfo(c.getPackageName(), 0).versionName;
        } catch (Exception e) {
            return "0";
        }
    }

    private static HttpsURLConnection open(String url, int connectMs, int readMs) throws IOException {
        HttpsURLConnection c = (HttpsURLConnection) new URL(url).openConnection();
        c.setRequestProperty("User-Agent", "CantaMic");
        c.setConnectTimeout(connectMs);
        c.setReadTimeout(readMs);
        int code = c.getResponseCode();
        if (code != 200) {
            c.disconnect();
            throw new IOException("HTTP " + code);
        }
        return c;
    }

    private static long copy(InputStream in, OutputStream out, long max, MessageDigest md) throws IOException {
        byte[] b = new byte[1 << 16];
        long n = 0;
        for (int k; (k = in.read(b)) > 0; ) {
            if ((n += k) > max) throw new IOException("más grande de lo esperado");
            out.write(b, 0, k);
            if (md != null) md.update(b, 0, k);
        }
        return n;
    }

    private static boolean gone(Activity a) {
        return a.isFinishing() || a.isDestroyed();
    }

    private static void message(Activity a, String title, String text) {
        new AlertDialog.Builder(a).setTitle(title).setMessage(text).setPositiveButton("Entendido", null).show();
    }
}
