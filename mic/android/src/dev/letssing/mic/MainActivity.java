package dev.letssing.mic;

import android.Manifest;
import android.app.Activity;
import android.app.AlertDialog;
import android.content.Intent;
import android.content.SharedPreferences;
import android.content.pm.PackageManager;
import android.graphics.Color;
import android.graphics.Typeface;
import android.os.Build;
import android.os.Bundle;
import android.os.Handler;
import android.os.Looper;
import android.text.InputFilter;
import android.text.InputType;
import android.view.Gravity;
import android.view.View;
import android.view.ViewGroup;
import android.view.WindowManager;
import android.widget.EditText;
import android.widget.FrameLayout;
import android.widget.LinearLayout;
import android.widget.ScrollView;
import android.widget.TextView;

import org.json.JSONArray;
import org.json.JSONObject;

import java.net.InetAddress;
import java.security.SecureRandom;
import java.util.ArrayList;
import java.util.List;
import java.util.Locale;

/**
 * CantaMic: el celular como micrófono de Let's Sing y control de las salas para cantar a distancia.
 * Pestañas: Micrófono (voz por Wi-Fi al juego), Sala (crear o unirse con un código, vincular la consola, marcador en
 * vivo, salida sincronizada) y Ajustes.
 */
public class MainActivity extends Activity implements RoomClient.Listener {
    /** Servidor de fábrica: lo fija build.sh (LS_APP_SERVER de config.env); vacío = el usuario lo escribe en Ajustes. */
    static final String DEFAULT_SERVER = BuildInfo.DEFAULT_SERVER;
    static final int DEFAULT_PORT = 47900;
    private static final int REQ_MIC = 1;

    private final Handler ui = new Handler(Looper.getMainLooper());
    private SharedPreferences prefs;
    private RoomClient room;

    private FrameLayout content;
    private final TextView[] tabs = new TextView[3];
    private int tab;
    private View micPage, roomPage, settingsPage;
    private TextView countdown, serverDot;
    private FrameLayout countdownLayer;
    private final java.util.HashMap<String, Bar> bars = new java.util.HashMap<>();

    // Micrófono
    private LevelRing ring;
    private TextView micStatus, micHost, micButton, gainText;

    // Sala
    private LinearLayout roomOut, roomIn, membersBox, resultsBox;
    private EditText codeField;
    private TextView roomCode, roomConn, consoleText, songTitle, songState, startButton, roomHint;
    private TextView consoleState, addFriendsButton;
    private Discovery.Found consoleNow;     // último estado que contestó la consola (cada 2 s en una sala)
    private long lastConsolePoll;
    private JSONObject lastRoom;
    private String myCode = "";
    private boolean amHost;
    private long goLocal;

    // Ajustes
    private EditText nameField, serverField, portField, micIpField;

    @Override
    protected void onCreate(Bundle saved) {
        super.onCreate(saved);
        prefs = getSharedPreferences("cantamic", MODE_PRIVATE);
        if (!prefs.contains("link")) {
            byte[] b = new byte[6];
            new SecureRandom().nextBytes(b);
            StringBuilder sb = new StringBuilder();
            for (byte x : b) sb.append(String.format(Locale.ROOT, "%02x", x));
            prefs.edit().putString("link", sb.toString()).apply();
        }
        if (!prefs.contains("name")) prefs.edit().putString("name", Build.MODEL).apply();
        getWindow().setStatusBarColor(Ui.BG_TOP);
        getWindow().setNavigationBarColor(Ui.BG_BOTTOM);
        room = RoomClient.get();
        room.setListener(this);

        FrameLayout root = new FrameLayout(this);
        root.setBackground(Ui.background());
        LinearLayout col = Ui.column(this);
        root.addView(col, new FrameLayout.LayoutParams(-1, -1));

        LinearLayout header = Ui.row(this);
        header.setPadding(dp(22), dp(18), dp(22), dp(6));
        TextView logo = Ui.text(this, "CantaMic", 26, Color.WHITE, true);
        logo.setTypeface(Typeface.create("sans-serif-black", Typeface.BOLD));
        header.addView(logo, Ui.weight(1));
        serverDot = Ui.chip(this, "Sin sala", Color.argb(50, 255, 255, 255));
        header.addView(serverDot);
        col.addView(header);

        content = new FrameLayout(this);
        col.addView(content, new LinearLayout.LayoutParams(-1, 0, 1));

        LinearLayout nav = Ui.row(this);
        nav.setPadding(dp(14), dp(8), dp(14), dp(14));
        String[] names = {"Micrófono", "Sala", "Ajustes"};
        for (int i = 0; i < 3; i++) {
            final int k = i;
            tabs[i] = Ui.text(this, names[i], 15, Ui.TEXT_DIM, true);
            tabs[i].setGravity(Gravity.CENTER);
            tabs[i].setPadding(0, dp(12), 0, dp(12));
            tabs[i].setOnClickListener(v -> showTab(k));
            LinearLayout.LayoutParams lp = Ui.weight(1);
            lp.leftMargin = lp.rightMargin = dp(4);
            nav.addView(tabs[i], lp);
        }
        col.addView(nav);

        countdown = Ui.text(this, "", 120, Color.WHITE, true);
        countdown.setTypeface(Typeface.create("sans-serif-black", Typeface.BOLD));
        countdown.setGravity(Gravity.CENTER);
        countdownLayer = new FrameLayout(this);
        countdownLayer.setBackgroundColor(Color.argb(215, 20, 6, 40));
        countdownLayer.setVisibility(View.GONE);
        countdownLayer.setClickable(true);
        countdownLayer.addView(countdown, new FrameLayout.LayoutParams(-1, -2, Gravity.CENTER));
        root.addView(countdownLayer, new FrameLayout.LayoutParams(-1, -1));

        micPage = buildMicPage();
        roomPage = buildRoomPage();
        settingsPage = buildSettingsPage();
        root.setOnApplyWindowInsetsListener((v, insets) -> {
            int top = insets.getSystemWindowInsetTop(), bottom = insets.getSystemWindowInsetBottom();
            col.setPadding(0, top, 0, bottom);
            return insets.consumeSystemWindowInsets();
        });
        // no autofill: the name and server fields are not a login (Samsung Pass offered to save them as one)
        if (Build.VERSION.SDK_INT >= 26) root.setImportantForAutofill(View.IMPORTANT_FOR_AUTOFILL_NO_EXCLUDE_DESCENDANTS);
        setContentView(root);
        showTab(saved != null ? saved.getInt("tab", 0) : 0);
        ui.post(tick);

        String code = prefs.getString("room_code", "");
        if (!code.isEmpty()) connectRoom(code, false);
        if (Build.VERSION.SDK_INT >= 33 && checkSelfPermission(Manifest.permission.POST_NOTIFICATIONS)
                != PackageManager.PERMISSION_GRANTED) {
            requestPermissions(new String[]{Manifest.permission.POST_NOTIFICATIONS}, 2);
        }
        AppUpdate.onStart(this);
    }

