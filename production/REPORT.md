# RIZYQ SAUDA DISTRIBUTION — Episode 01 «Берекелі дастархан»
## Final production report — revision 2 (no mouth animation)

This report describes what was actually produced in this session, how it was made, and where it still falls short of the brief. Everything listed under "Deliverables" exists as a file in this folder.

---

## 1. Deliverables

| # | Brief item | File(s) |
|---|---|---|
| 1 | Final animated film (9:16, 1080×1920, 30 fps, H.264/AAC, burned-in Kazakh subtitles) | `final/RIZYQ_SAUDA_Ep01_Berekeli_Dastarkhan_9x16_1080p.mp4` |
| 1b | Same film without burned-in subtitles (for platforms that use the SRT) | `final/RIZYQ_SAUDA_Ep01_Berekeli_Dastarkhan_9x16_1080p_textless.mp4` |
| 2 | Separate voice track per character (full-length, time-aligned to the film, 48 kHz) | `audio/stems/voice_daughter_in_law.flac`, `voice_mother_in_law.flac`, `voice_husband.flac`, `voice_grandfather.flac`, `voice_son.flac` |
| 3 | Narrator audio | `audio/stems/voice_narrator.flac` |
| — | Each line as an individual clean file + word timings | `audio/voice_lines/*.flac`, `audio/voice_lines/timing.json` |
| — | Original TTS takes as generated | `audio/voice_takes/` (see §5.5 about three of them) |
| 4 | Background music (original score) | `audio/stems/music_score_full.flac` (un-ducked), `music_score_as_mixed.flac` (ducked, as heard in the film) |
| 5 | Sound effects | `audio/stems/sfx_foley.flac`, `sfx_ambience.flac`, `sfx_as_mixed.flac` |
| — | Final stereo mix | `audio/stems/final_mix_-14LUFS.flac` |
| 6 | Kazakh SRT subtitles | `subtitles/berekeli_dastarkhan_kk.srt` (+ styled `berekeli_dastarkhan_kk.ass`) |
| 7 | Editing project | `project/edl.json`, `project/EDL.md` (shot-by-shot edit decision list) and `project/scripts/` (every script used to build the film — re-running them rebuilds it from the 11 source clips) |
| 8 | Production report | this file |
| — | QC material | `qc/storyboard.jpg`, `qc/contact_sheet_final.jpg`, `qc/still_mouths_check.jpg` (mouth close-ups through the two shots where the source moved the mouth) |
| — | Script as voiced | `script/lines.json` (subtitle text and the exact TTS input for each of the 19 lines) |

---

## 2. Asset audit (Phase 1)

### What was received
Eleven AI-generated video clips (no product photographs, no character reference sheet and no original logo file were attached):

| ID | File | Length | Size | Content |
|---|---|---|---|---|
| A | 18484f76-YkCmv.mp4 | 6.0 s | 384×736 | Daughter-in-law daydreaming of samsa (thought bubble) |
| B | f70b6976-EKkyG.mp4 | 6.0 s | 384×736 | She presents the AL-BADR dough tray and AL-BADR minced-meat pack |
| C | 25449145-hB4L9.mp4 | 7.0 s | 384×736 | She mixes the mince by hand; AL-BADR packs on the counter |
| D | 5d579f52-8cF7D.mp4 | 8.0 s | 384×736 | Three sub-shots: folding samsa; dough-sheet close-up; filling with a spoon |
| E | db5e4acc-TpG5Y.mp4 | 6.0 s | 384×736 | Tray of samsa into the oven |
| F | afa15a2c-2XnIG.mp4 | 8.0 s | 384×736 | Baked tray; mother-in-law enters, smells the samsa, smiles |
| G | 865fba2d-ptL4v.mp4 | 8.0 s | 384×736 | Gherkins and cherry jam served (label rendered by the generator as "HAVI") |
| H | c029a913-TGgnM.mp4 | 7.0 s | 416×736 | VIT-VIT compote poured into a pitcher |
| I | 917e91db-yVqCB.mp4 | 8.0 s | 416×736 | ELEGANT Kenya tea: box, teapot, brewing, pouring |
| J | 1d7e8449-pYUs4.mp4 | 8.0 s | 416×736 | The whole family at the table |
| K | ebe45c40-sEpSh.mp4 | 8.0 s | 416×736 | Family, then camera pulls back to the RIZYQ SAUDA logo card and slogan |

All clips are 24 fps. Their soundtracks were analysed and turned out to be generic AI music beds with inconsistent keys, so all native audio was discarded and the soundtrack was rebuilt from scratch.

