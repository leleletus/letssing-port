package dev.letssing.mic;

import java.net.DatagramPacket;
import java.net.DatagramSocket;
import java.net.InetAddress;
import java.net.SocketTimeoutException;
import java.nio.charset.StandardCharsets;
import java.util.ArrayList;
import java.util.List;

/**
 * Búsqueda en la red de la casa, por difusión UDP:
 *  - receptores de micrófono (PC con lsmic_host, Android con el juego, Switch con el mod): "LSMIC1 HELLO" al 47800,
 *    responden "LSMIC1 HOST <nombre> <puerto de audio>";
 *  - juegos que se pueden unir a una sala (mod en Switch o PC): "LSLINK1 FIND" al 47810, responden "LSLINK1 HERE"
 *    con líneas clave=valor.
 */
final class Discovery {
    static final int MIC_PORT = 47800;
    static final int LINK_PORT = 47810;

    static final class Found {
        final InetAddress addr;
        final int port;
        final String name;
        final String platform;
        final String room;
        final String link;
        int cport;              // micrófono propio del juego (mod v8): puerto y código del menú
        String ccode = "";
        int friends, joined;    // mod v9: amigos de la sala en esta consola y los que ya son jugadores
        boolean select;         // la consola está en la selección de jugadores
        boolean inRoom;

        Found(InetAddress addr, int port, String name, String platform, String room, String link) {
            this.addr = addr;
            this.port = port;
            this.name = name;
            this.platform = platform;
            this.room = room;
            this.link = link;
        }

        String key() {
            return addr.getHostAddress() + ":" + port;
        }
    }

    private Discovery() {
    }

    static List<Found> findMicHosts(String myName, int timeoutMs) {
        return scan(("LSMIC1 HELLO scan " + myName).getBytes(StandardCharsets.UTF_8), MIC_PORT, timeoutMs, false);
    }

    static List<Found> findGames(String myName, int timeoutMs) {
        return scan(("LSLINK1 FIND\nname=" + myName + "\n").getBytes(StandardCharsets.UTF_8), LINK_PORT, timeoutMs,
                true);
    }

    private static List<Found> scan(byte[] ask, int port, int timeoutMs, boolean link) {
        List<Found> out = new ArrayList<>();
        try (DatagramSocket s = new DatagramSocket()) {
            s.setBroadcast(true);
            s.setSoTimeout(150);
            InetAddress bcast = InetAddress.getByName("255.255.255.255");
            byte[] buf = new byte[1024];
            long end = System.currentTimeMillis() + timeoutMs, nextAsk = 0;
            while (System.currentTimeMillis() < end) {
                if (System.currentTimeMillis() >= nextAsk) {
                    s.send(new DatagramPacket(ask, ask.length, bcast, port));
                    nextAsk = System.currentTimeMillis() + 400;
                }
                try {
                    DatagramPacket p = new DatagramPacket(buf, buf.length);
                    s.receive(p);
                    String reply = new String(p.getData(), 0, p.getLength(), StandardCharsets.UTF_8);
                    Found f = link ? parseLink(p.getAddress(), reply) : parseMic(p.getAddress(), reply);
                    if (f != null && out.stream().noneMatch(x -> x.key().equals(f.key()))) out.add(f);
                } catch (SocketTimeoutException ignored) {
                }
            }
        } catch (Exception ignored) {
        }
        return out;
    }

    static Found parseMic(InetAddress from, String reply) {
        if (!reply.startsWith("LSMIC1 HOST ")) return null;
        String rest = reply.substring(12).trim();
        int sp = rest.lastIndexOf(' ');
        if (sp < 0) return null;
        try {
            return new Found(from, Integer.parseInt(rest.substring(sp + 1).trim()), rest.substring(0, sp), "", "", "");
        } catch (NumberFormatException e) {
            return null;
        }
    }