    @Override
    protected void onResume() {
        super.onResume();
        AppUpdate.resume(this);
    }

    @Override
    protected void onSaveInstanceState(Bundle out) {
        super.onSaveInstanceState(out);
        out.putInt("tab", tab);
    }

    @Override
    protected void onDestroy() {
        ui.removeCallbacks(tick);
        room.setListener(null);
        super.onDestroy();
    }

    private int dp(float v) {
        return Ui.dp(this, v);
    }

    private void showTab(int k) {
        tab = k;
        content.removeAllViews();
        View page = k == 0 ? micPage : k == 1 ? roomPage : settingsPage;
        if (page.getParent() != null) ((ViewGroup) page.getParent()).removeView(page);
        content.addView(page, new FrameLayout.LayoutParams(-1, -1));
        for (int i = 0; i < 3; i++) {
            tabs[i].setTextColor(i == k ? Color.WHITE : Ui.TEXT_DIM);
            tabs[i].setBackground(i == k ? Ui.round(Color.argb(46, 255, 255, 255), dp(22)) : null);
        }
    }

    private ScrollView scroller(LinearLayout inner) {
        ScrollView sv = new ScrollView(this);
        sv.setFillViewport(true);
        inner.setPadding(dp(18), dp(8), dp(18), dp(24));
        sv.addView(inner);
        return sv;
    }

    private String myName() {
        String n = prefs.getString("name", "").trim();
        return n.isEmpty() ? "Celular" : n;
    }

    // ------------------------------------------------------------------ Micrófono

    private View buildMicPage() {
        LinearLayout l = Ui.column(this);
        LinearLayout card = Ui.cardColumn(this);
        ring = new LevelRing(this);
        card.addView(ring, new LinearLayout.LayoutParams(-1, -2));
        micStatus = Ui.text(this, "Pulsa Cantar y tu celular será un micrófono del juego.", 16, Ui.TEXT_DIM, false);
        micStatus.setGravity(Gravity.CENTER);
        card.addView(micStatus, Ui.matchWrap(this, 8));
        l.addView(card, Ui.matchWrap(this, 6));

        micButton = Ui.button(this, "Cantar", Ui.ACCENT, v -> toggleMic());
        micButton.setTextSize(22);
        l.addView(micButton, Ui.matchWrap(this, 16));

        LinearLayout hostRow = Ui.cardColumn(this);
        LinearLayout r1 = Ui.row(this);
        LinearLayout txt = Ui.column(this);
        txt.addView(Ui.text(this, "Juego", 13, Ui.TEXT_DIM, true));
        micHost = Ui.text(this, "", 16, Color.WHITE, false);
        txt.addView(micHost);
        r1.addView(txt, Ui.weight(1));
        r1.addView(Ui.ghostButton(this, "Elegir", v -> pickMicHost()));
        hostRow.addView(r1);

        LinearLayout r2 = Ui.row(this);
        LinearLayout t2 = Ui.column(this);
        t2.addView(Ui.text(this, "Volumen del micrófono", 13, Ui.TEXT_DIM, true));
        gainText = Ui.text(this, "", 16, Color.WHITE, false);
        t2.addView(gainText);
        r2.addView(t2, Ui.weight(1));
        TextView minus = Ui.ghostButton(this, "–", v -> changeGain(-1));
        TextView plus = Ui.ghostButton(this, "+", v -> changeGain(+1));
        minus.setTextSize(22);
        plus.setTextSize(22);
        r2.addView(minus, new LinearLayout.LayoutParams(dp(56), dp(48)));
        LinearLayout.LayoutParams pp = new LinearLayout.LayoutParams(dp(56), dp(48));
        pp.leftMargin = dp(8);
        r2.addView(plus, pp);
        hostRow.addView(r2, Ui.matchWrap(this, 14));
        l.addView(hostRow, Ui.matchWrap(this, 16));

        l.addView(helpCard("Cómo usar el celular como micrófono", new String[]{
                "Abre el juego hasta el menú principal. Arriba a la derecha aparece su código (por ejemplo 48-570).",
                "Pulsa Cantar: CantaMic encuentra el juego en tu Wi-Fi. Si no, Elegir > Escribir el código del juego.",
                "En la selección de jugadores canta un «aaa» largo: el juego te asigna el jugador y su color.",
                "Sostén el celular a un palmo de la boca. Sigue funcionando con la pantalla apagada."}),
                Ui.matchWrap(this, 16));
        updateGainText();
        refreshMicHost();
        return scroller(l);
    }

    private float gain() {
        return prefs.getFloat("gain", 1f);
    }

    private void changeGain(int dir) {
        float[] steps = {0.5f, 0.75f, 1f, 1.5f, 2f, 3f, 4f};
        float g = gain();
        int i = 0;
        while (i < steps.length - 1 && steps[i] < g - 0.01f) i++;
        i = Math.max(0, Math.min(steps.length - 1, i + dir));
        prefs.edit().putFloat("gain", steps[i]).apply();
        MicService.gain = steps[i];
        updateGainText();
    }

    private void updateGainText() {
        float g = gain();
        String s = g == (int) g ? String.valueOf((int) g) : String.valueOf(g);
        gainText.setText("×" + s + (g == 1f ? " (normal)" : g > 1f ? " (más fuerte)" : " (más suave)"));
    }

    private void toggleMic() {
        if (MicService.isRunning()) {
            MicService.stop(this);
            return;
        }
        if (checkSelfPermission(Manifest.permission.RECORD_AUDIO) != PackageManager.PERMISSION_GRANTED) {
            requestPermissions(new String[]{Manifest.permission.RECORD_AUDIO}, REQ_MIC);
            return;
        }
        startMic();
    }

    private void startMic() {
        String ip = prefs.getString("mic_ip", "");
        MicService.hostName = prefs.getString("mic_name", "");
        MicService.message = "";
        MicService.state = MicService.SEARCHING;
        MicService.start(this, ip, prefs.getInt("mic_port", 47801), myName(), gain(), prefs.getString("mic_code", ""));
    }

    @Override
    public void onRequestPermissionsResult(int code, String[] perms, int[] results) {
        if (code != REQ_MIC) return;
        if (results.length > 0 && results[0] == PackageManager.PERMISSION_GRANTED) startMic();
        else micStatus.setText("Sin permiso de micrófono no se puede cantar. Actívalo en los ajustes del celular.");
    }

