# edit_engine: scripted film edit (Python + ffmpeg)

Used for family / event films made from phone clips. A film is a Python module with a shot list
`S_`, `W`, `H`, `TOT`, `over()` (titles over cuts) and `MUS` (music cues); the scripts here do the rest.
Set `EDIT_WORK` to a work folder **outside the repository** that holds `src/`, `w/sdr/`, `w/au/`, `fonts/`, `mus/`.

| Script | What it does |
|---|---|
| `engine.py` | Shots, panels, photo prints, freeze, snap zoom onto a face, slow motion, stabiliser, warm grade, bloom / grain / snow / light leaks, titles, award plates, transitions |
| `faces.py` | Finds faces in every clip (YuNet, `mdl/face_detection_yunet_2023mar.onnx`), so 16:9 crops of vertical clips follow people and do not cut heads |
| `prep.py film…` | Slow-motion and stabiliser cache |
| `sheet.py film 0.1,0.5,0.9 [shots] [tag]` | Contact sheet of planned shots before rendering |
| `run.py film` | Renders in 4 processes, split on cuts |
| `music.py`, `sfx.py` | Own arrangements of public-domain tunes and synthesised effects: no licence risk |
| `mix.py film out.wav [LUFS]` | Original sound first, music ducked under it, loudness and peak limit |

`music.py` needs fluidsynth, the MuseScore General soundfont and Salamander piano samples (CC BY 3.0) in `pno/`.
Clips with loud speaker songs go into the film module's `SONG` list: their bass is filtered.
