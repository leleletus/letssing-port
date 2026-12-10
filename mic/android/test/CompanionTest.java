package dev.letssing.mic;

import java.net.InetAddress;

/** Prueba de escritorio de CompanionClient (la misma clase de la app) contra el juego: tono de 330 Hz a 24 kHz. */
public final class CompanionTest {
    public static void main(String[] a) throws Exception {
        CompanionClient c = new CompanionClient(InetAddress.getByName(a[0]), Integer.parseInt(a[1]), a[2]);
        int seconds = a.length > 3 ? Integer.parseInt(a[3]) : 60;
        c.setEvents(new CompanionClient.Events() {
            public void onAssign(String label, int argb) { log("ASSIGN " + label + String.format(" #%08X", argb)); }
            public void onUnassign() { log("UNASSIGN"); }
            public void onMic(boolean on) { log(on ? "MIC_ON" : "MIC_OFF"); }
            public void onSong(String artist, String title) { log("START_SONG " + artist + " - " + title); }
            public void onSongEnd() { log("STOP_SONG"); }
        });
        String err = c.connect(8000);
        System.out.println("RESULTADO " + (err == null ? "accepted" : err));
        if (err != null) return;
        short[] pcm = new short[CompanionClient.FRAME];
        double phase = 0;
        long next = System.nanoTime(), end = System.currentTimeMillis() + seconds * 1000L, lastKeep = 0;
        int sent = 0;
        while (System.currentTimeMillis() < end && c.connected) {
            long now = System.nanoTime();
            if (now >= next) {
                for (int i = 0; i < pcm.length; i++) {
                    pcm[i] = (short) (12000 * Math.sin(phase));
                    phase += 2 * Math.PI * 330 / CompanionClient.RATE;
                }
                if (c.micOn) {
                    c.sendAudio(pcm);
                    sent++;
                }
                next += 20_000_000L;
            }
            c.poll();
            if (System.currentTimeMillis() - lastKeep > 1000) {
                c.sendKeepAlive();
                lastKeep = System.currentTimeMillis();
            }
            if (System.currentTimeMillis() - c.lastRx > 8000) {
                log("sin noticias del juego");
                break;
            }
            Thread.sleep(2);
        }
        c.close();
        System.out.println("FIN: " + sent + " paquetes de audio");
    }

    static void log(String s) {
        System.out.println(java.time.LocalTime.now().withNano(0) + " juego -> " + s);
    }
}