    private void pickMicHost() {
        micHost.setText("Buscando…");
        new Thread(() -> {
            List<Discovery.Found> games = new ArrayList<>();
            for (Discovery.Found f : Discovery.findGames(myName(), 1200)) if (f.cport > 0) games.add(f);
            List<Discovery.Found> hosts = Discovery.findMicHosts(myName(), 1000);
            ui.post(() -> {
                List<String> labels = new ArrayList<>();
                List<Runnable> actions = new ArrayList<>();
                labels.add("Automático (el primero que encuentre)");
                actions.add(() -> prefs.edit().putString("mic_ip", "").putString("mic_name", "")
                        .putString("mic_code", "").apply());
                for (Discovery.Found f : games) {
                    labels.add(describe(f) + " · micrófono del juego (código " + f.ccode + ")");
                    actions.add(() -> prefs.edit().putString("mic_ip", f.addr.getHostAddress()).putInt("mic_port", f.cport)
                            .putString("mic_name", describe(f)).putString("mic_code", f.ccode).apply());
                }
                for (Discovery.Found f : hosts) {
                    labels.add(f.name + " · receptor  ·  " + f.addr.getHostAddress());
                    actions.add(() -> prefs.edit().putString("mic_ip", f.addr.getHostAddress()).putInt("mic_port", f.port)
                            .putString("mic_name", f.name).putString("mic_code", "").apply());
                }
                labels.add("Escribir el código del juego…");
                actions.add(this::askGameCode);
                labels.add("Escribir la IP de un receptor…");
                actions.add(this::askMicIp);
                new AlertDialog.Builder(this, android.R.style.Theme_DeviceDefault_Dialog_Alert)
                        .setTitle(games.isEmpty() && hosts.isEmpty() ? "No encontré ningún juego en tu Wi-Fi"
                                : "¿A qué juego te conectas?")
                        .setItems(labels.toArray(new String[0]), (d, which) -> {
                            actions.get(which).run();
                            refreshMicHost();
                            if (MicService.isRunning()) startMic();
                        })
                        .setOnCancelListener(d -> refreshMicHost())
                        .show();
            });
        }, "scan").start();
    }

    /** El código que el juego muestra en el menú principal, arriba a la derecha ("Code appli"), p. ej. 48-570. */
    private void askGameCode() {
        EditText e = Ui.field(this, prefs.getString("mic_code", ""), "48-570");
        e.setInputType(InputType.TYPE_CLASS_PHONE);
        new AlertDialog.Builder(this, android.R.style.Theme_DeviceDefault_Dialog_Alert)
                .setTitle("Código del juego")
                .setMessage("Está en el menú principal del juego, arriba a la derecha.")
                .setView(e)
                .setPositiveButton("Conectar", (d, w) -> {
                    String code = CompanionClient.normalizeCode(e.getText().toString());
                    InetAddress ip = CompanionClient.addressFromCode(code, Discovery.localAddress());
                    if (ip == null) {
                        micStatus.setText("Ese código no parece del juego (por ejemplo 48-570), o el celular no está en "
                                + "una Wi-Fi.");
                        return;
                    }
                    prefs.edit().putString("mic_ip", ip.getHostAddress()).putInt("mic_port", CompanionClient.DEFAULT_PORT)
                            .putString("mic_name", "Juego " + code).putString("mic_code", code).apply();
                    refreshMicHost();
                    if (MicService.isRunning()) startMic();
                    else toggleMic();
                }).setNegativeButton("Cancelar", null).show();
    }

    private void askMicIp() {
        EditText e = Ui.field(this, prefs.getString("mic_ip", ""), "192.168.1.20");
        e.setInputType(InputType.TYPE_CLASS_TEXT | InputType.TYPE_TEXT_VARIATION_URI);
        new AlertDialog.Builder(this, android.R.style.Theme_DeviceDefault_Dialog_Alert).setTitle("IP del juego")
                .setView(e)
                .setPositiveButton("Guardar", (d, w) -> {
                    String ip = e.getText().toString().trim();
                    prefs.edit().putString("mic_ip", ip).putInt("mic_port", 47801).putString("mic_name", ip)
                            .putString("mic_code", "").apply();
                    refreshMicHost();
                }).setNegativeButton("Cancelar", null).show();
    }

    private void refreshMicHost() {
        String ip = prefs.getString("mic_ip", "");
        String name = prefs.getString("mic_name", ip);
        micHost.setText(ip.isEmpty() ? "Automático (el primero que encuentre)"
                : (name.equals(ip) ? ip : name + "  ·  " + ip));
    }

    private final Runnable tick = new Runnable() {
        @Override
        public void run() {
            updateMic();
            updateCountdown();
            pollConsole();
            relinkConsole();
            ui.postDelayed(this, 50);
        }
    };

    private void updateMic() {
        int st = MicService.state;
        int s = MicService.slot;
        boolean on = MicService.isRunning();
        String b = on ? "Detener" : "Cantar";
        if (!b.contentEquals(micButton.getText())) {
            micButton.setText(b);
            Ui.setButtonColor(micButton, on ? Color.argb(70, 255, 255, 255) : Ui.ACCENT);
            if (on) getWindow().addFlags(WindowManager.LayoutParams.FLAG_KEEP_SCREEN_ON);
            else getWindow().clearFlags(WindowManager.LayoutParams.FLAG_KEEP_SCREEN_ON);
        }
        if (tab != 0) return;
        boolean assigned = st == MicService.ACTIVE && s >= 1 && s <= 4;
        int color = !assigned ? Ui.ACCENT_2 : MicService.gameMode && MicService.playerColor != 0
                ? MicService.playerColor : Ui.PLAYER[s - 1];
        String center = assigned ? "J" + s : on ? "…" : "mic";
        String caption;
        switch (st) {
            case MicService.SEARCHING: caption = "buscando el juego"; break;
            case MicService.CONNECTING: caption = "conectando"; break;
            case MicService.ACTIVE:
                caption = MicService.gameMode ? (MicService.gameListening ? "el juego te escucha" : MicService.hostName)
                        : MicService.hostName;
                break;
            case MicService.NO_SLOT: caption = "sin lugar libre"; break;
            case MicService.LOST: caption = "sin conexión"; break;
            default: caption = "apagado"; break;
        }
        ring.set(on ? MicService.level * 1.6f : 0, color, center, caption, on);
        String msg = on || st == MicService.ERROR ? MicService.message
                : "Pulsa Cantar y tu celular será un micrófono del juego.";
        if (!msg.contentEquals(micStatus.getText())) micStatus.setText(msg);
    }

    /** Tarjeta de ayuda: título y pasos numerados. */
    private View helpCard(String title, String[] steps) {
        LinearLayout c = Ui.cardColumn(this);
        c.addView(Ui.text(this, title, 16, Color.WHITE, true));
        for (int i = 0; i < steps.length; i++) {
            LinearLayout r = Ui.row(this);
            r.setGravity(Gravity.TOP);
            TextView n = Ui.text(this, String.valueOf(i + 1), 13, Color.WHITE, true);
            n.setGravity(Gravity.CENTER);
            n.setBackground(Ui.round(Ui.alpha(Ui.ACCENT, 200), dp(11)));
            LinearLayout.LayoutParams np = new LinearLayout.LayoutParams(dp(22), dp(22));
            np.rightMargin = dp(10);
            np.topMargin = dp(1);
            r.addView(n, np);
            r.addView(Ui.text(this, steps[i], 14, Ui.TEXT_DIM, false), Ui.weight(1));
            c.addView(r, Ui.matchWrap(this, 10));
        }
        return c;
    }

