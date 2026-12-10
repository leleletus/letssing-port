package dev.letssing.mic;

import android.app.Notification;
import android.app.NotificationChannel;
import android.app.NotificationManager;
import android.app.PendingIntent;
import android.app.Service;
import android.content.Context;
import android.content.Intent;
import android.content.pm.ServiceInfo;
import android.media.AudioFormat;
import android.media.AudioRecord;
import android.media.MediaRecorder;
import android.net.wifi.WifiManager;
import android.os.Build;
import android.os.IBinder;
import android.os.PowerManager;
import android.os.Process;

import java.net.DatagramPacket;
import java.net.DatagramSocket;
import java.net.InetAddress;
import java.net.SocketTimeoutException;
import java.nio.ByteBuffer;
import java.nio.ByteOrder;
import java.nio.charset.StandardCharsets;
import java.security.SecureRandom;

/**
 * Servicio en primer plano que manda la voz al receptor (PC, Android o Switch con el mod) por Wi-Fi.
 * Paquetes de 10 ms: "LSM1" + sesión u32 + secuencia u32 + banderas u16 + muestras u16 + PCM 16 bits mono 48 kHz +
 * nombre. Banderas 1 = adiós. El receptor contesta "LSMS" + sesión + número de micrófono (0 = no hay lugar).
 * Sigue funcionando con la pantalla apagada; si el receptor deja de contestar lo vuelve a buscar solo.
 */
public class MicService extends Service {
    static final String ACTION_STOP = "dev.letssing.mic.STOP";
    static final String EXTRA_HOST = "host", EXTRA_PORT = "port", EXTRA_NAME = "name", EXTRA_GAIN = "gain",
            EXTRA_CODE = "code";

    static final int IDLE = 0, SEARCHING = 1, CONNECTING = 2, ACTIVE = 3, NO_SLOT = 4, LOST = 5, ERROR = 6;

    private static final int RATE = 48000;
    private static final int FRAMES = 480;
    private static final String CHANNEL = "mic";
    private static final int NOTIF_ID = 1;

    /* Estado que lee la pantalla (se actualiza desde el hilo de audio). */
    static volatile int state = IDLE;
    static volatile int slot = 0;
    static volatile float level = 0f;
    static volatile String hostName = "";
    static volatile String message = "";
    static volatile float gain = 1f;
    /** Tono de prueba hasta este instante (ms): se suma al audio que va al juego, para asignar el jugador sin cantar.
     *  Desde la PC: adb shell am broadcast -a dev.letssing.mic.TONO --ei ms 4000 -p dev.letssing.mic */
    static volatile long toneUntil = 0;
    private static double tonePhase = 0;
    private android.content.BroadcastReceiver toneReceiver;
    static volatile long packets = 0;
    /* Con el micrófono propio del juego: jugador y color que asignó el juego, y la canción */
    static volatile boolean gameMode;
    static volatile String playerLabel = "";
    static volatile int playerColor;
    static volatile String song = "";
    static volatile boolean gameListening;

    private volatile boolean running;
    private Thread worker;
    private PowerManager.WakeLock wake;
    private WifiManager.WifiLock wifi;

    static boolean isRunning() {
        return state != IDLE && state != ERROR;
    }

    /** code vacío: receptor de PC/Android (LSMIC) en host, o búsqueda automática si host también está vacío.
     *  code con valor: micrófono propio del juego en host:port con ese código. */
    static void start(Context c, String host, int port, String name, float gain, String code) {
        Intent i = new Intent(c, MicService.class).putExtra(EXTRA_HOST, host).putExtra(EXTRA_PORT, port)
                .putExtra(EXTRA_NAME, name).putExtra(EXTRA_GAIN, gain).putExtra(EXTRA_CODE, code);
        c.startForegroundService(i);
    }

    static void stop(Context c) {
        c.startService(new Intent(c, MicService.class).setAction(ACTION_STOP));
    }

    @Override
    public IBinder onBind(Intent i) {
        return null;
    }

    @Override
    public int onStartCommand(Intent intent, int flags, int startId) {
        if (intent == null || ACTION_STOP.equals(intent.getAction())) {
            shutdown();
            return START_NOT_STICKY;
        }
        startInForeground("Conectando…");
        if (running) {
            running = false;
            joinWorker();
        }
        String host = intent.getStringExtra(EXTRA_HOST);
        int port = intent.getIntExtra(EXTRA_PORT, 47801);
        String name = intent.getStringExtra(EXTRA_NAME);
        String code = intent.getStringExtra(EXTRA_CODE);
        gain = intent.getFloatExtra(EXTRA_GAIN, 1f);
        acquireLocks();
        running = true;
        state = SEARCHING;
        worker = new Thread(() -> run(name == null || name.isEmpty() ? "Celular" : name, host, port,
                code == null ? "" : code), "lsmic");
        worker.start();
        return START_NOT_STICKY;
    }

