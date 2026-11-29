"""Build the optional Woodtick backend from the instrumented ScummVM SDL2 tree."""
import argparse
import concurrent.futures
import os
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory

recipe = Path(__file__).resolve().with_name("woodtick_render.inc")
sources = ['engines/scumm/scumm.cpp','engines/scumm/imuse/imuse.cpp','engines/scumm/imuse/imuse_player.cpp',
           'backends/mixer/sdl/sdl-mixer.cpp', 'backends/graphics/surfacesdl/surfacesdl-graphics.cpp']

def replace(text, before, after):
    if text.count(before) != 1:
        raise ValueError(before)
    return text.replace(before, after)

def prepare_scumm(text):
    text = replace(text, 'namespace Scumm {', '''#include "audio/mixer_intern.h"

extern "C" void SDL_PauseAudio(int);

namespace Scumm {

bool woodtickRendering = false;
int woodtickSuppressedSound = 0;
int woodtickBridgeOwner = 0;
bool woodtickBridgeStopped = false;
uint32 woodtickFrame = 0;
uint32 woodtickLoops[256] = {};
''')
    start = text.index('    static uint32 probeStart = 0;')
    end = text.index('\n\tscummLoop_handleSound();', start)
    return text[:start] + recipe.read_text(encoding="utf-8") + text[end:]

def prepare_imuse(text):
    text = replace(text, 'namespace Scumm {', 'namespace Scumm {\nextern bool woodtickRendering;\nextern uint32 woodtickFrame;\nextern int woodtickSuppressedSound;')
    text = replace(text, 'bool IMuseInternal::startSound_internal(int sound, int offset) {', '''bool IMuseInternal::startSound_internal(int sound, int offset) {
    if (woodtickRendering && woodtickSuppressedSound && sound == woodtickSuppressedSound) {
        warning("WTR isolated frame=%u sound=%d", woodtickFrame, sound);
        return false;
    }
    if (woodtickRendering && sound != 101 && sound != 103 && sound != 104 &&
        sound != 110 && sound != 111 && sound != 152) {
        warning("WTR excluded frame=%u sound=%d", woodtickFrame, sound);
        return false;
    }
''')
    return replace(text, '        if (id == 101)\n            warning("SBM release marker=', '''        if (woodtickRendering)
            warning("WTR marker frame=%u owner=%u marker=%u command=%u sound=%u", woodtickFrame, id, data, p[1], p[2]);
        if (id == 101)
            warning("SBM release marker=''')

def prepare_player(text):
    text = replace(text, 'namespace Scumm {', 'namespace Scumm {\nextern bool woodtickRendering;\nextern uint32 woodtickFrame;\nextern uint32 woodtickLoops[256];\nextern int woodtickBridgeOwner;\nextern bool woodtickBridgeStopped;')
    text = replace(text, '\t_parser->setTrack(_track_index);\n    if (sound', '\t_parser->setTrack(_track_index);\n    if (woodtickRendering)\n        warning("WTR sequence frame=%u sound=%d track=%u tick=%u", woodtickFrame, sound, _track_index, _parser->getTick());\n    if (sound')
    text = replace(text, '\tdebugC(DEBUG_IMUSE, "Stopping music %d", _id);', '''    if (woodtickRendering)
        warning("WTR stop frame=%u sound=%u track=%u", woodtickFrame, _id, _track_index);
    if (woodtickRendering && _id == woodtickBridgeOwner)
        woodtickBridgeStopped = true;
    debugC(DEBUG_IMUSE, "Stopping music %d", _id);''')
    text = replace(text, 'bool Player::jump(uint track, uint beat, uint tick) {', '''bool Player::jump(uint track, uint beat, uint tick) {
    if (woodtickRendering && _parser)
        warning("WTR jump frame=%u sound=%u from_track=%u to_track=%u source_tick=%u destination_tick=%u",
                woodtickFrame, _id, _track_index, track, _parser->getTick(), (beat - 1) * TICKS_PER_BEAT + tick);
''')
    return replace(text, '\n\tjump(track, beat, tick);\n}\n\nvoid Player::maybe_set_transpose', '''
    if (woodtickRendering) {
        warning("WTR hook frame=%u sound=%u track=%u target=%u hook=%u source_tick=%u beat=%u tick=%u",
                woodtickFrame, _id, _track_index, track, cmd, _parser->getTick(), beat, tick);
        if (_id < 256 && !cmd && !_track_index && !track &&
            _parser->getTick() > (beat - 1) * TICKS_PER_BEAT + tick)
            ++woodtickLoops[_id];
    }
    jump(track, beat, tick);
}

void Player::maybe_set_transpose''')