    // ------------------------------------------------------------------ Sala

    private void addFriends() {
        String ip = prefs.getString("console_ip", "");
        if (ip.isEmpty()) return;
        addFriendsButton.setText("Sumando…");
        new Thread(() -> {
            boolean ok = false;
            try {
                ok = Discovery.sendAdd(InetAddress.getByName(ip));
            } catch (Exception ignored) {
            }
            final boolean done = ok;
            ui.post(() -> {
                addFriendsButton.setText("Sumar amigos al juego");
                consoleState.setText(done ? "Tus amigos van a cantar una nota en tu juego: acepta su avatar con A."
                        : "Tu consola no contestó. ¿Está en la misma Wi-Fi?");
            });
        }, "add").start();
    }

    /** Cada 2 s en una sala: cómo está la consola (selección de jugadores, amigos ya en el juego). */
    private void pollConsole() {
        if (myCode.isEmpty() || tab != 1) return;
        long now = System.currentTimeMillis();
        String ip = prefs.getString("console_ip", "");
        if (ip.isEmpty() || now - lastConsolePoll < 2000) return;
        lastConsolePoll = now;
        new Thread(() -> {
            Discovery.Found f = null;
            try {
                f = Discovery.query(InetAddress.getByName(ip));
            } catch (Exception ignored) {
            }
            final Discovery.Found got = f;
            ui.post(() -> {
                consoleNow = got;
                renderConsoleState();
            });
        }, "poll").start();
    }

    private void renderConsoleState() {
        if (consoleState == null) return;
        Discovery.Found f = consoleNow;
        if (f == null) {
            consoleState.setText(prefs.getString("console_ip", "").isEmpty() ? ""
                    : "Sin respuesta de tu consola (¿está encendida y con el juego abierto?).");
            addFriendsButton.setVisibility(View.GONE);
            return;
        }
        String state;
        if (f.friends == 0) state = "Juego abierto. Cuando tus amigos entren a la sala, aparecerán en tu juego.";
        else if (f.joined >= f.friends) state = (f.joined == 1 ? "Tu amigo ya es" : "Tus amigos ya son")
                + " un jugador en tu juego: verás su voz en su pentagrama y su puntaje en vivo.";
        else if (f.select) state = "Selección de jugadores: canten los de tu casa; tus amigos entran solos en unos "
                + "segundos, o súmalos ya.";
        else state = "En la selección de jugadores tus amigos entrarán como un jugador más.";
        consoleState.setText(state);
        addFriendsButton.setVisibility(f.select && f.friends > f.joined ? View.VISIBLE : View.GONE);
    }

    private View buildRoomPage() {
        LinearLayout l = Ui.column(this);

        roomOut = Ui.column(this);
        LinearLayout c1 = Ui.cardColumn(this);
        c1.addView(Ui.text(this, "Canten juntos, cada uno en su casa", 20, Color.WHITE, true));
        c1.addView(Ui.text(this, "Crea una sala y comparte el código. Cada uno abre la misma canción en su juego y "
                + "empiezan a la vez, viendo los puntajes de todos.", 15, Ui.TEXT_DIM, false), Ui.matchWrap(this, 6));
        c1.addView(Ui.button(this, "Crear sala", Ui.ACCENT, v -> createRoom()), Ui.matchWrap(this, 16));
        roomOut.addView(c1, Ui.matchWrap(this, 6));

        LinearLayout c2 = Ui.cardColumn(this);
        c2.addView(Ui.text(this, "¿Te pasaron un código?", 18, Color.WHITE, true));
        LinearLayout r = Ui.row(this);
        codeField = Ui.field(this, "", "K7P2");
        codeField.setFilters(new InputFilter[]{new InputFilter.LengthFilter(8), new InputFilter.AllCaps()});
        codeField.setInputType(InputType.TYPE_CLASS_TEXT | InputType.TYPE_TEXT_FLAG_CAP_CHARACTERS
                | InputType.TYPE_TEXT_VARIATION_VISIBLE_PASSWORD);
        codeField.setTextSize(26);
        codeField.setLetterSpacing(0.3f);
        codeField.setGravity(Gravity.CENTER);
        codeField.setTypeface(Typeface.MONOSPACE, Typeface.BOLD);
        r.addView(codeField, Ui.weight(1));
        LinearLayout.LayoutParams jp = new LinearLayout.LayoutParams(-2, -2);
        jp.leftMargin = dp(10);
        r.addView(Ui.button(this, "Unirme", Ui.ACCENT_2, v -> joinRoom()), jp);
        c2.addView(r, Ui.matchWrap(this, 12));
        roomOut.addView(c2, Ui.matchWrap(this, 14));
        roomHint = Ui.text(this, "", 14, Ui.WARN, false);
        roomOut.addView(roomHint, Ui.matchWrap(this, 10));
        roomOut.addView(helpCard("Qué necesitas", new String[]{
                "Cada uno con su Let's Sing 2026 con el mod (Switch, Switch 2, PC o Android) y CantaMic en el celular.",
                "El celular y el juego de cada uno en la misma Wi-Fi de su casa.",
                "Internet en las dos casas: la sala pasa por el servidor."}), Ui.matchWrap(this, 14));
        l.addView(roomOut);

        roomIn = Ui.column(this);
        LinearLayout head = Ui.cardColumn(this);
        LinearLayout hr = Ui.row(this);
        LinearLayout hc = Ui.column(this);
        hc.addView(Ui.text(this, "Código de la sala", 13, Ui.TEXT_DIM, true));
        roomCode = Ui.text(this, "----", 44, Color.WHITE, true);
        roomCode.setTypeface(Typeface.create(Typeface.MONOSPACE, Typeface.BOLD));
        roomCode.setLetterSpacing(0.15f);
        hc.addView(roomCode);
        hr.addView(hc, Ui.weight(1));
        hr.addView(Ui.button(this, "Compartir", Ui.ACCENT_2, v -> shareCode()));
        head.addView(hr);
        roomConn = Ui.text(this, "", 14, Ui.TEXT_DIM, false);
        head.addView(roomConn, Ui.matchWrap(this, 4));
        roomIn.addView(head, Ui.matchWrap(this, 6));

        LinearLayout cons = Ui.cardColumn(this);
        LinearLayout cr = Ui.row(this);
        LinearLayout cc = Ui.column(this);
        cc.addView(Ui.text(this, "Tu consola", 13, Ui.TEXT_DIM, true));
        consoleText = Ui.text(this, "Sin vincular", 16, Color.WHITE, false);
        cc.addView(consoleText);
        cr.addView(cc, Ui.weight(1));
        cr.addView(Ui.ghostButton(this, "Vincular", v -> findConsole(true)));
        cons.addView(cr);
        consoleState = Ui.text(this, "", 14, Ui.TEXT_DIM, false);
        cons.addView(consoleState, Ui.matchWrap(this, 8));
        addFriendsButton = Ui.button(this, "Sumar amigos al juego", Ui.ACCENT_2, v -> addFriends());
        cons.addView(addFriendsButton, Ui.matchWrap(this, 10));
        addFriendsButton.setVisibility(View.GONE);
        roomIn.addView(cons, Ui.matchWrap(this, 14));
        roomIn.addView(helpCard("Cómo se canta a distancia", new String[]{
                "Quien creó la sala abre una canción en su juego: es la canción de todos.",
                "Los demás abren la misma canción y eligen jugadores.",
                "En la selección de jugadores, primero cantan los de tu casa. A los 4 segundos tus amigos entran "
                        + "solos como el siguiente jugador (o pulsa «Sumar amigos» o ZL+ZR). Acepta su avatar con A.",
                "En Feat (todos en un equipo) el orden es el de la sala: quien la creó es el jugador 1 en todas las "
                        + "casas; en las demás casas entra primero y luego cantan los de casa.",
                "Cuando todos están listos, quien creó la sala pulsa «¡Empezar ahora!»: cuenta atrás y empiezan a la vez.",
                "En tu juego ves a tus amigos como un jugador más: su voz se dibuja en su pentagrama (medio segundo "
                        + "después) y su puntaje real va en vivo y al final."}),
                Ui.matchWrap(this, 14));

        LinearLayout song = Ui.cardColumn(this);
        LinearLayout sr = Ui.row(this);
        sr.addView(Ui.text(this, "Canción", 13, Ui.TEXT_DIM, true), Ui.weight(1));
        songState = Ui.chip(this, "Eligiendo", Color.argb(60, 255, 255, 255));
        sr.addView(songState);
        song.addView(sr);
        songTitle = Ui.text(this, "", 19, Color.WHITE, true);
        song.addView(songTitle, Ui.matchWrap(this, 6));
        startButton = Ui.button(this, "¡Empezar ahora!", Ui.GOOD, v -> room.sendType("start"));
        startButton.setTextColor(Color.rgb(10, 40, 25));
        song.addView(startButton, Ui.matchWrap(this, 14));
        membersBox = Ui.column(this);
        song.addView(membersBox, Ui.matchWrap(this, 12));
        roomIn.addView(song, Ui.matchWrap(this, 14));

        resultsBox = Ui.cardColumn(this);
        roomIn.addView(resultsBox, Ui.matchWrap(this, 14));

        roomIn.addView(Ui.ghostButton(this, "Salir de la sala", v -> leaveRoom()), Ui.matchWrap(this, 18));
        l.addView(roomIn);
        renderRoom();
        return scroller(l);
    }

