# <New video title> — Reference adaptation blueprint

- **Reference:** <link or file> · analysed <YYYY-MM-DD> · material: <full video | partial | screenshots only>
- **Status:** draft — awaiting approval | approved <date>
- **Evidence labels:** [M] measured by the analysis tool · [O] observed in frames · [I] interpretation

---

## 1. Reference analysis

- Access: <opened / what was missing and why>
- Format [M]: <duration> s · <WxH> (<aspect>) · <fps> fps · audio: <yes/no>
- Summary [O]: <what the video is, in two sentences>
- Why it works [I]: <three to five bullets>

## 2. Video structure

| Beat | Time [M] | What happens [O] | Function [I] |
|---|---|---|---|
| Hook | 0:00–0:03 | | |
| Introduction | | | |
| Main narrative | | | |
| Emotional development | | | |
| Climax | | | |
| Ending | | | |
| CTA | | | |

### Shot-by-shot breakdown

| Shot | Start–End [M] | Dur [M] | Size | Angle | Camera move | Subject / position | Action & expression | Background | On-screen text | Audio / SFX | Transition out |
|---|---|---|---|---|---|---|---|---|---|---|---|
| 1 | | | | | | | | | | | |

Cut-list corrections made from the frames: <none / list>

## 3. Editing breakdown

- Pacing [M]: <shots> shots · avg <s> s · median <s> s · <cuts/min> cuts/min · first cut at <s> s
- Rhythm [O/I]:
- Transitions [O]: <hard cuts, match cuts, whip pans, dissolves…>
- Zooms / speed ramps / split screens / motion graphics [O]:
- Captions [O]: <font style, position, timing, emphasis>
- Color grade [O]:
- Music sync [M]: <share> of cuts on audio hits vs <chance> by chance → <reading>; tempo ≈ <bpm> BPM

## 4. Visual style

- Type [O]: <2D / 3D / CGI / Pixar-inspired / realistic / cinematic / documentary / mixed>
- Palette:
- Lighting:
- Texture:
- Character design:
- Environment design:
- Animation quality:

## 5. Audio analysis

- Voice [M/O]: <voiceover / dialogue / none> · language · tone · intonation
- Transcript [M]: <available: see reference/shots.md | not available: reason>
- Music [O/I]: <genre, mood, energy curve>
- SFX [O]:
- Silences and pauses [M]:
- Loudness [M]: <LUFS>
- Lip-sync in reference [O]:

## 6. Character plan

- Decision: <existing | new | recommended — awaiting confirmation>
- Cast:

| Character | Role | Source | Bible entry |
|---|---|---|---|
| | | existing / new | characters/<slug>/character.md |

### Character Consistency Guide

<For each character: the locked description block, pasted unchanged into every prompt.>

## 7. New creative concept

- **Title:**
- **Logline:**
- **Creative concept:**
- **Target audience:**
- **Platform and aspect ratio:**
- **Total duration:**
- **Main message:**
- **Hook:**

### Mechanics map

| Reference beat | Mechanic | Why it works [I] | New video does it with |
|---|---|---|---|

### Originality check

- [ ] No dialogue, catchphrase or distinctive gag reused
- [ ] No shot copied composition-for-composition
- [ ] No reference characters, logos or music track

### Decisions I made

-

## 8. Complete script

- Ending and CTA:
- Music and sound design overview:

### Scene 1 — <name>

| Field | |
|---|---|
| Timestamp / duration | 0:00–0:0X · X.X s |
| Visual description | |
| Character(s) | |
| Action | |
| Facial expression | |
| Camera movement | |
| Dialogue | **<NAME>:** «<full line>» |
| Voiceover | «<full text>» |
| Words / fit | <n> words in <s> s → fits / adjusted |
| On-screen text | |
| Sound effects | |
| Transition | |

**Full voiceover text (continuous):**

> <entire narration, in order>

## 9. Storyboard

| Shot | Time | Composition | Size / angle / lens | Movement | Screen direction | Transition in → out | Continuity |
|---|---|---|---|---|---|---|---|

## 10. Production prompts

### Scene 1

**Image prompt:**
```
<style anchor>, <character consistency block>, <action and expression>, <shot size, angle, lens>,
<environment>, <lighting and palette>, <aspect ratio>
Negative: <…>
```

**Video animation prompt:**
```
Start frame: scene 1 image. <What moves, how, speed>. Camera: <move>. Duration: <s> s.
Keep still: <…>. End state: <…>.
```

**Lip-sync:** <speaker> · «<exact line>» · <start–end> in shot · <duration> s · mouth synced for the
whole line · expression: <…> · blinks, head movement, gestures: <…> · listeners: <reactions>
<or: no lip-sync — voiceover only, mouths closed / neutral>

### Music cue sheet

| In | Out | Cue | Energy | Hits (cuts land on) |
|---|---|---|---|---|

### SFX list

| Scene | Time | Sound |
|---|---|---|

- Loudness target: −14 LUFS integrated
- Tools: <free/local choices> · paid options needing approval: <none / which, for what>

## 11. Production handoff

| Role | Brief | Deliverable | Accept when |
|---|---|---|---|
| creative-director | | | |
| storyboard-artist | | | |
| visual-prompt-engineer | | | |
| animation-specialist | | | |
| voice-sound-director | | | |
| post-production-editor | | | |
| quality-assurance | | | |
| executive-producer | | | |

### QA checklist

- [ ] Every timestamp traceable to [M] or the user
- [ ] Every analytic claim labelled [M] / [O] / [I]
- [ ] Scene durations sum to the total
- [ ] All dialogue and voiceover written in full and fits its time
- [ ] Every speaking shot has a lip-sync block
- [ ] Character blocks identical across prompts and match the Bible
- [ ] Sound design for every scene
- [ ] Originality check passed
- [ ] No paid step without approval
