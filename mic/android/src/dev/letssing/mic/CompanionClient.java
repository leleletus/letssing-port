package dev.letssing.mic;

import java.io.IOException;
import java.net.Inet4Address;
import java.net.InetAddress;
import java.net.InetSocketAddress;
import java.nio.ByteBuffer;
import java.nio.ByteOrder;
import java.nio.channels.DatagramChannel;
import java.nio.charset.StandardCharsets;
import java.util.HashMap;
import java.util.Map;
import java.util.TreeSet;

/**
 * El micrófono de celular PROPIO de Let's Sing 2026 (el "companion" del juego), con nuestra implementación.
 * El juego abre un servidor UDP con LiteNetLib 0.9.5 (ProtocolId 11) y acepta como clave de conexión el código que
 * muestra en el menú principal ("Code appli"; con el mod, un código local como 48-570). Mensajes de usuario:
 * [byte tipo][carga]. Audio: tipo 59 con int16 n + n bytes de PCM16 LE mono a 24 kHz (20 ms = 960 bytes).
 * Ver letssing-port/docs/05_COMPANION_RE.md.
 */
final class CompanionClient {
    interface Events {
        void onAssign(String label, int argb);

        void onUnassign();

        void onMic(boolean on);

        void onSong(String artist, String title);

        void onSongEnd();
    }

    static final int DEFAULT_PORT = 3074;
    static final int RATE = 24000;
    static final int FRAME = 480;      // 20 ms

    // PacketProperty de LiteNetLib 0.9.5
    private static final int UNRELIABLE = 0, CHANNELED = 1, ACK = 2, PING = 3, PONG = 4, CONNECT_REQUEST = 5,
            CONNECT_ACCEPT = 6, DISCONNECT = 7, MTU_CHECK = 9, MTU_OK = 10, MERGED = 12, INVALID_PROTOCOL = 15;
    private static final int PROTOCOL_ID = 11, WINDOW = 64, MAX_SEQ = 32768;
    // NetworkMessageType del juego
    private static final int MIC_ON = 48, MIC_OFF = 49, MSG_DISCONNECT = 56, ASSIGN = 54, AUDIO_DATA = 59,
            UNASSIGN = 67, MSG_PING = 68, MIC_SPECS = 70, START_SONG = 71, STOP_SONG = 72;
    private static final long TICKS_EPOCH = 621355968000000000L;

    private final InetSocketAddress addr;
    private final String code;
    private final DatagramChannel ch;
    private final ByteBuffer in = ByteBuffer.allocate(2048).order(ByteOrder.LITTLE_ENDIAN);
    private final ByteBuffer audio = ByteBuffer.allocate(4 + FRAME * 2).order(ByteOrder.LITTLE_ENDIAN);
    private final Map<Integer, int[]> windowStart = new HashMap<>();
    private final Map<Integer, TreeSet<Integer>> received = new HashMap<>();
    private final long connectTime = System.currentTimeMillis() * 10000L + TICKS_EPOCH;
    private int connNum = (int) (System.nanoTime() & 3);
    private Events events;
    volatile boolean connected;
    volatile boolean micOn;
    volatile long lastRx;

    CompanionClient(InetAddress host, int port, String code) throws IOException {
        this.addr = new InetSocketAddress(host, port);
        this.code = code;
        ch = DatagramChannel.open();
        ch.configureBlocking(false);
        ch.connect(addr);
    }

    void setEvents(Events e) {
        events = e;
    }

    /** Código "48-570" → la IP del juego en la misma red que el celular (la parte antes del guion es el último número). */
    static InetAddress addressFromCode(String code, InetAddress phone) {
        if (!(phone instanceof Inet4Address)) return null;
        int dash = code.indexOf('-');
        String head = dash > 0 ? code.substring(0, dash) : code.length() > 3 ? code.substring(0, code.length() - 3) : "";
        try {
            int last = Integer.parseInt(head.trim());
            if (last < 1 || last > 254) return null;
            byte[] b = phone.getAddress().clone();
            b[3] = (byte) last;
            return InetAddress.getByAddress(b);
        } catch (Exception e) {
            return null;
        }
    }

    /** "48570" o "48 570" → "48-570", la forma en que el juego lo muestra y lo compara. */
    static String normalizeCode(String typed) {
        String t = typed.trim().replace(' ', '-');
        if (t.indexOf('-') < 0 && t.length() > 3 && t.matches("\\d+")) {
            t = t.substring(0, t.length() - 3) + "-" + t.substring(t.length() - 3);
        }
        return t;
    }

    private void header(ByteBuffer b, int prop) {
        b.put((byte) ((prop & 0x1F) | (connNum << 5)));
    }

