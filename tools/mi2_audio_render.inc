// SPDX-License-Identifier: GPL-3.0-or-later
    const bool monkey1Audio = _game.id == GID_MONKEY_VGA;
    const Common::Path renderJob(monkey1Audio ? "mi1-audio.render" : "mi2-audio.render");
    static const bool render = Common::FSNode(renderJob).exists();
    if (render && (_game.id == GID_MONKEY2 || monkey1Audio) && _currentRoom && !mi2AudioRendering) {
        Common::File job;
        if (!job.open(renderJob) ||
                (job.size() != 10 && job.size() != 12 && job.size() != 14))
            error("MI2 audio render job is invalid");
        const uint room = job.readUint16LE();
        const uint sound = job.readUint16LE();
        const uint soundSlots = job.readUint16LE();
        const bool explicitDriver = job.size() >= 12;
        const uint driver = explicitDriver ? job.readUint16LE() : uint(MDT_ADLIB);
        const uint32 requestedFrames = job.readUint32LE();
        const bool traceOnly = job.size() == 14;
        if (traceOnly && job.readUint16LE() != 1)
            error("MI2 audio render job trace mode is invalid");
        if (!room || _currentRoom == room) {
            if (_sound->_musicType != driver || (driver == MDT_MIDI && !_native_mt32) ||
                _mixer->getOutputRate() != 48000 || !requestedFrames)
                error("MI2 audio render could not initialize the requested driver at 48000 Hz");

            SDL_PauseAudio(1);
            if (!monkey1Audio)
                _mixer->muteSoundType(Audio::Mixer::kSFXSoundType, true);
            _mixer->muteSoundType(Audio::Mixer::kSpeechSoundType, true);
            mi2AudioRendering = true;
            _rnd.setSeed(20261129);
            if (sound) {
                _sound->stopAllSounds();
                if (explicitDriver) {
                    mi2AudioSound = sound;
                    mi2AudioTag = driver == MDT_ADLIB ? MKTAG('A', 'D', 'L', ' ') :
                                  driver == MDT_MIDI ? MKTAG('R', 'O', 'L', ' ') :
                                  MKTAG('S', 'P', 'K', ' ');
                    _res->nukeResource(rtSound, sound);
                }
                _sound->startSound(sound);
            }
            _sound->processSound();
            warning("MI2A start room=%u requested_sound=%u", uint(_currentRoom), sound);
            for (uint id = 1; id < soundSlots; ++id)
                if (_sound->isSoundRunning(id))
                    warning("MI2A active sound=%u", id);
            if (sound) {
                const byte *rendition = getResourceAddress(rtSound, sound);
                if (!rendition || !_sound->isSoundRunning(sound)) {
                    warning("MI2A start_failed sound=%u stage=%s", sound,
                            rendition ? "inactive_after_dispatch" : "missing_rendition");
                    quitGame();
                    return;
                }
                uint32 tag = READ_BE_UINT32(rendition);
                if (monkey1Audio && tag >> 16 == MKTAG('R', 'O', 0, 0) >> 16)
                    tag = MKTAG('R', 'O', 'L', ' ');
                if (monkey1Audio && tag == MKTAG('A', 'S', 'F', 'X')) {
                    warning("MI2A native_format sound=%u tag=ASFX", sound);
                    tag = MKTAG('A', 'D', 'L', ' ');
                }
                if (monkey1Audio && READ_BE_UINT16(rendition + 4) == (MKTAG('W', 'A', 0, 0) >> 16))
                    tag = MKTAG('S', 'P', 'K', ' ');
                warning("MI2A rendition sound=%u tag=%08x", sound, tag);
            }

            const Common::Path pcmPath("audio.s16le");
            Common::DumpFile pcm;
            if (!traceOnly && (Common::FSNode(pcmPath).exists() || !pcm.open(pcmPath)))
                error("MI2 audio renderer cannot create PCM output");

            auto mixer = static_cast<Audio::MixerImpl *>(_mixer);
            const uint block = 128;
            int16 samples[2 * block];
            uint32 signalEnd = 0;
            while (mi2AudioFrame < requestedFrames) {
                const uint count = MIN<uint32>(block, requestedFrames - mi2AudioFrame);
                const uint bytes = count * 2 * sizeof(int16);
                memset(samples, 0, bytes);
                mixer->mixCallback(reinterpret_cast<byte *>(samples), bytes);
                if (traceOnly) {
                    for (uint i = 0; i < count; ++i)
                        if (samples[2 * i] || samples[2 * i + 1])
                            signalEnd = mi2AudioFrame + i + 1;
                } else if (pcm.write(samples, bytes) != bytes) {
                    error("MI2 audio render PCM write failed");
                }
                mi2AudioFrame += count;
            }
            if (traceOnly)
                warning("MI2A signal_end frame_exclusive=%u block_frames=%u", signalEnd, block);
            else
                pcm.close();
            warning("MI2A complete frames=%u", mi2AudioFrame);
            quitGame();
            return;
        }
    }