### Problems found in the source material
- **Low resolution** (384–416 × 736). All 11 clips were upscaled ×4 with Real-ESRGAN (animevideo-v3 model, run locally) before any framing, so the 1080×1920 output is not a plain resize.
- **Mis-spelled NAVI labels.** The generator wrote "HAVI" on both NAVI jars in clip G. Repaired frame by frame (see §4).
- **Garbled text.** The AL-BADR dough label in D's second sub-shot reads "Ali-Bapo / Сит1" and the corner watermark in J reads "SAUOA". Both were framed out.
- **Products differ from the brief in places** (cannot be fixed without new generation): VIT-VIT is shown as a glass jar of cherry compote rather than a bottle; the ELEGANT box is dark green with a savanna/sunset illustration, not orange-and-gold with a giraffe; the AL-BADR packs are labelled in Cyrillic ("Аль-Бадр").
- **Mouths.** No clip contains real speech animation. Mouths are either closed smiles or fixed open grins, sometimes changing randomly. How mouths are handled in the final film is described in §6.
- **Continuity.** In every gherkin/jam/compote/tea clip (G, H, I) the mother-in-law is already sitting next to the daughter-in-law. That forced a change in scene order (§3).

---

## 3. Storyboard and editing decisions (Phases 2 and 6)

### Clips and portions selected / rejected
All eleven clips contributed at least one shot; weak portions were rejected. The full list with timecodes is in `project/EDL.md`.