    private void startInForeground(String text) {
        NotificationManager nm = getSystemService(NotificationManager.class);
        if (nm.getNotificationChannel(CHANNEL) == null) {
            NotificationChannel ch = new NotificationChannel(CHANNEL, "Micrófono activo", NotificationManager.IMPORTANCE_LOW);
            ch.setShowBadge(false);
            nm.createNotificationChannel(ch);
        }
        Notification n = notification(text);
        if (Build.VERSION.SDK_INT >= 30) {
            startForeground(NOTIF_ID, n, ServiceInfo.FOREGROUND_SERVICE_TYPE_MICROPHONE);
        } else {
            startForeground(NOTIF_ID, n);
        }
    }

    private Notification notification(String text) {
        PendingIntent open = PendingIntent.getActivity(this, 0, new Intent(this, MainActivity.class)
                .addFlags(Intent.FLAG_ACTIVITY_SINGLE_TOP), PendingIntent.FLAG_IMMUTABLE);
        PendingIntent stop = PendingIntent.getService(this, 1, new Intent(this, MicService.class).setAction(ACTION_STOP),
                PendingIntent.FLAG_IMMUTABLE);
        return new Notification.Builder(this, CHANNEL)
                .setSmallIcon(android.R.drawable.ic_btn_speak_now)
                .setContentTitle("CantaMic")
                .setContentText(text)
                .setContentIntent(open)
                .setOngoing(true)
                .addAction(new Notification.Action.Builder(null, "Detener", stop).build())
                .build();
    }

    private void updateNotification(String text) {
        getSystemService(NotificationManager.class).notify(NOTIF_ID, notification(text));
    }

    private void acquireLocks() {
        if (wake == null) {
            wake = getSystemService(PowerManager.class).newWakeLock(PowerManager.PARTIAL_WAKE_LOCK, "cantamic:mic");
            wake.setReferenceCounted(false);
        }
        wake.acquire(4 * 60 * 60 * 1000L);
        if (wifi == null) {
            WifiManager wm = (WifiManager) getApplicationContext().getSystemService(Context.WIFI_SERVICE);
            int mode = Build.VERSION.SDK_INT >= 29 ? WifiManager.WIFI_MODE_FULL_LOW_LATENCY
                    : WifiManager.WIFI_MODE_FULL_HIGH_PERF;
            wifi = wm.createWifiLock(mode, "cantamic:mic");
            wifi.setReferenceCounted(false);
        }
        wifi.acquire();
    }

    private void joinWorker() {
        if (worker != null) {
            try {
                worker.join(1500);
            } catch (InterruptedException ignored) {
            }
            worker = null;
        }
    }

    private void shutdown() {
        running = false;
        joinWorker();
        if (wake != null && wake.isHeld()) wake.release();
        if (wifi != null && wifi.isHeld()) wifi.release();
        state = IDLE;
        slot = 0;
        level = 0;
        stopForeground(STOP_FOREGROUND_REMOVE);
        stopSelf();
    }

    @Override
    public void onDestroy() {
        running = false;
        if (toneReceiver != null) {
            try {
                unregisterReceiver(toneReceiver);
            } catch (IllegalArgumentException ignored) {
            }
            toneReceiver = null;
        }
        super.onDestroy();
    }

