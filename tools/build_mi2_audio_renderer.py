"""Build the optional MI2 DOS audio backend from the instrumented ScummVM SDL2 tree."""
import argparse
import concurrent.futures
import os
import re
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory

recipe = Path(__file__).resolve().with_name("mi2_audio_render.inc")
sources = ['engines/scumm/scumm.cpp','engines/scumm/imuse/imuse_player.cpp',
           'backends/mixer/sdl/sdl-mixer.cpp', 'backends/graphics/surfacesdl/surfacesdl-graphics.cpp']

def replace(text, before, after):
    if text.count(before) != 1:
        raise ValueError(before)
    return text.replace(before, after)

def prepare_scumm(text):
    text = replace(text, 'namespace Scumm {', '''#include "audio/mixer_intern.h"

extern "C" void SDL_PauseAudio(int);

namespace Scumm {

bool mi2AudioRendering = false;
uint32 mi2AudioFrame = 0;
uint32 mi2AudioTag = 0;
uint mi2AudioSound = 0;
''')
    start = text.index('    static uint32 probeStart = 0;')
    end = text.index('\n\tscummLoop_handleSound();', start)
    return text[:start] + recipe.read_text(encoding="utf-8") + text[end:]

def prepare_player(text):
    text = replace(text, 'namespace Scumm {',
                   'namespace Scumm {\nextern bool mi2AudioRendering;\nextern uint32 mi2AudioFrame;\nextern uint mi2AudioSound;')
    text = replace(text, 'bool Player::jump(uint track, uint beat, uint tick) {', """bool Player::jump(uint track, uint beat, uint tick) {
    if (mi2AudioRendering && _parser)
        warning("MI2A jump frame=%u sound=%u from_track=%u to_track=%u source_tick=%u destination_tick=%u",
                mi2AudioFrame, _id, _track_index, track, _parser->getTick(), (beat - 1) * TICKS_PER_BEAT + tick);
""")
    text = replace(text, """if (start_seq_sound(sound) != 0) {
		_active = false;""", """if (start_seq_sound(sound) != 0) {
        if (mi2AudioRendering && uint(sound) == mi2AudioSound)
            warning("MI2A start_rejected sound=%d stage=parser_start", sound);
		_active = false;""")
    return replace(text, """void Player::metaEvent(byte type, const byte *msg, uint16 len) {
	if (type == 0x2F)
		clear();
}""", """void Player::metaEvent(byte type, const byte *msg, uint16 len) {
    if (type == 0x2F) {
        if (mi2AudioRendering && !_scanning)
            warning("MI2A stop frame=%u sound=%u reason=end_of_track", mi2AudioFrame, _id);
        clear();
    }
}""")


def prepare_imuse(text):
    text = replace(text, 'namespace Scumm {',
                   'namespace Scumm {\nextern bool mi2AudioRendering;\nextern uint mi2AudioSound;')
    first = text.index("bool IMuseInternal::startSound_internal(")
    last = text.index("\n}", first)
    method = text[first:last]
    opening = "bool IMuseInternal::startSound_internal(int sound, int offset) {"
    method = replace(method, opening, opening + """
    const bool reportStart = mi2AudioRendering && uint(sound) == mi2AudioSound;
    const auto rejectStart = [reportStart, sound](const char *stage) {
        if (reportStart)
            warning("MI2A start_rejected sound=%d stage=%s", sound, stage);
        return false;
    };
""")
    for before, stage in (
        ("getSoundStatus_internal(trigger->sound, true))\n\t\t\treturn false;", "pending_trigger"),
        ('find sound %d", sound);\n\t\treturn false;', "resource_lookup"),
        ("if (!driver)\n\t\treturn false;", "driver_selection"),
        ("if (!player)\n\t\treturn false;", "player_allocation"),
    ):
        method = replace(method, before, before.replace("return false;", f'return rejectStart("{stage}");'))
    return text[:first] + method + text[last:]


