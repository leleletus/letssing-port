package dev.letssing.mic;

import android.os.Handler;
import android.os.Looper;

import org.json.JSONObject;

import java.io.OutputStream;
import java.net.InetAddress;
import java.net.InetSocketAddress;
import java.net.Socket;
import java.nio.charset.StandardCharsets;
import java.util.concurrent.LinkedBlockingQueue;
import java.util.concurrent.TimeUnit;

/**
 * Conexión con el servidor de salas (TCP, una línea JSON por mensaje). Vuelve a conectar sola y, si estaba en una
 * sala, vuelve a entrar con el mismo código. Mide el desfase de reloj con el servidor (ping/pong) para la cuenta atrás.
 */
final class RoomClient {
    interface Listener {
        void onRoomMessage(JSONObject m);

        void onConnection(boolean connected, String detail);
    }

    private static RoomClient instance;

    static synchronized RoomClient get() {
        if (instance == null) instance = new RoomClient();
        return instance;
    }

    private final Handler ui = new Handler(Looper.getMainLooper());
    private final LinkedBlockingQueue<String> out = new LinkedBlockingQueue<>();
    private volatile Listener listener;
    private volatile boolean wanted;
    private volatile boolean connected;
    private volatile String host = "", name = "", link = "", code = "";
    private volatile int port = 47900;
    private volatile String resolvedIp = "";
    private volatile long offset;           // ms del servidor - ms del celular
    private volatile long bestRtt = Long.MAX_VALUE;
    private Thread thread;
    private Socket socket;

    void setListener(Listener l) {
        listener = l;
    }

    boolean isConnected() {
        return connected;
    }

    String code() {
        return code;
    }

    String serverIp() {
        return resolvedIp;
    }

    int port() {
        return port;
    }

    String link() {
        return link;
    }

    long serverToLocal(long serverMs) {
        return serverMs - offset;
    }

    /** Conecta (o reconecta con otros datos). code vacío = sin sala todavía. */
    synchronized void connect(String host, int port, String name, String link, String code) {
        boolean same = wanted && host.equals(this.host) && port == this.port && name.equals(this.name)
                && link.equals(this.link);
        this.host = host;
        this.port = port;
        this.name = name;
        this.link = link;
        this.code = code == null ? "" : code;
        wanted = true;
        if (same && thread != null && thread.isAlive()) return;
        out.clear();
        closeSocket();
        bestRtt = Long.MAX_VALUE;
        Thread t = new Thread(this::loop, "room");
        thread = t;
        t.start();
    }

    synchronized void disconnect() {
        wanted = false;
        code = "";
        out.clear();
        closeSocket();
    }

    void send(JSONObject m) {
        out.offer(m.toString());
    }

    void sendType(String t, Object... kv) {
        try {
            JSONObject m = new JSONObject().put("t", t);
            for (int i = 0; i + 1 < kv.length; i += 2) m.put((String) kv[i], kv[i + 1]);
            send(m);
        } catch (Exception ignored) {
        }
    }

    void rememberCode(String code) {
        this.code = code == null ? "" : code;
    }

    private synchronized void closeSocket() {
        if (socket != null) {
            try {
                socket.close();
            } catch (Exception ignored) {
            }
            socket = null;
        }
    }

    private void post(JSONObject m) {
        Listener l = listener;
        if (l != null) ui.post(() -> l.onRoomMessage(m));
    }

    private void status(boolean c, String detail) {
        connected = c;
        Listener l = listener;
        if (l != null) ui.post(() -> l.onConnection(c, detail));
    }

    private void loop() {
        Thread me = Thread.currentThread();
        int delay = 1000;
        while (wanted && thread == me) {
            Socket s = new Socket();
            try {
                status(false, "Conectando con el servidor…");
                InetAddress addr = InetAddress.getByName(host);
                resolvedIp = addr.getHostAddress();
                s.connect(new InetSocketAddress(addr, port), 6000);
                s.setTcpNoDelay(true);
                s.setSoTimeout(100);
                synchronized (this) {
                    if (thread != me) {
                        s.close();
                        return;
                    }
                    socket = s;
                }
                JSONObject hello = new JSONObject().put("t", "hello").put("v", 2).put("kind", "phone")
                        .put("name", name).put("link", link);
                if (!code.isEmpty()) hello.put("code", code);
                OutputStream os = s.getOutputStream();
                os.write((hello + "\n").getBytes(StandardCharsets.UTF_8));
                java.io.InputStream in = s.getInputStream();
                java.io.ByteArrayOutputStream acc = new java.io.ByteArrayOutputStream();
                byte[] buf = new byte[4096];
                java.util.ArrayDeque<String> lines = new java.util.ArrayDeque<>();
                status(true, "Conectado");
                delay = 1000;
                long lastPing = 0;
                while (wanted && thread == me) {
                    long now = System.currentTimeMillis();
                    if (now - lastPing > 2000) {
                        os.write(("{\"t\":\"ping\",\"c\":" + now + "}\n").getBytes(StandardCharsets.UTF_8));
                        lastPing = now;
                    }
                    String o;
                    while ((o = out.poll(0, TimeUnit.MILLISECONDS)) != null)
                        os.write((o + "\n").getBytes(StandardCharsets.UTF_8));
                    os.flush();
                    if (lines.isEmpty()) {
                        int n;
                        try {
                            n = in.read(buf);
                        } catch (java.net.SocketTimeoutException e) {
                            continue;
                        }
                        if (n < 0) break;
                        for (int i = 0; i < n; i++) {
                            if (buf[i] == '\n') {
                                lines.add(new String(acc.toByteArray(), StandardCharsets.UTF_8));
                                acc.reset();
                            } else {
                                acc.write(buf[i]);
                            }
                        }
                        if (acc.size() > 65536) break;
                        continue;
                    }
                    JSONObject m = new JSONObject(lines.poll());
                    String t = m.optString("t");
                    if (t.equals("pong")) {
                        long c = m.optLong("c"), sv = m.optLong("s"), back = System.currentTimeMillis();
                        long rtt = back - c;
                        if (rtt <= bestRtt + 15) {   // quedarse con las mediciones de menor demora
                            bestRtt = Math.min(bestRtt, rtt);
                            offset = sv - (c + back) / 2;
                        }
                        continue;
                    }
                    if (t.equals("joined")) code = m.optString("code");
                    if (t.equals("left")) code = "";
                    if (t.equals("error") && "no_room".equals(m.optString("code"))) code = "";
                    post(m);
                }
            } catch (Exception e) {
                if (wanted && thread == me) status(false, "Sin conexión con el servidor (" + e.getClass().getSimpleName() + ")");
            } finally {
                try {
                    s.close();
                } catch (Exception ignored) {
                }
            }
            if (!wanted || thread != me) break;
            status(false, "Reintentando…");
            try {
                Thread.sleep(delay);
            } catch (InterruptedException ignored) {
            }
            delay = Math.min(delay * 2, 8000);
        }
        if (thread == me) status(false, "");
    }
}
