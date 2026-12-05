# Bioacoustics prompts

Each case is sent as a system prompt (below, chosen by the case's `system_id`), then the case's
images, then the case's own question from `input.jsonl` (`prompt`), which names the reply format.

## spectrogram

Track B cases with images (389 cases).

```
You are shown spectrogram(s) of sound recordings. Axes: time in seconds (x), frequency in kHz (y). Brighter = louder. A hatched band marks frequencies the original recording could not capture. Answer only in the JSON format requested.
```

## numbers_only

Track B `B1_numeric` cases, which have no image (50 cases).

```
Answer only in the JSON format requested.
```

## pilot

Katydid pilot (200 cases).

```
You are shown spectrogram(s) of katydid (Orthoptera: Tettigoniidae) acoustic signals recorded in Panama at 96 kHz sampling rate. Axes: time in seconds (x), frequency in kHz (y, 0-48). Brighter = louder. A red bracket above the plot marks the TARGET call; other insects may also be audible. Answer only in the JSON format requested.
```