    private void run(String name, String hostText, int hostPort, String code) {
        Process.setThreadPriority(Process.THREAD_PRIORITY_URGENT_AUDIO);
        slot = 0;
        gameMode = false;
        playerLabel = "";
        song = "";
        gameListening = false;
        AudioRecord rec = null;
        try {
            int min = AudioRecord.getMinBufferSize(RATE, AudioFormat.CHANNEL_IN_MONO, AudioFormat.ENCODING_PCM_16BIT);
            rec = new AudioRecord(MediaRecorder.AudioSource.VOICE_RECOGNITION, RATE, AudioFormat.CHANNEL_IN_MONO,
                    AudioFormat.ENCODING_PCM_16BIT, Math.max(min, FRAMES * 2 * 6));
            if (rec.getState() != AudioRecord.STATE_INITIALIZED) {
                fail("No se pudo abrir el micrófono del celular.");
                return;
            }
            rec.startRecording();
            if (!code.isEmpty() && hostText != null && !hostText.isEmpty()) {
                runGame(rec, InetAddress.getByName(hostText), hostPort, code, false);
                return;
            }
            if (hostText == null || hostText.isEmpty()) {
                // automático: primero un juego con su micrófono propio (mod v8), si no, un receptor LSMIC
                state = SEARCHING;
                message = "Buscando el juego en tu Wi-Fi…";
                for (Discovery.Found f : Discovery.findGames(name, 1200)) {
                    if (f.cport > 0 && !f.ccode.isEmpty() && running) {
                        hostName = f.name.isEmpty() ? f.platform : f.name;
                        runGame(rec, f.addr, f.cport, f.ccode, true);
                        return;
                    }
                }
            }
            runLsmic(rec, name, hostText, hostPort);
        } catch (Exception e) {
            String why = e.getMessage();
            fail(why == null || why.isEmpty() ? "Se perdió la conexión con el juego. Pulsa Cantar para volver a conectar."
                    : "Error: " + why);
        } finally {
            if (rec != null) {
                try {
                    rec.stop();
                } catch (IllegalStateException ignored) {
                }
                rec.release();
            }
            level = 0;
            gameListening = false;
        }
    }

    /** 960 muestras a 48 kHz → 480 a 24 kHz con un filtro de 3 coeficientes (quita lo que daría alias). */
    private static int downsample(short[] in, short[] out, float g, short[] prev) {
        int peak = 0;
        int last = prev[0];
        for (int i = 0; i < out.length; i++) {
            int a = in[2 * i], b = 2 * i + 1 < in.length ? in[2 * i + 1] : a;
            float v = (last * 0.25f + a * 0.5f + b * 0.25f) * g;
            int s = v > 32767 ? 32767 : v < -32768 ? -32768 : (int) v;
            out[i] = (short) s;
            int abs = Math.abs(s);
            if (abs > peak) peak = abs;
            last = b;
        }
        prev[0] = (short) last;
        return peak;
    }

    /** Micrófono propio del juego (companion): el juego asigna el jugador y su color, y pide el audio cuando lo usa. */
    private void runGame(AudioRecord rec, InetAddress addr, int port, String code, boolean auto) throws Exception {
        gameMode = true;
        if (hostName == null || hostName.isEmpty()) hostName = addr.getHostAddress();
        short[] in48 = new short[CompanionClient.FRAME * 2];
        short[] out24 = new short[CompanionClient.FRAME];
        short[] prev = new short[1];
        int peak = 0;
        long lastLevel = 0;
        int attempt = 0;
        while (running) {
            try {
            if (attempt++ >= 0) {   // always: also the first time (a code chosen before the game restarted is stale)
                // the game may have restarted: its code (and port) change each time. Ask the console for the current ones
                Discovery.Found now = Discovery.query(addr);
                if (now != null && now.cport > 0 && !now.ccode.isEmpty()) {
                    if (!now.ccode.equals(code)) message = "El juego tiene un código nuevo (" + now.ccode + "): conectando…";
                    code = now.ccode;
                    port = now.cport;
                }
            }
            state = CONNECTING;
            message = "Conectando con el juego (código " + code + ")…";
            CompanionClient c = new CompanionClient(addr, port, code);
            c.setEvents(new CompanionClient.Events() {
                @Override
                public void onAssign(String label, int argb) {
                    playerLabel = label;
                    playerColor = argb;
                    slot = digits(label);
                    state = ACTIVE;
                    message = song.isEmpty() ? "Eres " + label + ". Canta cuando el juego te lo pida." : song;
                    updateNotification(label + " en Let's Sing");
                }

                @Override
                public void onUnassign() {
                    playerLabel = "";
                    slot = 0;
                    message = "El juego te quitó el jugador. Canta en la selección de jugadores para volver.";
                }

                @Override
                public void onMic(boolean on) {
                    gameListening = on;
                }

                @Override
                public void onSong(String artist, String title) {
                    song = artist + " - " + title;
                    message = song;
                }

                @Override
                public void onSongEnd() {
                    song = "";
                    message = playerLabel.isEmpty() ? "Canción terminada." : "Canción terminada. Sigues siendo " + playerLabel + ".";
                }
            });
            String err = c.connect(8000);
            if (err != null) {
                c.close();
                if (!running) return;
                message = err;
                state = LOST;
                for (int i = 0; i < 30 && running; i++) Thread.sleep(100);
                continue;
            }
            state = ACTIVE;
            message = "Conectado. Canta (un \"aaa\" largo) en la selección de jugadores para que el juego te asigne.";
            updateNotification("Conectado al juego");
            long lastKeep = 0;
            try {
            while (running && c.connected) {
                int got = 0;
                while (got < in48.length && running) {
                    int r = rec.read(in48, got, in48.length - got);
                    if (r <= 0) break;
                    got += r;
                }
                if (got < in48.length) continue;
                int p = downsample(in48, out24, gain, prev);
                if (System.currentTimeMillis() < toneUntil) p = Math.max(p, addTone(out24));
                if (p > peak) peak = p;
                if (c.micOn) {
                    c.sendAudio(out24);
                    packets++;
                }
                c.poll();
                long now = System.currentTimeMillis();
                if (now - lastKeep > 1000) {
                    c.sendKeepAlive();
                    lastKeep = now;
                }
                if (now - lastLevel > 60) {
                    level = peak / 32768f;
                    peak = 0;
                    lastLevel = now;
                }
                if (now - c.lastRx > 6000) {
                    message = "El juego dejó de contestar. Reconectando…";
                    break;
                }
            }
            } catch (RuntimeException | java.io.IOException e) {
                // the game closed or the Wi-Fi dropped in the middle of a packet: reconnect like any other loss
                message = "Se perdió la conexión con el juego. Reconectando…";
            }
            c.close();
            gameListening = false;
            if (running) {
                state = LOST;
                slot = 0;
                updateNotification("Sin conexión con el juego");
                Thread.sleep(1000);
            }
            } catch (InterruptedException e) {
                throw e;
            } catch (Exception e) {
                // the game closed or restarted, or the Wi-Fi dropped: keep trying (with its new code) until Detener
                state = LOST;
                slot = 0;
                gameListening = false;
                message = "Se perdió la conexión con el juego. Reconectando…";
                updateNotification("Sin conexión con el juego");
                Thread.sleep(2000);
            }
        }
    }