def prepare_mixer(text):
    text = replace(text, '#include "common/debug.h"', '#include "common/debug.h"\n#include "common/file.h"')
    return replace(text, '\tSDL_PauseAudio(0);\n#endif\n}', '''    if (!Common::FSNode(Common::Path("woodtick-render.enabled")).exists())
        SDL_PauseAudio(0);
#endif
}''')

def prepare_display(text):
    return replace(text, 'void SurfaceSdlGraphicsManager::internUpdateScreen() {', '''void SurfaceSdlGraphicsManager::internUpdateScreen() {
    static const bool render = Common::FSNode(Common::Path("woodtick-render.enabled")).exists();
    if (render)
        return;
''')

def run(args, root, compiler):
    env = dict(os.environ, PATH=f"{compiler}{os.pathsep}{os.environ['PATH']}")
    subprocess.run([str(compiler / "g++.exe"), *map(str, args)], cwd=root, env=env, check=True)

def compile_source(root, compiler, work, source, prepare):
    original = root/source
    edited = work/original.name
    edited.write_text(prepare(original.read_text(encoding='utf-8')), encoding='utf-8')
    obj = edited.with_suffix('.o')
    run(['-DHAVE_CONFIG_H','-DENABLE_SCUMM=STATIC_PLUGIN','-DWIN32','-DSDL_BACKEND','-DUSE_SDL2',
         '-DUNICODE','-D_UNICODE','-I.','-Iengines',f'-I{compiler.parent/"include/SDL2"}',
         '-std=gnu++11','-fno-operator-names','-Wno-multichar','-c',edited,'-o',obj], root, compiler)
    return obj

def build(root, compiler, output):
    if output.exists():
        raise FileExistsError(output)
    probe = root / "imuse-probe"
    platform = sorted((root / "backends/platform/sdl").rglob("*.o"))
    libraries = sorted(root.rglob("lib*.a"))
    if not platform or not libraries:
        raise ValueError("Expected the prepared instrumented ScummVM tree with compiled objects")
    prepare = (prepare_scumm, prepare_imuse, prepare_player, prepare_mixer, prepare_display)
    output.parent.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(prefix="woodtick-build-", dir=output.parent) as temporary:
        work = Path(temporary)
        with concurrent.futures.ThreadPoolExecutor() as pool:
            futures = [pool.submit(compile_source, root, compiler, work, source, patch)
                       for source, patch in zip(sources, prepare)]
            objects = [future.result() for future in futures]
        exe = work / output.name
        run(["-static-libgcc", "-static-libstdc++", *objects,
             probe / "1.o", probe / "2.o", probe / "5.o", *platform,
             root / "engines/scumm/detection.o", "-Wl,--start-group", *libraries,
             "-Wl,--end-group", f"-L{compiler.parent / 'lib'}", "-lmingw32",
             "-lSDL2main", "-lSDL2", "-lwinmm", "-lgdi32", "-lz", "-lole32",
             "-luuid", "-lwinspool", "-lsapi", "-o", exe], root, compiler)
        exe.rename(output)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("scummvm_tree", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--compiler-dir", required=True, type=Path)
    options = parser.parse_args()
    build(options.scummvm_tree.resolve(), options.compiler_dir.resolve(), options.output.resolve())
