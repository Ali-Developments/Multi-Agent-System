# One voice per agent, from the reference speakers in niobures/VoiceTut-TTS.
SPEAKERS = {"client": "Omar", "pm": "Asmaa", "senior": "Abdelrahman", "qa": "Yasmin"}

PROFILES = {role: {"speaker": speaker, "num_step": 32, "guidance_scale": 2.0,
                   "model": "masterofaudio2077/voicetut-egyptian-tashkeel"}
            for role, speaker in SPEAKERS.items()}
