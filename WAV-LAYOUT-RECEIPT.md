# Same PCM sample bytes, different declared loudspeaker positions

A multichannel WAV's exact interleaved samples and channel count are not enough to determine speaker routing. WAVE_FORMAT_EXTENSIBLE separately declares a speaker bitmask. [Microsoft's format description](https://learn.microsoft.com/en-us/windows-hardware/drivers/ddi/ksmedia/ns-ksmedia-waveformatextensible) describes the mask and ordering. A delivery intended for rear surround can have the same six sample streams but a different declared side-surround layout.

In a native FFmpeg 7.1.6 experiment, three sample rates (16, 48, and 96 kHz) each encode six independent synthetic numerical diagnostic pulse channels into three explicit layouts: `5.1` (mask 63), `5.1(side)` (1551) and `hexagonal` (311). All nine actual FFmpeg outputs decode to the identical original ordered PCM bytes per rate. FFprobe reports the declared layouts separately. Only three outputs match the independently approved 5.1 mask. This is testing stored declarations, not claiming how every player routes a signal, that a specific device has those speakers, or that all remuxing produces equivalent decoded audio. No recorded music or voice is used.

```sh
python -B wav_layout_replay.py
python -S -B wav_layout_receipt.py approved.wav received.wav --require-approved-sha256 HEX
python -S -B -m unittest test_wav_layout_receipt
```

The dependency-free receipt verifies bounded trusted local RIFF WAVE_FORMAT_EXTENSIBLE files with exactly declared 16-bit integer PCM, a nonzero recognized speaker mask with one position per channel, and full aligned data payload. It distinguishes sample bytes, sample rate/count/channel shape, and stored mask. Exit 0 means all checked properties match, 1 detected difference, 2 unavailable/unsupported evidence. A missing or zero speaker mask is unavailable, not a guess based on channel count. Source approval digest must come from independently retained bytes. The receipt does not compare audio loudness, speaker calibration, player routing, other chunks or arbitrary container validity. No input is changed. [Native observations](wav-layout-observed.json).