    /** 330 Hz a -7 dBFS sumado al audio (el juego necesita una voz clara para asignar). */
    private static int addTone(short[] out) {
        int peak = 0;
        for (int i = 0; i < out.length; i++) {
            int v = out[i] + (int) (15000 * Math.sin(tonePhase));
            tonePhase += 2 * Math.PI * 330.0 / 24000;
            if (tonePhase > 2 * Math.PI) tonePhase -= 2 * Math.PI;
            v = Math.max(-32768, Math.min(32767, v));
            out[i] = (short) v;
            peak = Math.max(peak, Math.abs(v));
        }
        return peak;
    }

    @Override
    public void onCreate() {
        super.onCreate();
        toneReceiver = new android.content.BroadcastReceiver() {
            @Override
            public void onReceive(Context c, Intent i) {
                toneUntil = System.currentTimeMillis() + Math.max(500, Math.min(10000, i.getIntExtra("ms", 4000)));
            }
        };
        android.content.IntentFilter f = new android.content.IntentFilter("dev.letssing.mic.TONO");
        if (Build.VERSION.SDK_INT >= 33) registerReceiver(toneReceiver, f, Context.RECEIVER_EXPORTED);
        else registerReceiver(toneReceiver, f);
    }

    private static int digits(String label) {
        for (int i = label.length() - 1; i >= 0; i--) {
            char ch = label.charAt(i);
            if (ch >= '1' && ch <= '9') return ch - '0';
        }
        return 0;
    }

