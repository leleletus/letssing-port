// Lista las entradas de audio tal como las ve SDL3 (los nombres que usa EDEN_MICS en el parche de Lichii).
#include <SDL3/SDL.h>
#include <stdio.h>
int main(void) {
    if (!SDL_Init(SDL_INIT_AUDIO)) { fprintf(stderr, "SDL_Init: %s\n", SDL_GetError()); return 1; }
    printf("driver: %s\n", SDL_GetCurrentAudioDriver());
    int n = 0; SDL_AudioDeviceID *d = SDL_GetAudioRecordingDevices(&n);
    for (int i = 0; i < n; i++) {
        SDL_AudioSpec s; int frames = 0; SDL_GetAudioDeviceFormat(d[i], &s, &frames);
        printf("%d: '%s' (%d canales, %d Hz)\n", i, SDL_GetAudioDeviceName(d[i]), s.channels, s.freq);
    }
    SDL_free(d); SDL_Quit(); return 0;
}
