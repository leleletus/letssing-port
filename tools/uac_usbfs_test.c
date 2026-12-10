// Prueba de captura isócrona por usbfs (el mismo método que dm/host/hle_audin.c usa en Android) con varios micrófonos USB a la vez.
// Uso (root): uac_usbfs_test <segundos> <alt> <canales> /dev/bus/usb/BBB/DDD [/dev/bus/usb/BBB/DDD ...]
// Toma la interfaz 1 (streaming) de cada dispositivo quitándole el driver del kernel, fija el alt y 48 kHz, lee el endpoint 0x81
// y al final dice cuántos paquetes llegaron con datos y cuántos con error en cada uno. Al salir el kernel recupera el dispositivo.
#include <errno.h>
#include <fcntl.h>
#include <linux/usbdevice_fs.h>
#include <poll.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/ioctl.h>
#include <time.h>
#include <unistd.h>

enum { URBS = 8, PKTS = 8, MAXPKT = 200 };
static double now(void) { struct timespec t; clock_gettime(CLOCK_MONOTONIC, &t); return t.tv_sec + t.tv_nsec / 1e9; }

int main(int argc, char **argv) {
    if (argc < 5) { fprintf(stderr, "uso: %s <segundos> <alt> <canales> <dispositivo>...\n", argv[0]); return 2; }
    double secs = atof(argv[1]); int alt = atoi(argv[2]), ch = atoi(argv[3]), n = argc - 4;
    int fd[8]; long ok[8] = {0}, err[8] = {0}, bytes[8] = {0}; int lasterr[8] = {0};
    for (int i = 0; i < n && i < 8; i++) {
        fd[i] = open(argv[4 + i], O_RDWR);
        if (fd[i] < 0) { perror(argv[4 + i]); return 1; }
        struct usbdevfs_disconnect_claim dc = { .interface = 1, .flags = 0 };
        for (unsigned ifn = 0; ifn <= 1; ifn++) { dc.interface = ifn; if (ioctl(fd[i], USBDEVFS_DISCONNECT_CLAIM, &dc) < 0) fprintf(stderr, "%s: claim %u: %s\n", argv[4 + i], ifn, strerror(errno)); }
        struct usbdevfs_setinterface si = { 1, (unsigned)alt };
        if (ioctl(fd[i], USBDEVFS_SETINTERFACE, &si) < 0) fprintf(stderr, "%s: setinterface: %s\n", argv[4 + i], strerror(errno));
        uint8_t hz[3] = { 0x80, 0xbb, 0x00 };
        struct usbdevfs_ctrltransfer ct = { 0x22, 0x01, 0x0100, 0x81, 3, 1000, hz };
        if (ioctl(fd[i], USBDEVFS_CONTROL, &ct) < 0) fprintf(stderr, "%s: set rate: %s\n", argv[4 + i], strerror(errno));
        for (int u = 0; u < URBS; u++) {
            struct usbdevfs_urb *r = calloc(1, sizeof *r + PKTS * sizeof(struct usbdevfs_iso_packet_desc));
            r->type = USBDEVFS_URB_TYPE_ISO; r->endpoint = 0x81; r->flags = USBDEVFS_URB_ISO_ASAP;
            r->buffer = calloc(PKTS, MAXPKT); r->buffer_length = PKTS * MAXPKT; r->number_of_packets = PKTS;
            for (int k = 0; k < PKTS; k++) r->iso_frame_desc[k].length = MAXPKT;
            if (ioctl(fd[i], USBDEVFS_SUBMITURB, r) < 0) fprintf(stderr, "%s: submit: %s\n", argv[4 + i], strerror(errno));
        }
    }
    double end = now() + secs;
    while (now() < end) {
        int any = 0;
        for (int i = 0; i < n; i++) {
            struct usbdevfs_urb *r = NULL;
            if (ioctl(fd[i], USBDEVFS_REAPURBNDELAY, &r) < 0) continue;
            any = 1;
            for (int k = 0; k < r->number_of_packets; k++) {
                if (r->iso_frame_desc[k].status) { err[i]++; lasterr[i] = (int)r->iso_frame_desc[k].status; }
                else { ok[i]++; bytes[i] += r->iso_frame_desc[k].actual_length; }
            }
            ioctl(fd[i], USBDEVFS_SUBMITURB, r);
        }
        if (!any) usleep(1000);
    }
    for (int i = 0; i < n; i++) {
        printf("%s: paquetes con datos %ld, con error %ld (último %d), %.0f cuadros/s a %d canales\n", argv[4 + i], ok[i], err[i], lasterr[i], bytes[i] / (2.0 * ch) / secs, ch);
        for (unsigned ifn = 0; ifn <= 1; ifn++) { ioctl(fd[i], USBDEVFS_RELEASEINTERFACE, &ifn); struct usbdevfs_ioctl c = { (int)ifn, USBDEVFS_CONNECT, NULL }; ioctl(fd[i], USBDEVFS_IOCTL, &c); }
        close(fd[i]);
    }
    return 0;
}