    /** Receptor de PC o Android (lsmic_host / audin): LSMIC por UDP, 10 ms a 48 kHz. */
    private void runLsmic(AudioRecord rec, String name, String hostText, int hostPort) throws Exception {
        try (DatagramSocket sock = new DatagramSocket()) {
            sock.setBroadcast(true);
            InetAddress target = null;
            int targetPort = hostPort;
            boolean auto = hostText == null || hostText.isEmpty();
            byte[] hello = ("LSMIC1 HELLO " + Integer.toHexString(new SecureRandom().nextInt()) + " " + name)
                    .getBytes(StandardCharsets.UTF_8);
            InetAddress bcast = InetAddress.getByName("255.255.255.255");
            if (!auto) {
                target = InetAddress.getByName(hostText);
                hostName = hostText;
            }

            byte[] nameBytes = name.getBytes(StandardCharsets.UTF_8);
            if (nameBytes.length > 48) nameBytes = java.util.Arrays.copyOf(nameBytes, 48);
            int session = new SecureRandom().nextInt();
            ByteBuffer pkt = ByteBuffer.allocate(16 + FRAMES * 2 + nameBytes.length).order(ByteOrder.LITTLE_ENDIAN);
            short[] pcm = new short[FRAMES];
            byte[] back = new byte[512];
            sock.setSoTimeout(1);
            int seq = 0, peak = 0, shownSlot = -1;
            long lastLevel = 0, lastReply = System.currentTimeMillis(), lastHello = 0;
            state = target == null ? SEARCHING : CONNECTING;
            message = target == null ? "Buscando el juego en tu Wi-Fi…" : "Conectando…";
            while (running) {
                int got = 0;
                while (got < FRAMES && running) {
                    int r = rec.read(pcm, got, FRAMES - got);
                    if (r <= 0) break;
                    got += r;
                }
                if (got < FRAMES) continue;
                long now = System.currentTimeMillis();
                float g = gain;
                pkt.clear();
                pkt.put((byte) 'L').put((byte) 'S').put((byte) 'M').put((byte) '1').putInt(session).putInt(seq++)
                        .putShort((short) 0).putShort((short) FRAMES);
                for (int i = 0; i < FRAMES; i++) {
                    int s = (int) (pcm[i] * g);
                    if (s > 32767) s = 32767;
                    else if (s < -32768) s = -32768;
                    pkt.putShort((short) s);
                    int a = Math.abs(s);
                    if (a > peak) peak = a;
                }
                pkt.put(nameBytes);
                if (target != null) {
                    sock.send(new DatagramPacket(pkt.array(), pkt.position(), target, targetPort));
                    packets++;
                }
                if (auto && (target == null || state == LOST) && now - lastHello > 700) {
                    sock.send(new DatagramPacket(hello, hello.length, bcast, Discovery.MIC_PORT));
                    lastHello = now;
                }

                for (int k = 0; k < 4; k++) {        // vaciar las respuestas que llegaron
                    DatagramPacket p = new DatagramPacket(back, back.length);
                    try {
                        sock.receive(p);
                    } catch (SocketTimeoutException e) {
                        break;
                    }
                    int n = p.getLength();
                    if (n >= 9 && back[0] == 'L' && back[1] == 'S' && back[2] == 'M' && back[3] == 'S') {
                        if (target == null || !p.getAddress().equals(target)) continue;
                        lastReply = now;
                        int s = back[8] & 0xff;
                        if (s != shownSlot || state != (s > 0 ? ACTIVE : NO_SLOT)) {
                            shownSlot = s;
                            slot = s;
                            state = s > 0 ? ACTIVE : NO_SLOT;
                            message = s > 0 ? "Canta cuando el juego te lo pida." : "El juego ya tiene 4 micrófonos.";
                            updateNotification(s > 0 ? "Micrófono " + s + " en " + hostName : "Esperando un lugar libre");
                        }
                    } else if (auto && (target == null || state == LOST)) {
                        Discovery.Found f = Discovery.parseMic(p.getAddress(),
                                new String(back, 0, n, StandardCharsets.UTF_8));
                        if (f != null) {
                            target = f.addr;
                            targetPort = f.port;
                            hostName = f.name;
                            lastReply = now;
                            state = CONNECTING;
                            message = "Conectando con " + f.name + "…";
                        }
                    }
                }
                if (target != null && now - lastReply > 3000 && state != LOST) {
                    state = LOST;
                    slot = 0;
                    shownSlot = -1;
                    message = auto ? "Se perdió la conexión. Buscando de nuevo…" : "El juego no contesta.";
                    updateNotification("Sin conexión con el juego");
                }
                if (now - lastLevel > 60) {
                    level = peak / 32768f;
                    peak = 0;
                    lastLevel = now;
                }
            }
            if (target != null) {
                pkt.clear();
                pkt.put((byte) 'L').put((byte) 'S').put((byte) 'M').put((byte) '1').putInt(session).putInt(seq)
                        .putShort((short) 1).putShort((short) 0);
                for (int i = 0; i < 3; i++)
                    sock.send(new DatagramPacket(pkt.array(), pkt.position(), target, targetPort));
            }
        }
    }

    private void fail(String text) {
        message = text;
        state = ERROR;
        running = false;
    }
}
