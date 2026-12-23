# Milestone 1 results

## Test setup

Windows 11 x64, Python 3.13.17, PyTorch 2.16.0 CPU, ONNX Runtime 1.32.0 CPU, and Audio Separator 0.49.1. The benchmark uses the Python installation already on the machine. The approved Python 3.12 release target remains a candidate for AMD acceleration.

MDX used the default MDX settings in Audio Separator. The initial BandIt v2 Multi run used stock eight-second windows and a one-second hop with four PyTorch CPU threads. That run was stopped after 18 minutes with the 52-second trailer still processing. The full rerun used the same checkpoint and eight-second windows with a four-second hop and six CPU threads. Each job loaded the model from the local cache. Other benchmark jobs overlapped some of these exploratory runs.

## Trailer playback

Compare WAVs at the same playback volume. In *Sintel*, check the later dialogue over the score. In *Tears of Steel*, check the quieter exchange and the stronger effects. The supplied files are generated locally from the complete official trailer mixes.

| Input | Decoded duration | MDX CPU | BandIt CPU, four-second hop |
| --- | ---: | ---: | ---: |
| *Sintel* trailer | 51.93 s | 33.98 s | 231.57 s |
| *Tears of Steel* teaser | 39.88 s | 26.09 s | Excerpt below |
| Controlled mix | 22.00 s | 20.95 s | Excerpt below |
| *Big Buck Bunny* speech-free control | 33.00 s | 26.12 s | Excerpt below |

Listen to the complete *Sintel* trailer at matched playback volume using the [original](../.benchmark/sintel-mdx-2/listen/original.wav), [MDX instrumental](../.benchmark/sintel-mdx-2/listen/mdx-instrumental.wav), [BandIt minus dialogue](../.benchmark/sintel-bandit-hop4/listen/bandit-minus-dialogue.wav), and [BandIt music plus effects](../.benchmark/sintel-bandit-hop4/listen/bandit-music-effects.wav). FFmpeg measured integrated loudness from −23.00 to −22.88 LUFS, and the WAVs have matching stereo duration within 1 ms.

## Independent speech check

Whisper.cpp 1.8.2 with `base.en-q5_1` transcribed the originals and the level-matched outputs locally. The original *Sintel* yielded four lines of dialogue, and the original *Tears of Steel* yielded several recognizable lines. The full MDX exports and both full BandIt *Sintel* exports yielded music labels and no matching dialogue. This check can miss quiet words or invent words and should be weighed alongside listening.

The check used 16 kHz mono PCM copies, CPU mode, English, and no decoding-temperature fallback. Compare recognized phrases against the same section of the original.

## Single-window check

On the 38–46 second excerpt from *Sintel*, one unblended BandIt forward pass took 53.81 seconds with one CPU thread. MDX took 16.18 seconds. On the first eight seconds of *Tears of Steel*, BandIt took 35.73 seconds with two CPU threads, and MDX took 17.68 seconds. The recognizer recovered dialogue from both originals and returned no matching words in the three outputs for either trailer. The single-window runs use the published BandIt checkpoint with one full eight-second model window.

Listen locally to the [original](../.benchmark/sintel-single-window/listen/original.wav), [MDX instrumental](../.benchmark/sintel-single-window/listen/mdx-instrumental.wav), [BandIt minus dialogue](../.benchmark/sintel-single-window/listen/bandit-minus-dialogue.wav), and [BandIt music plus effects](../.benchmark/sintel-single-window/listen/bandit-music-effects.wav).

For *Tears of Steel*, listen to the [original](../.benchmark/tears-single-window/listen/original.wav), [MDX instrumental](../.benchmark/tears-single-window/listen/mdx-instrumental.wav), [BandIt minus dialogue](../.benchmark/tears-single-window/listen/bandit-minus-dialogue.wav), and [BandIt music plus effects](../.benchmark/tears-single-window/listen/bandit-music-effects.wav).

## Controlled mix

The 22-second fixture mixes 22 seconds from the speech-free *Big Buck Bunny* trailer with Microsoft Zira reading three sentences starting at 3 seconds. Least-squares estimates use the known, aligned background and speech waveforms during voice-active samples. The unmatched signal includes artifacts and any speech or background changes that the two reference gains cannot explain.

| Output | Background gain | Matching speech gain | Unmatched signal relative to background |
| --- | ---: | ---: | ---: |
| Original mix | 0.00 dB | 0.00 dB | Below −100 dB |
| MDX instrumental | −1.53 dB | −30.17 dB | −17.35 dB |

Both models also ran on the same eight-second window of the fixture, beginning where the voice enters.

| Output | Background gain | Matching speech gain | Unmatched signal relative to background |
| --- | ---: | ---: | ---: |
| MDX instrumental | −3.49 dB | −32.04 dB | −18.48 dB |
| BandIt music plus effects | −0.24 dB | −24.49 dB | −15.02 dB |
| BandIt minus dialogue | −0.25 dB | −24.67 dB | −15.01 dB |

MDX had about 7.4 dB more matching-speech suppression on this fixture. BandIt kept the matching background within 0.25 dB of the reference. The playback copies compensate for overall loudness.

## Singing and speech-free checks

On the 27–35 second excerpt from *I Move On*, the recognizer recovered sung words from the original and both BandIt outputs. It returned a music label for the MDX instrumental. Listen to the [original](../.benchmark/song-single-window/listen/original.wav), [MDX instrumental](../.benchmark/song-single-window/listen/mdx-instrumental.wav), and [BandIt minus dialogue](../.benchmark/song-single-window/listen/bandit-minus-dialogue.wav).

On the 4–12 second speech-free *Big Buck Bunny* excerpt, MDX changed the matching background level by −0.80 dB. Both BandIt variants were within 0.01 dB of the original level. The remaining waveform difference after fitting the background level was −33.72 dB for MDX, −50.70 dB for BandIt music plus effects, and −96.65 dB for BandIt minus dialogue, relative to the original. This measures a single speech-free excerpt at raw output level.

## Recommendation

Start with MDX as the CPU candidate for dialogue-heavy trailers with instrumental scores. BandIt minus dialogue is the candidate for retaining singing and preserving more of the original mix. Its CPU time makes AMD acceleration the next performance question if listening favors that result. The owner's listening review determines whether either output meets the quality bar before UI work.
