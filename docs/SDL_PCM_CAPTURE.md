# SDL2 mixer PCM validation on Windows

The SDL2 disk audio driver writes PCM from the application's audio output.
A local smoke test queued an original square wave through the installed SDL2
DLL and verified 1.184 seconds of stereo 48 kHz WAV at peak 4096 with zero
clipped samples. This verifies SDL2 disk capture and WAV wrapping. Synthesizer,
in-game sequencing, and hardware fidelity need separate verification.

For an SDL2 test application with known signed 16-bit little-endian output,
use a fresh directory. Set the rate and channel flags to the actual negotiated
device format. This example assumes stereo at 48 kHz.

```powershell
Set-Location 'F:\Dev\SCUMMBUCKET\SOURCE\ScummBucket-Music'
$run = Join-Path 'F:\Dev\SCUMMBUCKET\FIXTURE\OUTPUT' ("SDL-Test-" + [guid]::NewGuid())
New-Item -ItemType Directory -Path $run -ErrorAction Stop | Out-Null
$env:SDL_AUDIODRIVER = 'disk'
$env:SDL_DISKAUDIOFILE = Join-Path $run 'mixer.raw'
try {
    & $TestApplication
    if ($LASTEXITCODE -ne 0) { throw "Test application failed: $LASTEXITCODE" }
    python tools/capture_sdl_pcm.py $env:SDL_DISKAUDIOFILE (Join-Path $run 'validated') --rate 48000 --channels 2 --minimum-seconds 1
    if ($LASTEXITCODE -ne 0) { throw "PCM validation failed: $LASTEXITCODE" }
} finally {
    Remove-Item Env:SDL_AUDIODRIVER, Env:SDL_DISKAUDIOFILE
}
```

Assign the path to your test executable to `$TestApplication` before running
the commands. Use a dedicated PowerShell session for the capture. Confirm SDL
reports using its disk driver before interpreting the result. The validator
rejects partial frames, short captures, and digital silence. It reports peak,
full-scale sample fraction and entirely silent one-second intervals.
The PCM checksum identifies the recording. It does not identify the renderer
or musical resource.