    static Found parseLink(InetAddress from, String reply) {
        if (!reply.startsWith("LSLINK1 HERE")) return null;
        String name = "Juego", platform = "", room = "", link = "", ccode = "";
        int cport = 0, friends = 0, joined = 0;
        boolean select = false, inRoom = false;
        for (String line : reply.split("\n")) {
            int eq = line.indexOf('=');
            if (eq < 0) continue;
            String k = line.substring(0, eq).trim(), v = line.substring(eq + 1).trim();
            switch (k) {
                case "name": name = v; break;
                case "platform": platform = v; break;
                case "room": room = v; break;
                case "link": link = v; break;
                case "ccode": ccode = v; break;
                case "friends": friends = toInt(v); break;
                case "joined": joined = toInt(v); break;
                case "select": select = "1".equals(v); break;
                case "server": inRoom = "1".equals(v); break;
                case "cport":
                    try {
                        cport = Integer.parseInt(v);
                    } catch (NumberFormatException ignored) {
                    }
                    break;
                default: break;
            }
        }
        Found f = new Found(from, LINK_PORT, name, platform, room, link);
        f.cport = cport;
        f.ccode = ccode;
        f.friends = friends;
        f.joined = joined;
        f.select = select;
        f.inRoom = inRoom;
        return f;
    }

    private static int toInt(String v) {
        try {
            return Integer.parseInt(v.trim());
        } catch (NumberFormatException e) {
            return 0;
        }
    }

    /** Pregunta a una consola conocida cómo está (sala, selección de jugadores, amigos). null si no contesta. */
    static Found query(InetAddress game) {
        byte[] ask = "LSLINK1 FIND\n".getBytes(StandardCharsets.UTF_8);
        try (DatagramSocket s = new DatagramSocket()) {
            s.setSoTimeout(400);
            byte[] buf = new byte[1024];
            for (int i = 0; i < 2; i++) {
                s.send(new DatagramPacket(ask, ask.length, game, LINK_PORT));
                try {
                    DatagramPacket p = new DatagramPacket(buf, buf.length);
                    s.receive(p);
                    return parseLink(p.getAddress(), new String(p.getData(), 0, p.getLength(), StandardCharsets.UTF_8));
                } catch (SocketTimeoutException ignored) {
                }
            }
        } catch (Exception ignored) {
        }
        return null;
    }

    /** "Sumar amigos al juego": los amigos de la sala toman los siguientes jugadores en la consola. */
    static boolean sendAdd(InetAddress game) {
        return ask(game, "LSLINK1 ADD\n", "LSLINK1 OK");
    }

    /** La IPv4 del celular en la red local (Wi-Fi), o null. */
    static InetAddress localAddress() {
        try {
            for (java.net.NetworkInterface ni : java.util.Collections.list(java.net.NetworkInterface.getNetworkInterfaces())) {
                if (!ni.isUp() || ni.isLoopback()) continue;
                for (InetAddress a : java.util.Collections.list(ni.getInetAddresses())) {
                    if (a instanceof java.net.Inet4Address && a.isSiteLocalAddress()) return a;
                }
            }
        } catch (Exception ignored) {
        }
        return null;
    }

    /** Le pide a un juego que entre a una sala (y espera su confirmación). */
    static boolean sendRoom(InetAddress game, String serverIp, int serverPort, String code, String link, String name) {
        String msg = "LSLINK1 ROOM\nserver=" + serverIp + "\nport=" + serverPort + "\ncode=" + code + "\nlink=" + link
                + "\nname=" + name + "\n";
        return ask(game, msg, "LSLINK1 OK");
    }

    static boolean sendLeave(InetAddress game, String link) {
        return ask(game, "LSLINK1 LEAVE\nlink=" + link + "\n", "LSLINK1 OK");
    }

    private static boolean ask(InetAddress game, String msg, String expect) {
        byte[] data = msg.getBytes(StandardCharsets.UTF_8);
        try (DatagramSocket s = new DatagramSocket()) {
            s.setSoTimeout(300);
            byte[] buf = new byte[512];
            for (int i = 0; i < 8; i++) {
                s.send(new DatagramPacket(data, data.length, game, LINK_PORT));
                try {
                    DatagramPacket p = new DatagramPacket(buf, buf.length);
                    s.receive(p);
                    if (new String(p.getData(), 0, p.getLength(), StandardCharsets.UTF_8).startsWith(expect))
                        return true;
                } catch (SocketTimeoutException ignored) {
                }
            }
        } catch (Exception ignored) {
        }
        return false;
    }
}