def prepare_sound(text):
    text = replace(text, 'namespace Scumm {',
                   'namespace Scumm {\nextern uint32 mi2AudioTag;\nextern uint mi2AudioSound;')
    text = replace(text, """	_fileHandle->readUint32LE();
	max_total_size = _fileHandle->readUint32BE() - 8;""", """	const uint32 outerTag = _fileHandle->readUint32BE();
	const uint32 outerSize = _fileHandle->readUint32BE();
	max_total_size = outerSize - 8;""")
    text = replace(text, """case MKTAG('S','O','U',' '):
		best_pri = -1;""", """case MKTAG('S','O','U',' '):
        if (idx == mi2AudioSound && mi2AudioTag == MKTAG('A', 'D', 'L', ' ') &&
                outerTag == MKTAG('S', 'O', 'U', 'N') && !total_size && outerSize >= 24) {
            const int64 childStart = _fileHandle->pos();
            const int64 available = _fileHandle->size() - childStart;
            const uint32 childSize = max_total_size - 8;
            if (available >= childSize) {
                const uint32 childTag = _fileHandle->readUint32BE();
                const uint32 childPayload = _fileHandle->readUint32BE();
                _fileHandle->seek(childStart, SEEK_SET);
                if (childTag == mi2AudioTag && childPayload == childSize - 8) {
                    total_size = childSize;
                    warning("MI2A wrapper_recovered sound=%u", uint(idx));
                }
            }
        }
		best_pri = -1;""")
    return replace(text, '\t\t\tif (pri > best_pri) {', """\t\t\tif (mi2AudioTag && idx == mi2AudioSound)
                pri = tag == mi2AudioTag ? 100 : -1;
            if (pri > best_pri) {""")


def prepare_mixer(text):
    text = replace(text, '#include "common/debug.h"', '#include "common/debug.h"\n#include "common/file.h"')
    return replace(text, '\tSDL_PauseAudio(0);\n#endif\n}', '''    if (!Common::FSNode(Common::Path("mi2-audio.render")).exists())
        SDL_PauseAudio(0);
#endif
}''')

def prepare_display(text):
    return replace(text, 'void SurfaceSdlGraphicsManager::internUpdateScreen() {', '''void SurfaceSdlGraphicsManager::internUpdateScreen() {
    static const bool render = Common::FSNode(Common::Path("mi2-audio.render")).exists() ||
        Common::FSNode(Common::Path("mi1-audio.render")).exists();
    if (render)
        return;
''')

def run(args, root, compiler):
    env = dict(os.environ, PATH=f"{compiler}{os.pathsep}{os.environ['PATH']}")
    subprocess.run([str(compiler / "g++.exe"), *map(str, args)], cwd=root, env=env, check=True)

def enable_mt32(text):
    marker = '#ifdef USE_MT32EMU'
    index = text.index(marker)
    return text[:index] + '#define USE_MT32EMU 1\n' + text[index:]


def compile_source(root, compiler, work, source, prepare):
    original = root/source
    edited = original
    if prepare is not None:
        edited = work / original.name
        edited.write_text(prepare(original.read_text(encoding="utf-8")), encoding="utf-8")
    obj = work / (source.replace("/", "_") + ".o")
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
    jobs = list(zip(sources, (prepare_scumm, prepare_player, prepare_mixer, prepare_display)))
    jobs.extend([("engines/scumm/sound.cpp", prepare_sound),
                 ("engines/scumm/imuse/imuse.cpp", prepare_imuse)])
    munt = "audio/softsynth/mt32"
    module = (root / munt / "module.mk").read_text(encoding="utf-8")
    jobs.extend((f"{munt}/{stem}.cpp", None) for stem in re.findall(r"^\s+([\w/]+)\.o", module, re.M))
    jobs.extend((source, enable_mt32) for source in ("base/plugins.cpp", "audio/softsynth/mt32.cpp"))
    output.parent.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(prefix="mi2-audio-build-", dir=output.parent) as temporary:
        work = Path(temporary)
        with concurrent.futures.ThreadPoolExecutor(max_workers=4) as pool:
            futures = [pool.submit(compile_source, root, compiler, work, source, patch)
                       for source, patch in jobs]
            objects = [future.result() for future in futures]
        exe = work / output.name
        run(["-static-libgcc", "-static-libstdc++", *objects,
             probe / "1.o", probe / "5.o", *platform,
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