    private void send(ByteBuffer b) throws IOException {
        b.flip();
        ch.write(b);
    }

    /** Pide la conexión hasta que el juego acepte o pase el tiempo. Devuelve null si conectó, o el motivo. */
    String connect(long timeoutMs) throws IOException, InterruptedException {
        byte[] key = code.getBytes(StandardCharsets.UTF_8);
        long end = System.currentTimeMillis() + timeoutMs, nextTry = 0;
        while (System.currentTimeMillis() < end) {
            if (System.currentTimeMillis() >= nextTry) {
                ByteBuffer b = ByteBuffer.allocate(14 + 16 + 4 + key.length).order(ByteOrder.LITTLE_ENDIAN);
                header(b, CONNECT_REQUEST);
                b.putInt(PROTOCOL_ID).putLong(connectTime).put((byte) 16);
                // SocketAddress de .NET para IPv4: familia 2 (LE), puerto (BE), IP, 8 de relleno
                b.put((byte) 2).put((byte) 0).put((byte) (addr.getPort() >> 8)).put((byte) addr.getPort());
                b.put(addr.getAddress().getAddress()).put(new byte[8]);
                b.putInt(key.length).put(key);
                send(b);
                nextTry = System.currentTimeMillis() + 500;
            }
            in.clear();
            if (ch.read(in) > 0) {
                in.flip();
                int prop = in.get(0) & 0x1F;
                if (prop == CONNECT_ACCEPT && in.limit() >= 11) {
                    connNum = in.get(9) & 3;
                    connected = true;
                    lastRx = System.currentTimeMillis();
                    ByteBuffer specs = ByteBuffer.allocate(8).order(ByteOrder.LITTLE_ENDIAN);
                    header(specs, UNRELIABLE);
                    specs.put((byte) MIC_SPECS).putInt(RATE).put((byte) 1);
                    send(specs);
                    return null;
                }
                if (prop == DISCONNECT) return "El juego no aceptó el código. Revisa el número del menú principal.";
                if (prop == INVALID_PROTOCOL) return "Ese juego usa otra versión del protocolo.";
            } else {
                Thread.sleep(10);
            }
        }
        return "El juego no contesta. ¿Está en el menú principal, en la misma Wi-Fi?";
    }

    /** Lee todo lo que llegó y responde lo necesario (acks, pings). */
    void poll() throws IOException {
        for (int i = 0; i < 64; i++) {
            in.clear();
            if (ch.read(in) <= 0) return;
            in.flip();
            lastRx = System.currentTimeMillis();
            byte[] data = new byte[in.limit()];
            in.get(data);
            handle(data, 0, data.length);
        }
    }

    private void handle(byte[] d, int off, int len) throws IOException {
        if (len < 1) return;
        int prop = d[off] & 0x1F;
        switch (prop) {
            case MERGED: {
                int p = off + 1;
                while (p + 2 <= off + len) {
                    int n = (d[p] & 0xFF) | (d[p + 1] & 0xFF) << 8;
                    handle(d, p + 2, Math.min(n, off + len - p - 2));
                    p += 2 + n;
                }
                break;
            }
            case PING: {
                if (len < 3) break;
                ByteBuffer b = ByteBuffer.allocate(11).order(ByteOrder.LITTLE_ENDIAN);
                header(b, PONG);
                b.put(d[off + 1]).put(d[off + 2]).putLong(System.currentTimeMillis() * 10000L + TICKS_EPOCH);
                send(b);
                break;
            }
            case UNRELIABLE:
                user(d, off + 1, len - 1);
                break;
            case CHANNELED: {
                if (len < 4) break;
                int seq = (d[off + 1] & 0xFF) | (d[off + 2] & 0xFF) << 8;
                int chan = d[off + 3] & 0xFF;
                int method = chan % 4;
                if (method == 0 || method == 2) {
                    int[] start = windowStart.computeIfAbsent(chan, k -> new int[1]);
                    TreeSet<Integer> got = received.computeIfAbsent(chan, k -> new TreeSet<>());
                    int rel = Math.floorMod(seq - start[0], MAX_SEQ);
                    if (rel >= MAX_SEQ / 2) {
                        sendAck(chan);
                        break;
                    }
                    if (rel >= WINDOW) {
                        start[0] = Math.floorMod(seq - WINDOW + 1, MAX_SEQ);
                        got.removeIf(s -> Math.floorMod(s - start[0], MAX_SEQ) >= WINDOW);
                    }
                    boolean dup = !got.add(seq);
                    sendAck(chan);
                    if (!dup) user(d, off + 4, len - 4);
                } else if (method == 3) {
                    ByteBuffer b = ByteBuffer.allocate(4).order(ByteOrder.LITTLE_ENDIAN);
                    header(b, ACK);
                    b.putShort((short) seq).put((byte) chan);
                    send(b);
                    user(d, off + 4, len - 4);
                } else {
                    user(d, off + 4, len - 4);
                }
                break;
            }
            case MTU_CHECK: {
                ByteBuffer b = ByteBuffer.allocate(len).order(ByteOrder.LITTLE_ENDIAN);
                b.put(d, off, len);
                b.put(0, (byte) ((d[off] & 0xE0) | MTU_OK));
                send(b);
                break;
            }
            case DISCONNECT:
                connected = false;
                break;
            default:
                break;
        }
    }

