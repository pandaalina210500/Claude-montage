# Social carousel generator

Builds an Instagram set from finished photos: 10 carousel slides (1080×1350), 5 stories (1080×1920)
in Kazakh and Russian, and 6 highlight covers. Free and local: Python, Playwright, python-pptx.

Work in a folder outside the repository that holds `photos/` (file names = the ids used in `build.py`)
and `fonts/` (Cormorant Garamond and Montserrat woff2 files from `@fontsource`; both have all Kazakh letters).

```
export BRAND="..." HANDLE="@..."
python3 build.py       # texts + layouts -> design.html
node shot.js [prefix]  # renders out/*.png, prints texts that overflow
node layers.js         # measures text, renders transparent overlays (needs layers/)
python3 pptx_out.py    # editable PPTX for Canva / PowerPoint
```

- Change the texts in `T`, the photos and crops in the `ph(...)` calls.
- Story text stays between y=250 and y=1580, clear of the Instagram buttons.
- Google Drive connector: files up to about 7 MB, and images need `disableConversionToGoogleType: true`,
  otherwise they turn into Google Docs.
