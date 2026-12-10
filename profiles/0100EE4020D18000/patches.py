# Let's Sing 2026 (0100EE4020D18000): the rewriter's patches of this game's own builds. dm/tools/patch_nso.py loads every profile's patches.py and applies those of a
# module's NSO build ID ("Registered patches"); the original bytes are asserted first.
CUTS = {
  # 0.2.0 (v131072) main: MicrophoneManagerLetsSing's constructor sets MaxMicrophones (+0x20) to 2 (main+0x4597460 mov w8, #2; str w8, [x19, #0x20]), and
  # OnRecordListChangedImpl creates FMOD microphones only up to it: with two SingStar adapters on a hub (four microphones, dm/host/hle_audin.c lists Mic1..Mic4)
  # the game opened Mic1 and Mic2 only and players 3 and 4 had no microphone (Galaxy S24 Ultra, 2026-12-01). The field is not serialized in the scene
  # (docs of the port: 03_MOD_ESTEREO_DOS_MICROS.md), so the constant is the limit: 4, as many as the player selection screen has slots.
  '1c344dd17322d4fa3e8f50063340c7d0': [
    (0x4597460, '48008052', '88008052', 'MaxMicrophones: mov w8, #2 -> mov w8, #4 (four USB microphones, players 1 to 4)'),
  ],
}

# How general each patch is and could be (dm/tools/docs_patches.py "Binding")
BINDING = [
    {'what': 'MaxMicrophones raised from 2 to 4', 'now': 'build', 'goal': 'game', 'purpose': 'microphones',
     'why': "a constant in the game's own constructor; a function-matched rule could carry it over the game's updates"},
]