    private String server() {
        String s = prefs.getString("server", DEFAULT_SERVER).trim();
        return s.isEmpty() ? DEFAULT_SERVER : s;
    }

    /** El servidor que escribió el usuario; vacío si usa el de fábrica (su dirección no se muestra en la app). */
    private String ownServer() {
        String s = prefs.getString("server", "").trim();
        return s.equals(DEFAULT_SERVER) ? "" : s;
    }

    private int port() {
        return prefs.getInt("port", DEFAULT_PORT);
    }

    private void connectRoom(String code, boolean create) {
        if (server().isEmpty()) {
            roomHint.setText("Falta el servidor de salas: escríbelo en Ajustes (nombre o IP que te pasó quien lo aloja).");
            return;
        }
        room.connect(server(), port(), myName(), prefs.getString("link", ""), code);
        if (create) room.sendType("create");
    }

    private void hideKeyboard() {
        View f = getCurrentFocus();
        if (f != null) {
            ((android.view.inputmethod.InputMethodManager) getSystemService(INPUT_METHOD_SERVICE))
                    .hideSoftInputFromWindow(f.getWindowToken(), 0);
            f.clearFocus();
        }
    }

    /** La primera vez, antes de entrar a una sala: el nombre que verán los demás (por defecto es el modelo del celular). */
    private boolean askNameFirst(Runnable then) {
        if (prefs.getBoolean("name_set", false)) return false;
        EditText e = Ui.field(this, "", "Ana");
        new AlertDialog.Builder(this, android.R.style.Theme_DeviceDefault_Dialog_Alert)
                .setTitle("¿Cómo te llamas?")
                .setMessage("Es el nombre que verán tus amigos en la sala.")
                .setView(e)
                .setPositiveButton("Listo", (d, w) -> {
                    String n = e.getText().toString().trim();
                    if (!n.isEmpty()) {
                        prefs.edit().putString("name", n).putBoolean("name_set", true).apply();
                        if (nameField != null) nameField.setText(n);
                    }
                    then.run();
                }).setNegativeButton("Cancelar", null).show();
        return true;
    }

    private void createRoom() {
        if (askNameFirst(this::createRoom)) return;
        hideKeyboard();
        roomHint.setText("Creando la sala…");
        connectRoom("", true);
    }

    private void joinRoom() {
        if (askNameFirst(this::joinRoom)) return;
        String code = codeField.getText().toString().trim().toUpperCase(Locale.ROOT);
        if (code.length() < 3) {
            roomHint.setText("Escribe el código que te pasaron (4 letras o números).");
            return;
        }
        hideKeyboard();
        roomHint.setText("Entrando…");
        boolean was = room.isConnected();
        connectRoom(code, false);
        if (was) room.sendType("join", "code", code);
    }

    private void leaveRoom() {
        String ip = prefs.getString("console_ip", "");
        String link = prefs.getString("link", "");
        if (!ip.isEmpty()) {
            new Thread(() -> {
                try {
                    Discovery.sendLeave(InetAddress.getByName(ip), link);
                } catch (Exception ignored) {
                }
            }, "leave").start();
        }
        room.sendType("leave_room");
        ui.postDelayed(room::disconnect, 300);
        prefs.edit().remove("room_code").apply();
        myCode = "";
        lastRoom = null;
        roomHint.setText("");
        renderRoom();
        updateHeader();
    }

    private void shareCode() {
        Intent i = new Intent(Intent.ACTION_SEND).setType("text/plain").putExtra(Intent.EXTRA_TEXT,
                "Vamos a cantar juntos en Let's Sing. Abre CantaMic, ve a Sala y entra con el código " + myCode);
        startActivity(Intent.createChooser(i, "Compartir el código"));
    }

