// SPDX-License-Identifier: GPL-3.0-or-later
    static const bool render = Common::FSNode(Common::Path("woodtick-render.enabled")).exists();
    if (render && _game.id == GID_MONKEY2 && _currentRoom == 7 && !woodtickRendering) {
        const uint32 rate = _mixer->getOutputRate();
        if (rate != 48000 || !_imuse || _sound->_musicType != MDT_ADLIB)
            error("WTR requires DOS MI2 with AdLib and a 48000 Hz stereo mixer");

        const Common::Path pcmPath("woodtick.s16le");
        Common::DumpFile pcm;
        if (Common::FSNode(pcmPath).exists() || !pcm.open(pcmPath))
            error("WTR cannot create new PCM output");

        SDL_PauseAudio(1);
        auto mixer = static_cast<Audio::MixerImpl *>(_mixer);
        _mixer->muteSoundType(Audio::Mixer::kSFXSoundType, true);
        _mixer->muteSoundType(Audio::Mixer::kSpeechSoundType, true);
        _imuse->stopAllSounds();
        woodtickRendering = true;
        _rnd.setSeed(20261129);
        const uint themes[] = {101, 111, 103, 104, 110, 152};
        uint solo = 0;
        for (uint sound : themes) {
            const Common::Path flag(Common::String::format("woodtick-theme-%u.enabled", sound));
            if (Common::FSNode(flag).exists()) {
                solo = sound;
                break;
            }
        }
        _sound->startSound(solo ? solo : 101);
        _sound->processSound();

        const uint32 block = 128;
        int16 samples[2 * block];
        auto pump = [&]() {
            memset(samples, 0, sizeof(samples));
            mixer->mixCallback(reinterpret_cast<byte *>(samples), sizeof(samples));
            if (pcm.write(samples, sizeof(samples)) != sizeof(samples))
                error("WTR PCM write failed");
            woodtickFrame += block;
        };
        auto waitFrames = [&](uint32 frames) {
            const uint32 deadline = woodtickFrame + frames;
            while (woodtickFrame < deadline)
                pump();
        };
        auto waitLoops = [&](uint sound, uint target, uint seconds) {
            const uint32 deadline = woodtickFrame + rate * seconds;
            while (woodtickLoops[sound] < target && woodtickFrame < deadline)
                pump();
            if (woodtickLoops[sound] != target)
                error("WTR sound %u reached %u of %u loops by frame %u", sound,
                      woodtickLoops[sound], target, woodtickFrame);
        };
        auto moveMusic = [&](int from, int to) {
            int args[NUM_SCRIPT_LOCAL] = {};
            args[0] = from;
            args[1] = to;
            warning("WTR request frame=%u from=%d to=%d", woodtickFrame, from, to);
            runScript(96, 0, 0, args);
            _sound->processSound();
        };

        auto finish = [&]() {
            const uint32 ending = woodtickFrame;
            _imuse->stopAllSounds();
            waitFrames(rate / 2);
            pcm.close();
            warning("WTR complete end=%u frames=%u", ending, woodtickFrame);
            quitGame();
        };
        auto isolate = [&](uint bridge, int owner, int destination) {
            const Common::Path flag(Common::String::format("woodtick-bridge-%u.enabled", bridge));
            if (!Common::FSNode(flag).exists())
                return false;
            woodtickBridgeOwner = owner;
            woodtickSuppressedSound = destination;
            return true;
        };
        auto finishBridge = [&]() {
            const uint32 deadline = woodtickFrame + 20 * rate;
            while (!woodtickBridgeStopped && woodtickFrame < deadline)
                pump();
            if (!woodtickBridgeStopped)
                error("WTR isolated track never reached its end");
            finish();
        };

        if (solo) {
            waitLoops(solo, 1, 125);
            finish();
            return;
        }

        waitLoops(101, 1, 125);
        const int rooms[] = {15, 9, 8, 14, 12};
        const uint sounds[] = {111, 103, 104, 110, 152};
        for (uint i = 0; i < ARRAYSIZE(rooms); ++i) {
            const bool outward = isolate(2 * i + 1, 101, sounds[i]);
            moveMusic(7, rooms[i]);
            if (outward) {
                finishBridge();
                return;
            }
            waitLoops(sounds[i], 2, 125);
            if (i + 1 < ARRAYSIZE(rooms)) {
                const bool inward = isolate(2 * i + 2, sounds[i], 101);
                moveMusic(rooms[i], 7);
                if (inward) {
                    finishBridge();
                    return;
                }
                waitFrames(8 * rate);
            }
        }

        finish();
        return;
    }
