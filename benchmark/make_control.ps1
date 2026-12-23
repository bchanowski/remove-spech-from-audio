param(
    [Parameter(Mandatory = $true)][string]$Trailer,
    [string]$Output = '.benchmark/control-fixture'
)

$ErrorActionPreference = 'Stop'
$trailerPath = (Resolve-Path -LiteralPath $Trailer).Path
$fixtureDirectory = (New-Item -ItemType Directory -Path $Output).FullName
$speech = Join-Path $fixtureDirectory 'speech.wav'
$bed = Join-Path $fixtureDirectory 'bed.wav'
$voice = Join-Path $fixtureDirectory 'voice.wav'
$mix = Join-Path $fixtureDirectory 'mix.wav'

Add-Type -AssemblyName System.Speech
$synthesizer = [System.Speech.Synthesis.SpeechSynthesizer]::new()
try {
    $synthesizer.SetOutputToWaveFile($speech)
    $synthesizer.Speak('Keep the lights off until I get back. We only have one chance. Meet me at the bridge before sunrise.')
} finally {
    $synthesizer.Dispose()
}

function Invoke-FixtureFfmpeg {
    param([string[]]$Arguments)
    & ffmpeg -hide_banner -loglevel error -nostdin -n @Arguments
    if ($LASTEXITCODE -ne 0) { throw "FFmpeg failed with exit code $LASTEXITCODE" }
}

Invoke-FixtureFfmpeg @('-i', $trailerPath, '-map', '0:a:0', '-t', '22', '-ar', '48000', '-ac', '2', '-af', 'volume=0.65', '-c:a', 'pcm_f32le', $bed)
Invoke-FixtureFfmpeg @('-i', $speech, '-ar', '48000', '-ac', '2', '-af', 'volume=0.7,adelay=3000:all=1,apad', '-t', '22', '-c:a', 'pcm_f32le', $voice)
Invoke-FixtureFfmpeg @('-i', $bed, '-i', $voice, '-filter_complex', 'amix=inputs=2:duration=first:normalize=0', '-c:a', 'pcm_f32le', $mix)