    /** Busca los juegos en la red de la casa y le pasa la sala al elegido (o al único que haya). */
    private void findConsole(boolean ask) {
        consoleText.setText("Buscando tu consola en la Wi-Fi…");
        new Thread(() -> {
            List<Discovery.Found> found = Discovery.findGames(myName(), 1500);
            ui.post(() -> {
                if (found.isEmpty()) {
                    consoleText.setText("No encontré tu consola. ¿Está encendida, en la misma Wi-Fi y con el juego "
                            + "abierto?");
                    return;
                }
                String saved = prefs.getString("console_ip", "");
                if (found.size() == 1 || !ask) {
                    Discovery.Found pick = found.get(0);
                    for (Discovery.Found f : found) if (f.addr.getHostAddress().equals(saved)) pick = f;
                    linkConsole(pick);
                    return;
                }
                String[] labels = new String[found.size()];
                for (int i = 0; i < labels.length; i++)
                    labels[i] = describe(found.get(i)) + "  ·  " + found.get(i).addr.getHostAddress();
                new AlertDialog.Builder(this, android.R.style.Theme_DeviceDefault_Dialog_Alert)
                        .setTitle("¿Cuál es tu consola?")
                        .setItems(labels, (d, w) -> linkConsole(found.get(w)))
                        .show();
            });
        }, "games").start();
    }

    private static String describe(Discovery.Found f) {
        String p = f.platform.equals("switch") ? "Switch" : f.platform.equals("pc") ? "PC"
                : f.platform.equals("android") ? "Android" : "Juego";
        return f.name.isEmpty() ? p : p + " de " + f.name;
    }

    private void linkConsole(Discovery.Found f) {
        prefs.edit().putString("console_ip", f.addr.getHostAddress()).putString("console_name", describe(f)).apply();
        sendRoomToConsole();
    }

    private long lastRelink = 0;

    /* The console's game closed and opened again (or lost the Wi-Fi): it forgets the room. While this phone is in a
       room with a linked console that the room does not list, hand it the room again every 10 seconds. */
    private void relinkConsole() {
        long now = android.os.SystemClock.elapsedRealtime();
        if (now - lastRelink < 10000) return;
        lastRelink = now;
        if (myCode.isEmpty() || lastRoom == null || prefs.getString("console_ip", "").isEmpty()) return;
        if (consoleInRoom()) return;
        final String ip = prefs.getString("console_ip", ""), code = myCode;
        new Thread(() -> {
            // only a console in no room (its game restarted) or in this one: never pull it out of another room
            // (someone else at home may be using it with their own phone)
            try {
                Discovery.Found f = Discovery.query(java.net.InetAddress.getByName(ip));
                if (f == null) return;   // the game is closed: next time
                if (f.room.isEmpty() || f.room.equalsIgnoreCase(code)) ui.post(this::sendRoomToConsole);
                else ui.post(() -> consoleText.setText(prefs.getString("console_name", ip) + " está en otra sala ("
                        + f.room + "). Pulsa Vincular para traerla a esta."));
            } catch (Exception ignored) {
            }
        }, "relink").start();
    }

    private void sendRoomToConsole() {
        String ip = prefs.getString("console_ip", "");
        if (ip.isEmpty() || myCode.isEmpty()) {
            renderConsole(false, false);
            return;
        }
        consoleText.setText("Pasando la sala a " + prefs.getString("console_name", ip) + "…");
        final String code = myCode;
        new Thread(() -> {
            boolean ok = false;
            try {
                String sip = room.serverIp().isEmpty() ? InetAddress.getByName(server()).getHostAddress()
                        : room.serverIp();
                ok = Discovery.sendRoom(InetAddress.getByName(ip), sip, port(), code, prefs.getString("link", ""),
                        myName());
            } catch (Exception ignored) {
            }
            final boolean done = ok;
            ui.post(() -> renderConsole(true, done));
        }, "link").start();
    }

    private void renderConsole(boolean tried, boolean ok) {
        String ip = prefs.getString("console_ip", "");
        String name = prefs.getString("console_name", ip);
        if (ip.isEmpty()) consoleText.setText("Sin vincular: pulsa Vincular con el juego abierto");
        else if (consoleInRoom()) consoleText.setText(name + " · en la sala");
        else if (tried && !ok) consoleText.setText(name + " no contestó. ¿Está en la misma Wi-Fi?");
        else if (tried) consoleText.setText(name + " · entrando a la sala…");
        else consoleText.setText(name + " · esperando");
    }

    private boolean consoleInRoom() {
        if (lastRoom == null) return false;
        String link = prefs.getString("link", "");
        JSONArray games = lastRoom.optJSONArray("games");
        if (games == null) return false;
        for (int i = 0; i < games.length(); i++)
            if (link.equals(games.optJSONObject(i).optString("link"))) return true;
        return false;
    }

    @Override
    public void onConnection(boolean connected, String detail) {
        if (roomConn != null) roomConn.setText(connected ? (ownServer().isEmpty() && !DEFAULT_SERVER.isEmpty() ? "Conectado al servidor público" : "Conectado al servidor") : detail);
        if (!connected && myCode.isEmpty() && detail.startsWith("Sin conexión") && roomHint != null) {
            roomHint.setText(ownServer().isEmpty()
                    ? "No pude conectar con el servidor público de salas. Revisa tu internet o prueba más tarde."
                    : "No pude conectar con el servidor " + ownServer() + ". Revisa tu internet o el servidor en Ajustes.");
        }
        updateHeader();
    }

    @Override
    public void onRoomMessage(JSONObject m) {
        switch (m.optString("t")) {
            case "joined":
                myCode = m.optString("code");
                amHost = m.optBoolean("host");
                prefs.edit().putString("room_code", myCode).apply();
                roomHint.setText("");
                if (tab != 1) showTab(1);
                if (prefs.getString("console_ip", "").isEmpty()) findConsole(false);
                else sendRoomToConsole();
                break;
            case "room":
                lastRoom = m;
                myCode = m.optString("code", myCode);
                amHost = isHost(m);
                break;
            case "go":
                goLocal = room.serverToLocal(m.optLong("at"));
                break;
            case "scores":
                if (lastRoom != null) mergeScores(m);
                break;
            case "error":
                String msg = cap(m.optString("msg"));
                if ("no_room".equals(m.optString("code"))) {
                    myCode = "";
                    prefs.edit().remove("room_code").apply();
                    room.disconnect();
                }
                if (myCode.isEmpty()) roomHint.setText(msg + ".");
                else roomConn.setText(msg + ".");
                break;
            case "left":
                myCode = "";
                lastRoom = null;
                break;
            default:
                break;
        }
        renderRoom();
        updateHeader();
    }

    private static String cap(String s) {
        return s.isEmpty() ? s : Character.toUpperCase(s.charAt(0)) + s.substring(1);
    }

    private boolean isHost(JSONObject r) {
        String link = prefs.getString("link", "");
        String hl = r.optString("host_link");
        return hl.isEmpty() ? amHost : link.equals(hl);
    }