| Clip | Used | Rejected and why |
|---|---|---|
| A | 0.55–5.75 s (opening, after the hook) | First 0.55 s and last 0.25 s (start/end of generation, no action) |
| B | 0–4.0 s (she presents AL-BADR), 4.75–6.0 s (product insert) | 4.0–4.75 s (push-in transition, not needed) |
| C | 0–4.15 s | 4.15–7.0 s: hands-only push-in that repeats the action and cuts the labels in half |
| D | 0–2.2 s (folding samsa), 2.9–4.3 s (dough close-up, reframed low) | 2.2–2.9 s around the internal cut; 4.3–8.0 s: rest of the garbled-label sub-shot and a third sub-shot that repeats the filling action |
| E | 0.3–2.1 s, 3.7–5.0 s | 2.1–3.7 s (camera drift with the character half out of frame); 5.0–6.0 s (oven interior, nothing new) |
| F | Used five times with different framing: hook close-up of the hot tray, mother-in-law sniffing, daughter-in-law answering, tray close-up, mother-in-law close-up | 0–2.45 s: the mother-in-law's approach. Her mouth is a moving open grin there, which cannot carry clean lip-sync, and the sniff that follows tells the same story beat |
| G | 0–6.45 s (gherkins, jam), and 1.35–2.95 s reframed on the mother-in-law for her tea invitation | 6.45–8.0 s: a wide shot of the already-set table, which would break the step-by-step serving sequence |
| H | 0–3.35, 3.5–5.15, 5.3–7.0 s | Two short gaps at internal cuts |
| I | all 0–8.0 s | — |
| J | 0.4–2.9 s (grandfather), 3.95–5.05 s (son), 5.4–7.4 s (family) | 2.9–3.95 s (a reaching movement across the table; the son's close-up was the stronger choice), 7.4–8.0 s; the corner with the garbled watermark is always framed out |
| K | 0–1.1 s (husband), 1.2–8.0 s (pull-back to logo, last frame held) | — |

### Structural edits relative to the written script
1. **Mother-in-law's entrance (Scene 7) moved earlier.** It now plays at 21–34 s, right after the samsa come out of the oven, instead of after the tea (49–58 s in the script). Reason: in all the gherkin, jam, compote and tea footage she is already sitting beside her daughter-in-law. Playing her "entrance" afterwards would have been an obvious continuity error. The dialogue text is unchanged.
2. **"Қане, бәріміз бірге шай ішіп, әңгімелесейік!" (mother-in-law)** moved from the middle of the family scene to the moment just before it (64.25 s). The line works as the invitation that brings everyone to the table. It also plays on a clear close-up of her, whereas in the family footage her face is too small and turned away.
3. **Scene 4 jam line** ("Шайға NAVI-дің шиеден жасалған вареньесі де дайын!") is delivered off-screen over the jam close-ups (only her hands are visible).
4. **Opening hook.** The film starts on a close-up of the steaming baked tray (from F), with the narrator starting at 0.15 s, then cuts to the daughter-in-law in the kitchen.

### Editing techniques applied
- Reframing every shot inside the 4× upscaled frame: close-ups on faces for dialogue, macro framing on food and labels, slow Ken-Burns moves (eased) instead of static frames.
- J-cuts and L-cuts: the mother-in-law's first line starts over the oven shot before we see her; narration lines overlap shot changes.
- Clean cuts throughout, plus three soft dissolves (into the opening, into the family scene, into the logo finale). No flashy transitions.
- Slow motion on short source moments (0.35–0.8×) via optical-flow frame interpolation, so that 6–8 s clips can carry 80+ seconds of speech without visible stutter.
- One consistent warm grade on all shots: gentle S-curve, warm balance, soft vignette.

### Final duration: 90.6 s
The brief targets 75–85 s. The script's 19 lines take about 83 s of speech even with natural, tight pacing (narrator lines run at 1.06×, and pauses inside dialogue lines were trimmed). Then the logo needs at least 3 s and the opening needs breathing room. Cutting further would have meant dropping or rushing script lines. The brief forbids omitting product names, so the film runs 5.6 s over the target. The RIZYQ SAUDA logo is on screen from 85.4 s to 90.6 s (5.2 s).

---

## 4. Animation repair (Phase 5)

- **NAVI label repair (clip G).** A detector finds the white "H" on the blue badge of each jar in each frame (with temporal propagation where the label is partly hidden). A diagonal is drawn to turn it into "N", the "Y" is redrawn as "V" at 4× supersampling, and the stems are restored. Checked visually on frames across the whole clip: every visible label reads **NAVI**. Where the label is cut off at the frame edge (G 3.9–4.4 s) the shot is reframed so that no partial label shows. Scripts: `project/scripts/label_fix/`.
- **Mouth freeze for "open grin" shots.** In the mother-in-law close-up (F) and the husband shot (K) the source animation moves the mouth randomly. The mouth area from a stable reference frame is tracked and transplanted into every frame, which removes the random motion before lip-sync is drawn on top. A residual ghost of the source's widening smile in the husband shot (73.8–74.7 s) was removed by widening the transplant mask. Checked on the final render.
- **Garbled text** (D label, J watermark) handled by reframing (§2).

Not repairable without new generation (listed honestly in §8): product packaging differences, characters' slight drift between independently generated clips.

---

## 5. Kazakh voice production (Phase 3)

### 5.1 Tools evaluated
| Service | Status in this session |
|---|---|
| **ElevenLabs (eleven_v3)** | **Used.** Connected to this session. Kazakh supported (Kazakh text generated directly; the ElevenLabs transcriber identified the audio as Kazakh, language code `kk`). |
| OpenAI TTS, Azure AI Speech, Google Cloud TTS, Yandex SpeechKit, CapCut TTS | Not available here: no connector or credentials in this environment, so none could be tested. They were therefore **not evaluated by ear**. |
| Gemini TTS via fal.ai | Blocked: the fal.ai key was not permitted for this, and the credential request was declined. |

### 5.2 Casting (ElevenLabs voice library)
| Role | Voice | Direction |
|---|---|---|
| Narrator | "Soldani" | Warm, professional female commercial voice |
| Daughter-in-law | "Azhar — Calm & Friendly" | Young, gentle, cheerful |
| Mother-in-law | "Guldana" (community voice) | Mature, affectionate |
| Grandfather | "Adi — Professional Kazakh Story Teller" | Mature, friendly male |
| Husband | "Ерсұлтан" | Natural adult male |
| Son | "Jasmine — Sweet & Professional", with a childlike-voice direction tag | Lively, childlike |

### 5.3 Brand-name pronunciation
In the TTS input the brands were written in Kazakh Cyrillic so the model pronounces them as Kazakh speakers would: Ал-Бадр, Нави, Вит-Вит, Элегант, Ризық Сауда. The subtitles keep the official Latin spellings (AL-BADR, NAVI, VIT-VIT, ELEGANT, RIZYQ SAUDA). The exact text sent for each line is in `script/lines.json` (`tts` field).

### 5.4 Processing
- Takes that came back truncated were regenerated.
- Each line was trimmed at the silence edges and high-passed.
- Inside dialogue lines, pauses longer than 0.5 s were tightened to about 0.4 s.
- Narrator lines were sped up to 1.06× (pitch preserved).
- Lines were placed on the timeline at the times in `project/edl.json` (`line_starts`).

### 5.5 Pronunciation check — limitation
I cannot listen to audio. The automatic check was an ElevenLabs Scribe transcription. It returned the input text word for word, including the `[happy]` emotion tag, which shows it aligned to the known text rather than transcribing independently. **It is not a valid pronunciation test.** The voice tracks need a native Kazakh speaker to listen before release. The lines most worth checking are the brand names and «мұрын жарады».

Three original TTS files (lines M01, D06, N06) were deleted by mistake during the session. The same audio, decoded from those takes, is in `audio/voice_takes/*_decoded.flac`. The film itself is unaffected.

---

## 6. Mouths and lip-sync (Phase 4) — revision 2: no mouth animation

**Client decision (revision 2):** after reviewing the first version, the client asked that the characters' mouths not be animated («Ауыздарын жыбырлатпай-ақ қойшы»). The final film therefore has **no mouth animation at all**. Every mouth stays exactly as the source clip draws it. The dialogue plays as voice over the characters' reactions, and the burned-in subtitles carry the lines.

How it was done (`NO_LIPSYNC=1` in `project/scripts/edit/render_tl.py`):

| Shots | Source mouth | What the film shows |
|---|---|---|
| 03, 04, 09, 10, 14, 19, 22, 25, 26, 28 | Closed or smiling and still | Original frames, untouched |
| 13 (mother-in-law close-up), 27 (husband) | The source animation itself opens and closes the mouth at random | Mouth held still. A single reference frame's mouth is tracked and placed over every frame, so these two faces don't appear to talk out of sync with the audio. Checked frame by frame: still, with no ghosting or flicker (`qc/still_mouths_check.jpg`). |

No character's mouth moves anywhere in the film, which is what the client asked for.

### Revision 1, for reference
Revision 1 (commit `5fc8a42` on this branch) had audio-driven, painted 2D lip-sync on all 12 on-screen dialogue shots. Dedicated lip-sync services were not available in this session:
- Sync Labs, Kling, HeyGen and VEED on fal.ai were blocked because the key was not authorised.
- The ElevenLabs connector had no way to upload the local clips.
- Hedra and Runway were not connected.
- Wav2Lip, run locally, broke the painterly style.

That version's per-shot QC sheets are in the same commit (`qc/lipsync/`). Its renderer code is still available (run without `NO_LIPSYNC`) if the client changes their mind.

---

## 7. Sound design and subtitles (Phases 7–8)

### Music
Original score composed procedurally for this film (no third-party music, so no licensing issue):
- 6/8 at 66 bpm, D-major pentatonic.
- Plucked dombra-like strings, a soft sybyzgy-like flute, a strings pad and a light frame drum.
- A bell accent on the logo.

### Foley and ambience
Synthesised and placed on the actions in the edit:
- packaging crinkle, mince squish, dough pats;
- oven door, hum and steam;
- jar lid pops, fork and spoon clinks, gherkin drop, jam drip;
- compote pour, tea-box rustle, kettle pour into the teapot, teapot lid, tea pouring into cups;
- family table clinks and a soft whoosh into the logo;
- an evening kitchen ambience bed underneath.

### Mix
- Dialogue on top.
- Music ducks automatically under speech (about −10 dB under voice).
- Final loudness −14 LUFS integrated, true peak −1.5 dBFS, so no clipping.

### Subtitles
- 33 Kazakh subtitle events with the exact script text and official brand spellings, timed to the word timings of the audio.
- Burned in using Inter SemiBold, cream text with a dark outline, placed low in the frame, clear of faces and products.
- Over the logo card the subtitles move to the top, so they don't cover the logo or the card's own slogan.
- Exported separately as SRT.

---

## 8. Final QC (Phase 9) against the brief's checklist

| # | Check | Result |
|---|---|---|
| 1 | Strong opening hook | Yes: steaming samsa close-up and narrator from 0.15 s |
| 2 | Story understandable | Yes: cook → mother-in-law praises → products served → tea → family → logo |
| 3 | Five characters consistent | Mostly. Same designs and costumes in all clips, but faces drift slightly between independently generated clips (most visible on the mother-in-law). This could only be fixed by regenerating the footage from a fixed character sheet. |
| 4 | Product names pronounced correctly | **Not verified by ear.** Needs a native speaker (§5.5) |
| 5 | Each product recognisable | Yes (NAVI labels repaired). VIT-VIT shown as a jar; ELEGANT box design differs from the brief (§2). |
| 6 | Each product shown being used | AL-BADR (presented, mixed, formed, baked), NAVI gherkins (fork into bowl), NAVI jam (spoon into glass bowl), VIT-VIT (poured into pitcher), ELEGANT (leaves into teapot, brewed, poured) |
| 7 | Food in serving dishes | Yes |
| 8 | Elegant table | Yes. Note: in the source footage some jars stay on the table during the serving shots. The final family shots show only serving dishes. |
| 9 | ELEGANT tea preparation shown | Yes |
| 10–12 | Lip-sync / speaking faces | Revision 2: at the client's request mouths are not animated. Dialogue plays as voice over the speaker's on-screen reaction shot, and no mouth moves out of sync (§6). |
| 13 | No clipping | True peak −1.5 dBFS |
| 14 | No awkward silence | Every gap between lines is under 0.5 s (filled by music and foley); the film ends on 1.9 s of music over the logo |
| 15 | No unnecessary shots | Weak/duplicate material removed (§3). F and G are each used for more than one shot with different framing. |
| 16 | Subtitles correct | Text taken verbatim from the script; timing checked against audio word timings |
| 17 | Original logo, undistorted | **Partly.** No original logo file was supplied. The finale uses the logo card that the clip generator rendered in clip K, shown without distortion, at its native aspect, for 5.2 s. Please replace it with the official logo file if the card differs from it. |

### Known limitations (honest summary)
1. **No mouth animation (client decision, revision 2).** Characters do not visibly articulate their lines. Each line plays over that character's reaction shot, with subtitles. Revision 1's audio-driven painted lip-sync is in the git history (commit `5fc8a42`).
2. **Kazakh pronunciation was not checked by a human ear** (§5.5).
3. **ElevenLabs free tier:** the voices were generated on a free plan. Free-plan audio does not carry a commercial licence. Before broadcast, regenerate the 19 lines on a paid plan (same voices and text from `script/lines.json`), or license them otherwise.
4. **No original logo, product photos or character sheets were supplied.** Products and logo are as rendered by the source clips, with the label repairs described above.
5. **Duration 90.6 s** vs the 75–85 s target (§3).
6. **Slow motion** (optical-flow interpolation) is used on short clips. It is smooth, but very slow passages have a slightly "floating" feel.
7. **Corner watermark in the source clips.** Most source clips have a small RIZYQ SAUDA logo in the top-right corner, drawn by the clip generator. In several shots its small "DISTRIBUTION" line is garbled. It was left in place because removing it would have meant much tighter framing on about 15 shots. Once the official logo file is available, the recommended fix is to cover that corner with the real logo as a fixed overlay. That is a small addition to `edit/render_tl.py`.
8. **Reused footage.** Some moments are reused with different framing (F twice for the two women in the kitchen; G for the gherkins and again for the mother-in-law's tea invitation). This was needed to give every speaking line a matching face.

---

## 9. Export (Phase 10) — technical verification

Measured with ffprobe / ffmpeg `ebur128` on the exported files:

| | Subtitled master | Textless |
|---|---|---|
| File | `RIZYQ_SAUDA_Ep01_Berekeli_Dastarkhan_9x16_1080p.mp4` | `…_textless.mp4` |
| Container / size | MP4 (faststart), 79.3 MB | MP4 (faststart), 77.1 MB |
| Video | H.264 High, 1080×1920, 9:16, 30 fps, yuv420p, ≈6.7 Mbit/s (CRF 21, preset slow) | same, ≈6.5 Mbit/s |
| Audio | AAC-LC stereo, 48 kHz, 256 kbit/s | same |
| Duration | 90.60 s (2,718 frames) | 90.60 s |
| Loudness | −14.0 LUFS integrated, LRA 2.7 LU, true peak −1.4 dBFS | same mix |

The whole film was reviewed after export on a 36-frame contact sheet (`qc/contact_sheet_final.jpg`) and full-resolution frame checks. The two shots with held mouths were reviewed frame by frame (`qc/still_mouths_check.jpg`).

---

## 10. How to rebuild
The film can be rebuilt from the 11 source clips with the scripts in `project/scripts/`. Run them in this order:
1. `upscale/upall_ort.py` — upscale all clips ×4 (Real-ESRGAN animevideo-v3 ONNX model).
2. `label_fix/batch_fix.py` — repair the NAVI labels.
3. `edit/render_tl.py` — render the picture from `edit/edl.py` with `NO_LIPSYNC=1` (the final, revision 2). Without that flag it renders revision 1 with the painted lip-sync from `lipsync/`.
4. Build the audio:
   - `voice/voice_layout.py` — place the voice lines;
   - `audio/music.py` and `audio/sfx.py` — make the score and effects;
   - `audio/mix.py` — mix everything.
5. `subtitles/build_subs.py` and `subtitles/build_ass.py` — build the subtitles.
6. Run ffmpeg to mux picture and audio and burn in the subtitles (§9).

The scripts use absolute working paths from the production machine. Adjust them before re-running.
