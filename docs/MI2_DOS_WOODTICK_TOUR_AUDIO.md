# Original MI2 DOS Woodtick Tour — Audio Analysis

**Status:** Analysis code committed but real 305.58-second upload is NOT yet processed; transition timestamps remain unverified. This is not a finished musical suite.

Original DOS AdLib/OPL capture: stereo signed 16-bit PCM at 48,000 Hz. The supplied validation reported 14,667,776 frames, duration 305.5786667 seconds, peak 25,253, zero clipped samples, and PCM SHA-256 `9fe1ac7110f67f693781ad13bf0e6349c3f129e4c62271629ab2fd63f28a8984`.

Actual recorded room order: Woodtick → Carpenter → Woodtick → Tavern (Bloody Lip Bar) → Woodtick → Wally → Woodtick → Laundromat → Woodtick → Inn.

## Analyze the WAV (PowerShell 5.1)

Use an updated checkout with the new `tools/mi2_woodtick_tour.py` script. The source input remains unchanged.

```powershell
Set-Location 'F:\Dev\SCUMMBUCKET\SOURCE\ScummBucket-Music'
python -m pip install numpy
$root = 'F:\Dev\SCUMMBUCKET'
# Supply the precise capture.wav and validation.json paths produced by the converter.
$run = Get-ChildItem "$root\FIXTURE\OUTPUT" -Directory |
    Where-Object { $_.Name -like 'MI2-Woodtick-Performance-*' } |
    Sort-Object LastWriteTime -Descending | Select-Object -First 1
if (!$run) { throw 'No performance directory found' }
$wav = Join-Path $run.FullName 'Woodtick_Original_Performance\capture.wav'
$validation = Join-Path $run.FullName 'Woodtick_Original_Performance\validation.json'
if (!(Test-Path $wav) -or !(Test-Path $validation)) { throw 'Expected converter output not found' }
$out = Join-Path $root ('FIXTURE\REPORTS\Woodtick-Tour-' + [guid]::NewGuid().ToString('N'))
python tools\mi2_woodtick_tour.py analyze $wav --output $out --validation $validation --expected-pcm-sha 9fe1ac7110f67f693781ad13bf0e6349c3f129e4c62271629ab2fd63f28a8984
```

Output: `analysis.json` (provenance and status), `candidate_peaks.csv` (up to 50 acoustic change peaks), `review_boundaries.csv` (nine **provisional**, chronologically ordered proposed transitions if enough peaks), `previews/*.wav` (short byte-preserving excerpts), optional `selection_warning.txt`.

**Important:** A large spectral change may be a chord change, sound effect, transition phrase, or a room change. The nine candidates are inferred from audio novelty; resource IDs and exact iMUSE transition points are NOT verified by the analyzer. Do not automatically publish them as factual timestamps.

## Export reviewed room sections

Listen to the preview clips and adjust `boundary_seconds` for all nine transitions. Change every `status` cell in `review_boundaries.csv` to `REVIEWED`. Then:

```powershell
$split = Join-Path $root ('FIXTURE\OUTPUT\Woodtick-Tour-Sections-' + [guid]::NewGuid().ToString('N'))
python tools\mi2_woodtick_tour.py split $wav --boundaries "$out\review_boundaries.csv" --output $split
```

Splitting preserves every PCM sample, does not alter the source, and rejects existing destinations. Ten section WAVs and a provenance manifest are produced. These are **not** a 16-section musical arrangement; validated loop points and actual transition passages must inform that subsequent editing.

## Tests

```powershell
python -m unittest discover -s tests -p test_mi2_woodtick_tour.py -v
```

The tests use synthetic tones only and check candidate detection and byte-exact PCM section conservation. They do not validate the actual MI2 music, room sounds, or iMUSE behavior. Earlier Woodtick-to-Bar runtime evidence remains separate engine-observed verification.