    private void mergeScores(JSONObject s) {
        JSONArray games = lastRoom.optJSONArray("games");
        if (games == null) return;
        for (int i = 0; i < games.length(); i++) {
            JSONObject g = games.optJSONObject(i);
            if (g.optString("id").equals(s.optString("from"))) {
                try {
                    g.put("scores", s.optJSONArray("p"));
                    if (s.optBoolean("final")) g.put("final", s.optJSONArray("p"));
                } catch (Exception ignored) {
                }
            }
        }
    }

    private void updateHeader() {
        if (!myCode.isEmpty()) Ui.setChip(serverDot, "Sala " + myCode, room.isConnected() ? Ui.alpha(Ui.GOOD, 170)
                : Ui.alpha(Ui.WARN, 170));
        else Ui.setChip(serverDot, "Sin sala", Color.argb(50, 255, 255, 255));
    }

    private void renderRoom() {
        if (roomIn == null) return;
        boolean in = !myCode.isEmpty();
        roomOut.setVisibility(in ? View.GONE : View.VISIBLE);
        roomIn.setVisibility(in ? View.VISIBLE : View.GONE);
        if (!in) return;
        roomCode.setText(myCode);
        if (consoleInRoom()) renderConsole(false, false);
        JSONObject r = lastRoom;
        String state = r == null ? "lobby" : r.optString("state");
        String title = r == null ? "" : r.optString("title");
        switch (state) {
            case "waiting": Ui.setChip(songState, "Esperando", Ui.alpha(Ui.WARN, 200)); break;
            case "starting": Ui.setChip(songState, "¡Ya empieza!", Ui.alpha(Ui.ACCENT, 220)); break;
            case "playing": Ui.setChip(songState, "Cantando", Ui.alpha(Ui.GOOD, 200)); break;
            case "done": Ui.setChip(songState, "Terminada", Ui.alpha(Ui.ACCENT_2, 220)); break;
            default: Ui.setChip(songState, "Eligiendo", Color.argb(60, 255, 255, 255)); break;
        }
        if (title.isEmpty()) {
            songTitle.setText(amHost ? "Abre una canción en tu juego: será la de la sala."
                    : "Quien creó la sala está eligiendo la canción…");
            songTitle.setTextColor(Ui.TEXT_DIM);
            songTitle.setTextSize(16);
        } else {
            songTitle.setText(title);
            songTitle.setTextColor(Color.WHITE);
            songTitle.setTextSize(19);
        }
        boolean anyReady = false;
        JSONArray games = r == null ? null : r.optJSONArray("games");
        if (games != null)
            for (int i = 0; i < games.length(); i++) {
                JSONObject g = games.optJSONObject(i);
                if (g.optBoolean("in_song") && g.optBoolean("ready")) anyReady = true;
            }
        startButton.setVisibility(amHost && "waiting".equals(state) ? View.VISIBLE : View.GONE);
        startButton.setAlpha(anyReady ? 1f : 0.45f);
        renderMembers(games, state);
        renderResults(games, state);
    }

    private void renderMembers(JSONArray games, String state) {
        membersBox.removeAllViews();
        if (games == null || games.length() == 0) {
            membersBox.addView(Ui.text(this, "Todavía no hay ningún juego en la sala. Vincula tu consola arriba.", 14,
                    Ui.TEXT_DIM, false));
            return;
        }
        String myLink = prefs.getString("link", "");
        for (int i = 0; i < games.length(); i++) {
            JSONObject g = games.optJSONObject(i);
            LinearLayout box = Ui.column(this);
            box.setPadding(dp(14), dp(12), dp(14), dp(12));
            box.setBackground(Ui.round(Color.argb(28, 255, 255, 255), dp(16)));
            LinearLayout top = Ui.row(this);
            String who = g.optString("name") + (myLink.equals(g.optString("link")) ? " (tú)" : "");
            top.addView(Ui.text(this, who, 17, Color.WHITE, true), Ui.weight(1));
            String tag;
            int col;
            int players = g.optInt("players", 1);
            if (!g.optBoolean("in_song")) {
                tag = g.isNull("song") || g.optString("song").isEmpty() ? "En el menú" : "En otra canción";
                col = Color.argb(60, 255, 255, 255);
            } else if ("waiting".equals(state)) {
                tag = g.optBoolean("ready") ? "Listo" : "Eligiendo jugadores";
                col = g.optBoolean("ready") ? Ui.alpha(Ui.GOOD, 200) : Ui.alpha(Ui.WARN, 200);
            } else {
                tag = players + (players == 1 ? " jugador" : " jugadores");
                col = Ui.alpha(Ui.ACCENT_2, 200);
            }
            top.addView(Ui.chip(this, tag, col));
            box.addView(top);
            JSONArray sc = g.optJSONArray("scores");
            if (sc != null && g.optBoolean("in_song")) {
                for (int k = 0; k < sc.length(); k++) {
                    JSONObject p = sc.optJSONObject(k);
                    int idx = Math.max(0, Math.min(3, p.optInt("i")));
                    LinearLayout pr = Ui.row(this);
                    pr.addView(Ui.text(this, "J" + (idx + 1), 13, Ui.PLAYER[idx], true),
                            new LinearLayout.LayoutParams(dp(30), -2));
                    String key = g.optString("id") + "/" + idx;
                    Bar bar = bars.get(key);
                    if (bar == null) bars.put(key, bar = new Bar(this, Ui.PLAYER[idx]));
                    if (bar.getParent() != null) ((ViewGroup) bar.getParent()).removeView(bar);
                    bar.set((float) p.optDouble("pct", 0) / 100f);
                    pr.addView(bar, Ui.weight(1));
                    TextView pct = Ui.text(this, Math.round(p.optDouble("pct", 0)) + "%", 14, Color.WHITE, true);
                    pct.setGravity(Gravity.END);
                    pr.addView(pct, new LinearLayout.LayoutParams(dp(52), -2));
                    box.addView(pr, Ui.matchWrap(this, 8));
                }
            }
            membersBox.addView(box, Ui.matchWrap(this, i == 0 ? 0 : 10));
        }
        // someone in the room with the app but without their game: they would not appear in anybody's song
        JSONArray phones = lastRoom == null ? null : lastRoom.optJSONArray("phones");
        if (phones == null) return;
        for (int i = 0; i < phones.length(); i++) {
            JSONObject ph = phones.optJSONObject(i);
            String link = ph.optString("link");
            boolean hasGame = false;
            for (int k = 0; k < games.length() && !hasGame; k++)
                hasGame = !link.isEmpty() && link.equals(games.optJSONObject(k).optString("link"));
            if (hasGame) continue;
            boolean me = myLink.equals(link);
            LinearLayout box = Ui.column(this);
            box.setPadding(dp(14), dp(12), dp(14), dp(12));
            box.setBackground(Ui.round(Ui.alpha(Ui.WARN, 60), dp(16)));
            LinearLayout top = Ui.row(this);
            top.addView(Ui.text(this, ph.optString("name") + (me ? " (tú)" : ""), 17, Color.WHITE, true), Ui.weight(1));
            top.addView(Ui.chip(this, "Sin su juego", Ui.alpha(Ui.WARN, 200)));
            box.addView(top);
            box.addView(Ui.text(this, me ? "Tu juego no está en la sala: ábrelo en el menú principal y pulsa Vincular."
                    : "Está en la sala pero su juego no: no cantará con ustedes hasta que abra el juego y lo vincule.",
                    14, Ui.TEXT_DIM, false), Ui.matchWrap(this, 6));
            membersBox.addView(box, Ui.matchWrap(this, 10));
        }
    }