    private void sendAck(int chan) throws IOException {
        int start = windowStart.get(chan)[0];
        byte[] bits = new byte[WINDOW / 8];
        for (int s : received.get(chan)) {
            int idx = s % WINDOW;
            bits[idx / 8] |= (byte) (1 << (idx % 8));
        }
        ByteBuffer b = ByteBuffer.allocate(4 + bits.length).order(ByteOrder.LITTLE_ENDIAN);
        header(b, ACK);
        b.putShort((short) start).put((byte) chan).put(bits);
        send(b);
    }

    private static String readString(ByteBuffer b) {
        if (b.remaining() < 4) return "";
        int n = b.getInt();
        if (n <= 0 || n > b.remaining()) return "";
        byte[] s = new byte[n];
        b.get(s);
        return new String(s, StandardCharsets.UTF_8);
    }

    private void user(byte[] d, int off, int len) throws IOException {
        if (len < 1) return;
        int type = d[off] & 0xFF;
        ByteBuffer b = ByteBuffer.wrap(d, off + 1, len - 1).order(ByteOrder.LITTLE_ENDIAN);
        Events e = events;
        switch (type) {
            case MIC_ON:
                micOn = true;
                if (e != null) e.onMic(true);
                break;
            case MIC_OFF:
                micOn = false;
                if (e != null) e.onMic(false);
                break;
            case ASSIGN: {
                String label = readString(b);
                int argb = 0xFF8C5CFF;
                if (b.remaining() >= 16) {
                    float r = b.getFloat(), g = b.getFloat(), bl = b.getFloat(), a = b.getFloat();
                    argb = (Math.round(clamp(a) * 255) << 24) | (Math.round(clamp(r) * 255) << 16)
                            | (Math.round(clamp(g) * 255) << 8) | Math.round(clamp(bl) * 255);
                }
                if (e != null) e.onAssign(label, argb | 0xFF000000);
                break;
            }
            case UNASSIGN:
                if (e != null) e.onUnassign();
                break;
            case START_SONG: {
                String artist = readString(b), title = readString(b);
                if (e != null) e.onSong(artist, title);
                break;
            }
            case STOP_SONG:
                if (e != null) e.onSongEnd();
                break;
            case MSG_PING: {      // el juego mide la demora: devolver el mismo número
                ByteBuffer p = ByteBuffer.allocate(6).order(ByteOrder.LITTLE_ENDIAN);
                header(p, UNRELIABLE);
                p.put((byte) MSG_PING);
                if (b.remaining() >= 4) p.putInt(b.getInt());
                else p.putInt(0);
                send(p);
                break;
            }
            default:
                break;
        }
    }

    private static float clamp(float v) {
        return Math.max(0f, Math.min(1f, v));
    }

    /** Manda 20 ms de voz (480 muestras a 24 kHz). */
    void sendAudio(short[] pcm) throws IOException {
        audio.clear();
        header(audio, UNRELIABLE);
        audio.put((byte) AUDIO_DATA).putShort((short) (FRAME * 2));
        for (int i = 0; i < FRAME; i++) audio.putShort(pcm[i]);
        send(audio);
    }

    void sendKeepAlive() throws IOException {
        ByteBuffer p = ByteBuffer.allocate(6).order(ByteOrder.LITTLE_ENDIAN);
        header(p, UNRELIABLE);
        p.put((byte) MSG_PING).putInt((int) (System.currentTimeMillis() & 0x7FFFFFFF));
        send(p);
    }

    void close() {
        try {
            if (connected) {
                ByteBuffer m = ByteBuffer.allocate(2);
                header(m, UNRELIABLE);
                m.put((byte) MSG_DISCONNECT);
                send(m);
                ByteBuffer b = ByteBuffer.allocate(9).order(ByteOrder.LITTLE_ENDIAN);
                header(b, DISCONNECT);
                b.putLong(connectTime);
                send(b);
            }
        } catch (IOException ignored) {
        }
        connected = false;
        try {
            ch.close();
        } catch (IOException ignored) {
        }
    }
}
