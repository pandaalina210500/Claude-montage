# photo_film — корпоративтік фотофильм (16:9, 4K/FHD)

Фотолардан музыка тактісіне байланған фильм жинайды: карточка, стек, галерея, split screen, хатқа zoom, логотип анимациясы.

1. Жұмыс папкасы (репозиторийден тыс): `src/<кілт>.jpg`, `src/logo.png`, `fonts/Cormorant-600|700.ttf`, `code/` ішіне осы файлдар.
2. `plan_example.py` → `plan.py`: фото реті, кадрлау, мәтін.
3. `python3 code/enh.py` (жарық/түс), `python3 code/stills.py still/a 5 12.5` (такт бойынша кадр тексеру).
4. `python3 code/music.py && bash code/master.sh`: түпнұсқа музыка (FluidSynth + MuseScore_General.sf2, MIT). Құрылымы 76 тактілік, ұзақтығы бөлек болса `music.py` мен `master.sh` уақыттарын өзгерту керек.
5. `S=2 python3 code/render.py <бастапқы кадр> <соңғы кадр> seg.mp4`: бөліктерді қатар рендерлеп, ffmpeg concat арқылы қосу. 4K: ядроға шамамен 1 с/кадр.

Клиент фотолары, атаулары және дайын `plan.py` git-ке салынбайды.
Қаріп: Google Fonts woff2 бөліктерін fontTools Merger арқылы біріктіру керек (қазақ әріптері `cyrillic-ext` ішінде).