    private void renderResults(JSONArray games, String state) {
        resultsBox.removeAllViews();
        List<Object[]> rows = new ArrayList<>();
        if (games != null && "done".equals(state)) {
            for (int i = 0; i < games.length(); i++) {
                JSONObject g = games.optJSONObject(i);
                JSONArray f = g.optJSONArray("final");
                if (f == null) continue;
                for (int k = 0; k < f.length(); k++) {
                    JSONObject p = f.optJSONObject(k);
                    String who = g.optString("name") + (f.length() > 1 ? " · J" + (p.optInt("i") + 1) : "");
                    rows.add(new Object[]{who, p.optDouble("pct", 0)});
                }
            }
        }
        if (rows.isEmpty()) {
            resultsBox.setVisibility(View.GONE);
            return;
        }
        rows.sort((a, b) -> Double.compare((double) b[1], (double) a[1]));
        resultsBox.setVisibility(View.VISIBLE);
        resultsBox.addView(Ui.text(this, "Resultados", 20, Color.WHITE, true));
        int[] medalColor = {Color.rgb(255, 205, 60), Color.rgb(200, 210, 230), Color.rgb(222, 150, 90)};
        for (int i = 0; i < rows.size(); i++) {
            LinearLayout r = Ui.row(this);
            r.addView(Ui.text(this, (i + 1) + ".º", 18, i < 3 ? medalColor[i] : Ui.TEXT_DIM, true),
                    new LinearLayout.LayoutParams(dp(44), -2));
            r.addView(Ui.text(this, (String) rows.get(i)[0], 17, Color.WHITE, i == 0), Ui.weight(1));
            r.addView(Ui.text(this, String.format(Locale.ROOT, "%.1f%%", (double) rows.get(i)[1]), 17, Color.WHITE,
                    true));
            resultsBox.addView(r, Ui.matchWrap(this, 10));
        }
    }

    private void updateCountdown() {
        if (goLocal == 0) return;
        long left = goLocal - System.currentTimeMillis();
        if (left > 3200 || left < -1200) {
            if (left < -1200) goLocal = 0;
            countdownLayer.setVisibility(View.GONE);
            return;
        }
        countdownLayer.setVisibility(View.VISIBLE);
        String t = left > 0 ? String.valueOf((left + 999) / 1000) : "¡A cantar!";
        countdown.setTextSize(left > 0 ? 140 : 56);
        if (!t.contentEquals(countdown.getText())) countdown.setText(t);
        float phase = left > 0 ? (left % 1000) / 1000f : 1f;
        countdown.setScaleX(0.8f + 0.2f * phase);
        countdown.setScaleY(0.8f + 0.2f * phase);
    }

    // ------------------------------------------------------------------ Ajustes

    private View buildSettingsPage() {
        LinearLayout l = Ui.column(this);
        LinearLayout c = Ui.cardColumn(this);
        c.addView(Ui.text(this, "Tu nombre", 13, Ui.TEXT_DIM, true));
        nameField = Ui.field(this, prefs.getString("name", ""), "Ana");
        c.addView(nameField, Ui.matchWrap(this, 6));
        c.addView(Ui.text(this, "Lo ven tus amigos en la sala y el juego en el micrófono.", 13, Ui.TEXT_DIM, false),
                Ui.matchWrap(this, 6));
        l.addView(c, Ui.matchWrap(this, 6));

        LinearLayout s = Ui.cardColumn(this);
        s.addView(Ui.text(this, "Servidor de salas", 13, Ui.TEXT_DIM, true));
        serverField = Ui.field(this, ownServer(),
                DEFAULT_SERVER.isEmpty() ? "nombre o IP del servidor" : "Servidor público");
        serverField.setInputType(InputType.TYPE_CLASS_TEXT | InputType.TYPE_TEXT_VARIATION_URI);
        s.addView(serverField, Ui.matchWrap(this, 6));
        if (!DEFAULT_SERVER.isEmpty()) s.addView(Ui.text(this, "Déjalo vacío para usar el servidor público, o escribe el de tu grupo.",
                13, Ui.TEXT_DIM, false), Ui.matchWrap(this, 6));
        portField = Ui.field(this, String.valueOf(prefs.getInt("port", DEFAULT_PORT)), "47900");
        portField.setInputType(InputType.TYPE_CLASS_NUMBER);
        s.addView(portField, Ui.matchWrap(this, 8));
        l.addView(s, Ui.matchWrap(this, 14));

        LinearLayout m = Ui.cardColumn(this);
        m.addView(Ui.text(this, "IP fija del juego para el micrófono (opcional)", 13, Ui.TEXT_DIM, true));
        micIpField = Ui.field(this, prefs.getString("mic_ip", ""), "vacío = buscarlo solo");
        micIpField.setInputType(InputType.TYPE_CLASS_TEXT | InputType.TYPE_TEXT_VARIATION_URI);
        m.addView(micIpField, Ui.matchWrap(this, 6));
        l.addView(m, Ui.matchWrap(this, 14));

        l.addView(Ui.button(this, "Guardar", Ui.ACCENT, v -> saveSettings()), Ui.matchWrap(this, 16));
        if (AppUpdate.enabled()) {
            l.addView(Ui.button(this, "Buscar versión nueva", Ui.ACCENT_2, v -> AppUpdate.check(this, true)), Ui.matchWrap(this, 10));
        }
        TextView about = Ui.text(this, "CantaMic " + AppUpdate.version(this) + "\nMicrófono: UDP 47800/47801 en tu Wi-Fi. "
                + "Salas: TCP " + DEFAULT_PORT + ". Vínculo con la consola: UDP 47810.", 13, Ui.TEXT_DIM, false);
        l.addView(about, Ui.matchWrap(this, 18));
        return scroller(l);
    }

    private void saveSettings() {
        int p;
        try {
            p = Integer.parseInt(portField.getText().toString().trim());
        } catch (NumberFormatException e) {
            p = DEFAULT_PORT;
        }
        String ip = micIpField.getText().toString().trim();
        prefs.edit().putString("name", nameField.getText().toString().trim()).putBoolean("name_set", true)
                .putString("server", serverField.getText().toString().trim()).putInt("port", p)
                .putString("mic_ip", ip).putString("mic_name", ip).putInt("mic_port", 47801).putString("mic_code", "").apply();
        refreshMicHost();
        if (!myCode.isEmpty()) connectRoom(myCode, false);
        showTab(0);
    }
}
