# Motion Studio — agent guide

For every coding agent (Claude Code, Codex, Gemini CLI, OpenCode, Cursor, Copilot, Aider, ...). The studio is a
plain CLI plus a browser UI, so any agent that can run shell commands and read PNGs can drive it.

The user pins notes on moments of a motion scene in the studio. You edit the scene until the motion is right, check it
with your own eyes (lint + contact sheet), and answer each note. Motion must be high detail and buttery: every move
eases to rest, nothing teleports or stops dead, playback holds 60 fps.

## Taste first

Read `MOTION.md` before writing any frame. Its YAML front matter is machine-read: lint enforces `limits`, the critic
gets `banned` and `critic`, and every scene gets the `eases` as GSAP eases `"ms.out"`, `"ms.rest"`, `"ms.land"`, ...
(use these, not power3/expo). A scene may override any key in its own `scenes/<id>/MOTION.md` (a brand's motion
language). Put the brief in `scenes/<id>/brief.md`: kind, audience, feel, the one idea; the critic judges against it.

## Scene format

This repo is the engine. Scenes and renders are the user's work and stay local: `scenes/*` and `media/` are
gitignored except `scenes/demo-hero` (starter) and `scenes/lint-fixture`. Never `git add -f` a scene, a render or a
client's screenshots; client work (ads for a private product) must never reach this public repo.

`scenes/<id>/index.html` loads `/vendor/gsap/gsap.min.js`, `/vendor/gsap/CustomEase.min.js`, `tokens.js` (served
virtually from MOTION.md), `/core/runtime.js`, then the scene script, which builds **one** GSAP timeline and calls
`MS.register(tl, { width, height, fps, kind })`. `kind` is `"web"` (plays then rests), `"film"` or `"ad"` (end-hold
and beat rules apply). Rules:

- All motion lives on that timeline (no free-running rAF loops, CSS animations or timers): the studio scrubs it,
  lint samples it, render seeks it frame by frame. Anything off the timeline will not show up or will flicker.
- Mark the elements that matter with `data-ms="name"`. Lint, curves and stage highlights use these names.
  Without any `data-ms`, every tween target is tracked under a generated name.
- Animate `x`, `y`, `scale`, `rotation`, `opacity`/`autoAlpha`, `clipPath`, SVG attributes. Not layout props.
- Fonts: wait-free (`display=block` or local), otherwise the first frames render in a fallback font.
- Add `id` to a tween (`{ id: "dot-travel" }`) when a note is likely to point at it; it shows in `ms tweens`.

## Moves (presets)

`core/moves.js` is the studio's After Effects preset library. Load it after runtime.js
(`<script src="/core/moves.js"></script>`) and place proven moves instead of re-deriving them; each returns a GSAP
timeline on the house eases, seek-safe:

```js
MS.build(() => {                       // waits for fonts: moves measure text and layout
  const tl = gsap.timeline();
  tl.add(MS.moves.wordSwap("#box", ["Inspirations", "Motion", "All You Need"], { bg: "#fff" }), 5.1)
    .add(MS.moves.cameraPush("#world", "#word", { scale: 3.6 }), 8.3)
    .add(MS.moves.cuts(".shot", [5.07, 7.2, 3.03]), 0);
  MS.register(tl, { width: 1920, height: 1080, fps: 30, kind: "ad" });
});
```

snapScale, wipeReveal, maskUp, typeOn (caret), wordSwap (box follows the word), cameraPush / cameraReset (bring a
target or a point to the frame centre), cardBurst, masonryRise, cursorTo + click, modalIn, toast, blurIn, cuts
(staccato hard cuts), drift. Helpers: `MS.split`, `MS.rand(seed)` (seeded, never Math.random), `MS.centre`.

3D and texture (from the EarnEdits study): build a stage with `MS.stage3D("#stage")` (returns its `.ms-world3d`;
children sit at the frame centre, so give each a negative margin of half its size) and `MS.laptop("#el", { w })`
(CSS laptop, returns its `.ms-screen` to fill). Then camera3D (absolute poses: x/y/z, rx/ry/rz), cardStack3D (cards
fly in from depth onto depth layers, deeper = dimmer), cardRow3D (a row to track along; turn the world on y so it
recedes), laptopReveal, pushThrough (dive into an element until it fills the frame: the next scene), glitchType
(seeded RGB-split jitter), smearSwap (text stretches into blur and returns as new text: a cut inside a smear), folderTree,
dust and warp (lightspeed streaks out of a point). `fade: false` on cardStack3D and laptopReveal keeps them on screen
from the first frame, for a cut that lands mid-move. A child set `visibility: visible` shows through a hidden parent:
switch inner layers with autoAlpha, not visibility.
A move harvested from a studied reference goes to `recipes/moves.js` (local, gitignored; load it after core/moves.js), not
left in one scene and not into this public file.

## Templates (a finished piece, new content)

A template is a finished scene whose words, pictures and colours sit in `content.json`, so the next piece reuses
the whole timeline and only the content changes:

```
node bin/ms.mjs template save <scene> <name> [--about "..."]   # copy the scene (no renders, notes or audio)
node bin/ms.mjs template list                                  # name, slot counts, where it came from
node bin/ms.mjs new <id> --template <name> [--fill my.json]    # a scene from it; --fill overrides slots key by key
node bin/ms.mjs make "<brief>" --template <name>               # a builder writes content.json from the brief, then critic + render
```

`ms make --template` skips the reference search and the scene build: the builder only rewrites `content.json` (text in
the brief's words, brand colours, images it was given) and `brief.md`, checks with `frame`/`sheet` that the words fit,
and leaves the timing alone.

`content.json` is `{ text: { slot: "..." }, images: ["..."], colors: { green: "#3ddc4a" }, music? }`, served to the
page as `content.js` (load it before runtime.js). Elements with `data-slot="name"` take `text[name]` (HTML allowed),
colours become CSS custom properties, and the script reads the rest with `MS.slot(name, fallback)` and
`MS.image(i, fallback)`. To make a scene a template: mark its lines with `data-slot`, pass in-script strings through
`MS.slot`, derive every tint from the brand variable (`color-mix(in srgb, var(--green) 30%, #000)`), then save.
Templates live in `recipes/templates/` (or `MS_TEMPLATES`): local and gitignored, like everything learned from a
reference.

## The loop

```
node bin/ms.mjs notes <scene>                 # open notes: time, point (x%,y% of the frame), text
node bin/ms.mjs frame <scene> <t>             # still at the note's moment; open the PNG to see what the user saw
node bin/ms.mjs tweens <scene>                # timeline table: which tween is active at that time
# edit scenes/<scene>/scene.js
node bin/ms.mjs lint <scene> --no-perf        # fast: curve + tween rules
node bin/ms.mjs sheet <scene>                 # stills + velocity curves + issues in one PNG; Read it
node bin/ms.mjs reply <scene> <note-id> "what changed and why" --resolve
```

The studio (`node bin/ms.mjs serve`, http://127.0.0.1:4173) reloads the scene on every save, keeps the playhead
where the user left it, re-lints, and shows your replies under their notes. For a phone on the same tailnet/LAN:
`node bin/ms.mjs serve --host 0.0.0.0`.

Retiming is a structured edit, not hand surgery: the runtime records where each tween was written (`ms tweens`
shows `#index` and `scene.js:line:col`), and `ms edit` rewrites only that call.

```
node bin/ms.mjs edit <scene> dot-sweep --dur 0.6 --ease ms.out   # by id, scene.js:12:4 or #7
node bin/ms.mjs edit <scene> "#3" --shift -0.1                     # relative positions ("<0.1", "-=0.3") stay relative
node bin/ms.mjs edit <scene> --after 2.0 --shift 0.3               # push everything from 2.0 s on
```

The user can do the same in the studio: double-click a bar for start / duration / ease / stagger.
The timeline is an editor too: drag a bar to move it, drag its edges to retime, Shift/Ctrl-click or drag a box to
select several, `,` / `.` nudge a frame (Shift: 10). Moves snap to the playhead, other bars, beats and the ends (7 px,
Alt drags free). Only the selected calls move: `POST /api/scenes/:id/edit {moves: [{tween, shift?, dur?}]}` replays
each timeline's calls in source order and rewrites relative positions (`"<"`, `"+=0.2"`, none) so followers stay put;
ripple mode (R) shifts them along instead. Ctrl+Z / Ctrl+Shift+Z undo and redo every studio edit (history in server
memory, per scene); a scene.js changed outside the studio since then refuses the undo (409), so your own edits are
never rolled back by it. Bars of preset moves (no source line) are read-only.
The eye on a layer label hides it in the preview (Alt-click solos it); studio only, nothing is written.
Drag an element on the stage to move it: the studio rewrites the `x` / `y` of the tween that places it at that
moment (`ms edit` op `{ add: { x, y } }`; a literal or `"+=n"` shifts in place, a computed value is refused). Shift
locks one axis; Ctrl+Z undoes it. In note mode a click pins a point and a drag draws a stroke saved with the note;
`ms notes` and `ms ask` describe it in words ("a loop around x 40-62%, y 30-55%" or "a line from ... to ...").

Reply in one or two sentences: what changed (ease, duration, offset, path) and the lint result. Resolve only when
the note is addressed; if you disagree or need their eye, reply without `--resolve`.

## Reading lint

| rule | means | usual fix |
|---|---|---|
| teleport | moved in one frame | give it a duration, or hide behind opacity 0 |
| hard-stop | still fast on its last frame | ease out, or a later tween overwrites it |
| jerk | velocity kinks mid-move | merge chained tweens, or make both sides of the seam reach zero speed |
| linear / linear-ease | constant speed | ease, unless a loop or marquee |
| too-fast / sluggish | eye cannot follow / drags | 200-500ms for UI-sized moves |
| layout-prop | animates left/width/… | x / y / scale / clipPath |
| all-at-once | 6+ elements start on one frame | stagger 30-60ms |
| dropped-frames | real playback misses 60 fps | blur, filters, shadows, layout in the moving layer |
| text-overshoot | type passes its rest point | ms.out / ms.outSoft, never back/elastic on text |
| bouncy | overshoot above `limits.overshoot` | only a true landing (ms.land), 1-7% of travel |
| landings | more than `maxLandings` overshooting moves | keep the one or two real contacts |
| fade-pop | fade-out on an out ease (half gone in one frame) | ms.smooth, 0.17-0.24 s |
| strobe | visible move over 25 px/frame | longer, softer start (ms.rest/ms.glide) |
| dead-time | nothing moves for over `maxIdle` mid-piece | overlap, drift, or a chosen breath |
| end-hold | film/ad: last motion to end outside `endHold` | trim or extend the hold |
| overlap | two tweens write one property of one element at once (seek depends on history: scrub, parallel render differ) | start the second when the first ends, or one tween |
| same-speed / ease-soup / off-token (info) | one tempo / too many eases / eases outside MOTION.md | vary duration by distance, stick to ms.* |

Motion that is bad on purpose (the "before" of a before/after) gets `data-ms-role="demo"`: lint lists it once and does
not judge its curves. UI pinned to a moving 3D point gets `data-ms-role="tracked"` (x/y not judged). Jerk is judged only on moves of 0.4 s or longer: a short fade peaks sharply by design. Opacity is what the viewer
sees (ancestors multiply, visibility:hidden is 0), so a move that ends as its shot fades out is a cut, not a hard stop.

Lint is a floor, not taste. A 100 can still be dull; the sheet's curves show rhythm (overlap, stagger, settle).
`scenes/lint-fixture` breaks every rule on purpose: `ms lint lint-fixture` must keep reporting 3 errors, 9 warns, 1 info.

## Critic loop (builder never judges its own work)

```
node bin/ms.mjs critic <scene> --run          # packet (sheet + full-size key frames + brief + MOTION.md + lint +
                                              # open items) -> headless critic agent -> ledger .ms/review.json
node bin/ms.mjs critic <scene>                # packet only: prompt at .ms/critic/prompt.md, for another judge
node bin/ms.mjs critic <scene> --record answer.md
node bin/ms.mjs review <scene>                # ledger: rounds, scores, open issues
```

The judge runs on MOTION.md `critic.agent` / `model` / `effort` (claude, haiku, low: cheap and fast; `--agent`, `--model` override).
SHIP is recomputed, never claimed: every axis >= `critic.ship`, no blocker, no open major from earlier rounds. Fix
what is real, push back in the brief on what is a misread (say the kind and what chrome is real UI). After
`critic.rounds` rounds without SHIP, stop polishing and show the user the ledger.

## Make (one prompt to a finished piece)

`node bin/ms.mjs make "<what to make>" [--id x] [--format 9:16] [--rounds 2] [--no-render] [--model m] [--agent a] [--critic-agent a]`: scaffold
(format guessed from the words: reel/story -> 9:16, square -> 1:1, landing -> web, else 16:9) -> refs pull ->
builder agent on MOTION.md `builder` (claude, opus, medium: the model you work with; the judge stays on haiku) (writes
brief, scene, sound cues; lints and reads its own sheet) -> critic rounds, the builder
resumed to fix each -> lint -> sound + render. Progress in `.ms/make.json`; `ms make --resume <id>` continues a stopped run (skips a finished build, redoes an
interrupted fix, then judges once more); the studio's New form runs it when a
description is given (`POST /api/make {prompt, id?, format?}`) and the card shows the stage.

## Agents

`ms make` and `ms critic --run` hand work to a headless coding agent through `core/agents.mjs`:

| agent | CLI it runs | builder | critic |
|---|---|---|---|
| `claude` (default) | `claude -p --output-format stream-json` | acceptEdits, studio CLI only | Read + ffmpeg only |
| `codex` | `codex exec --json` | `--full-auto` | `--sandbox read-only`, frames attached with `-i` |
| `gemini` | `gemini -p --output-format json` | `--approval-mode yolo` | default approvals (reads only) |
| `opencode` | `opencode run --format json` | `--auto` | frames attached with `-f` |

Choose with MOTION.md `builder.agent` / `critic.agent`, `--agent` (and `ms make --critic-agent`), or `MS_AGENT`.
MOTION.md `model`/`effort` belong to the agent named there; another agent runs on its own default unless
`--model` is given (`--model provider/model` for opencode). Keep the critic a different model from the builder.
Adding an agent is one entry in `AGENTS`: its flags and how to read its event stream into `{ text, session }`.

`ms ask <scene> "<request>" [--fresh]` hands one request to the builder agent with the open notes and critic items
attached, and resumes its session next time (`.ms/agent.json`). The studio's Agent tab runs it (POST
`/api/scenes/:id/agent {prompt, fresh?}`), runs the critic (POST `/critic`), streams progress as SSE `job` events,
stops a run (POST `/stop`) and shows the critic ledger: scores, open items (click to jump to the moment).

Without any of these, an agent in an interactive session can still do the whole loop by hand: `ms critic <scene>`
writes the packet, a fresh session judges it, `ms critic <scene> --record answer.md` files the verdict.

## 3D assets

Real 3D you can move and reuse, in Blender and live in a scene. Library `assets3d/` (local, gitignored: CC0 downloads,
generated textures, GLBs); code in `blender/` (`ms3d.py` helpers, `kits/<kit>.py` builders, `build_kit.py`).

```
node bin/ms.mjs assets                          # list: id, kind, dims, tris, GLB size
node bin/ms.mjs assets build tokyo-street [--only lantern,awning]   # Blender -> <kit>/<name>/{.blend, .glb, preview.png, meta.json}, index, sheet.png
```

Asset convention: Z up, metres, pivot centre-bottom-front, front faces -Y (glTF +Z); meta.json says the pivot per kind.
Floor modules are 4.0 m wide (ground 3.0 m, floors 2.8 m, then a roof cap). Each `.blend` marks its collection as a
Blender Asset (add `assets3d/` as an Asset Library). GLBs: one mesh per asset, Draco, WebP, lights as KHR_lights_punctual
in COMPAT units (SPEC units are 683x too bright in three.js). Textures are baked UV maps (numpy), never procedural
nodes, so the GLB matches the .blend.

Live in a scene (`scenes/asset-demo`): an importmap for `three` / `three/addons/`, then `<script type="module"
src="/core/three.mjs">` and a module scene.js:

```js
const w = await MS.three("#gl", { width: 1080, height: 1920, bloom: 0.55, fog: 0.04, sky: [[0, "#3a2030"], [1, "#05070d"]] });
await w.street(await (await fetch("street.json")).json());      // layout JSON: modules per side, items, poles
const cam = await w.asset("tokyo-street/film-camera", { at: [0.85, 2.95, 0.72], rot: -30 });
tl.to(w.cam, { x, y, z, tx, ty, tz, lens: 50, duration: 3 });   // or w.path([...]).at(u) for an arc-length dolly
w.attach(tl);                                                    // draws on every update AND every MS.seek
```

All positions are Blender coordinates (`w.v()` converts). Nothing may animate outside the timeline (no mixers, no rAF).

A city (`scenes/locate-tokyo-3d/city.json`): `w.city({ kit, base, streets: [...], items })`, each street with
`origin: [x, y]`, `rot` (deg), `count` modules, `left`/`right` lists (a module object, `null` for a gap, `"gen"` for a
seeded pick from `gen: { seed, ground[], floors[], min, max, tints[] }`), `skip` indices, `depth` (block depth: mass
boxes with lit windows behind the rooms, roof decks and seeded roof clutter), `lights: 0` (drops GLB lights: in
three's forward renderer every light costs every pixel, keep them on the hero street), and `ground: { from, to, tile,
tiles: { centreY: asset }, skip: [[a, b]] }`. A module or item takes `tint` (a cached multiplied material).
UI pinned to a projected 3D point (map pins, AR labels) gets `data-ms-role="tracked"`: lint then judges only its size
and opacity, since its position is the camera's motion.

## HyperFrames

`node bin/ms.mjs import <composition.html|dir> [--id x]` copies a HyperFrames composition into `scenes/<id>`, swaps its
GSAP CDN script for the vendored one plus `/core/runtime.js`, and writes a brief. The runtime adopts the timeline in
`window.__timelines` (the `[data-composition-id]` one) with each `.clip[data-start][data-duration]` window as sets, so
studio, lint and render work unchanged. Inline-script tweens have no source line: `ms edit` cannot rewrite them.

## New scene

`node bin/ms.mjs new <id> --format 16:9|9:16|1:1|4:5|web [--kind ad|film|web] [--title "..."]` writes a skeleton at
the MOTION.md `formats` size with a `.safe` box (`--safe-*` vars: where platform UI covers a feed video) and a
`brief.md` to fill. Lay out each format for itself; never crop 16:9 to vertical.

## References

```
node bin/ms.mjs refs "<query>" [--type ref|repo|skill]   # search memory-core's library (saved refs, starred repos, skills)
node bin/ms.mjs refs <scene> --pull "<query>"           # best matches -> .ms/refs/refs.md + images; the critic sees them
node bin/ms.mjs capture <url> [--clip 4] [--note "..."] [--scene <id>]   # still + scroll clip -> refs/<slug>/, to the library inbox
```

### Study a reference (remake loop)

```
node bin/ms.mjs study <tiktok|youtube url|file> [--slug s] [--scene <id>]  # -> refs/study/<slug>/: source.mp4, frames, sheet.png, study.json, study.md
node bin/ms.mjs compare <scene> [--study slug]                            # remake vs reference: .ms/compare.png, compare.mp4 (side by side), score
```

`study` downloads the piece (yt-dlp), finds the hard cuts and the motion-energy curve (the rhythm), grabs frames and
writes a contact sheet; fill `study.md` with a beat table (time, what happens, which move) and what makes it good.
`--scene` starts a remake in the reference's format with `ref.json` pointing at the study. `compare` needs a render
and scores 0.45 rhythm (energy correlation) + 0.4 cuts within 0.2 s + 0.15 length; look at its frame pairs, fix the
biggest gap, render, compare again. Third-party pieces and remakes stay local (`refs/` and scenes are gitignored).

`study` also measures the music under the piece (tempo, share of cuts on a beat, how far ahead of the beat the
cuts land) into study.json, and starts study.md with front matter to fill while watching: `tags`, `palette`, `type`,
`moves` (MS.moves names, new ones too, as "name: how it is done here") and `techniques` (one trick per line).

### Playbook (mix what was learned)

```
node bin/ms.mjs playbook                 # every study -> refs/PLAYBOOK.md: studies side by side, each move with where it
                                         # was seen and whether core/moves.js has it, techniques, principles, palettes
node bin/ms.mjs playbook "3d camera"     # what the studies say about some words: the start of a new concept
```

A new concept mixes the playbook, not one reference: take the structure from one study, a move or two from another,
one palette and one type system, then build it as its own piece. Moves marked "not yet" are the next ones to build
into core/moves.js. Fill the front matter of every study, or the playbook cannot use it.

Pull refs before building a new piece and look at the images: they set the bar for detail and finish, they are not
layouts to copy. Needs MC_URL + MC_TOKEN or `~/.memory-core.json`.

## Plates (local image gen)

Still plates and depth maps from a local ComfyUI (no paid API). Setup and what was tested: NOTES.md "Plates".

```
node bin/ms.mjs comfy start                    # ComfyUI on 127.0.0.1:8188 (D:\tools\ComfyUI); `comfy status` checks it
node bin/ms.mjs plates <scene> [--only name] [--force]   # scenes/<scene>/plates.json -> plates/<name>.png (+ .depth.png)
```

`plates.json` is `[{ name, prompt, w, h, seed, depth?: true, steps?: 4 }]`. Stills are cached by a hash of the inputs
(`.ms/plates-cache.json`), so an unchanged plate is not regenerated. Load a plate in a scene the same way as the Blender
shots: a canvas from `plates/<name>.png`. Video frames, when made, go to `plates/<name>/####.jpg`.
Graph: `core/comfy/flux-still.json` (FLUX.1-schnell GGUF Q4 + Depth Anything V2 Small). Fails with a clear message when
ComfyUI is down. Each plate prints its time and peak VRAM.

Detail and zoom chains (`core/comfy/flux-hires.json`, `flux-img2img.json`, `flux-fix.json`):

- `upscale: true`: generate at about 1 MP (`gen: [w, h]` to set it), RealESRGAN_x4plus (BSD-3; `MS_UPSCALER`; not
  4x-UltraSharp, which is non-commercial), lanczos to `w x h`, then a FLUX detail pass at `denoise` 0.3. About 90-105 s
  and 6.9 GB peak VRAM for 1296x2304-1440x2560 on the 4060.
- `from: "<parent>", crop: [cx, cy, zoom]`: a child plate cut from its parent (centre in 0-1, zoom = how much
  closer), upscaled and re-detailed by img2img (`denoise` 0.45 default). It registers near pixel-exact with the
  parent, so a zoom through both has no seam; `plates/<name>.json` records its rect in the parent. About 48 s.
- `fix: [{ rect: [x, y, w, h], prompt, denoise? }]`: masked repaint (feathered) of that rect, for brand marks and
  garbled text. img2img can sharpen a vague parent logo into a real trademark: look at every derived plate.
- Top-down maps: "satellite orthophoto, nadir view looking straight down ... no perspective, no horizon".

Draw them with `MS.plateStage(canvas, names)` (core/moves.js, WebGL2, awaited before `MS.build`): `stage.layer(chain,
{ x, y, zoom, alpha, dolly, parX, parY, tilt, exp, sat })` is one camera over a parent-to-child chain (children fade in
as the zoom needs their pixels; depth from `.depth.png` drives dolly and parallax), `stage.frame(name)` is the pose
that frames a child, `stage.project(layer, name, u, v)` pins DOM UI to a plate point, `stage.attach(tl)` draws on
every seek. Moves: `MS.moves.zoomChain(layer, from, to)` (log zoom about the fixed point, so pinned UI never swings
back) and `MS.moves.depthDolly(layer, { push, dolly })`. Wan 2.2 video: not wired (see NOTES.md).
Image to 3D: use the existing Hunyuan3D-2 turbo at `D:\Llm Studio\Hunyuan3D` (gen.py, image to GLB,
about 57 s, 5.9 GB VRAM), not Modly. Optional non-local fallback for reference renders: nano-banana (Gemini image) via
Jay's 9router, not wired.

## Sound

Declare it on the timeline: `MS.register(tl, { ..., audio: { music: { src: "music.mp3", from: "end", gain: -3 },
sfx: [{ at: "<tween id>", edge: "start"|"end", offset: 0, sound: "land", gain: 0 }, { t: 2.4, sound: "tick" }] } })`.

Sounds come from earshot (github.com/Leonxlnx/earshot, MIT; a sibling checkout `../earshot` with its `.venv`, or set `EARSHOT_PY`):
designed sounds and CC0 recordings fitted as code, every take audited. `sound:` resolves in this order:

1. a kit role: tick, tick.crisp, tock, hit, land, land.light, pop, whoosh.short, whoosh.long, suck, riser, drop,
   key, key.space, key.return, click, click.confirm, snap, swell, bell, text. The kit is MOTION.md `audio.kit`
   (crisp | calm | minimal | launch, rendered once to `sounds/<kit>/`) or the scene's own `kit.json`. Repeated cues
   rotate takes; bells climb pitches; `pitch: "E5"` picks one. Some roles are off per kit (crisp: riser/swell/suck).
2. a bank id, e.g. `"ui_pop/soft"` (`earshot sfx list`, 252 sounds) with `pitch`/`dur`/`apex`/`seed` on the cue.
3. a file in the scene folder (e.g. `audio/raw/1492.wav`); give it `sync:` = seconds from the file start to the onset
   (clicks) or peak (whooshes) that should meet the event (`analyze.py` in earshot's real-sound skill measures both).
4. `synth:tick|pop|thud|whoosh`: placeholder only.

Cues sync on the take's onset (whooshes/swells on their peak) and lead the event by `limits.sfxLead`.
`from: "end"` back-times the music so its ending lands on the last frame. `ms audio <scene>` prints the cue sheet
and builds `.ms/<scene>.wav` (two-pass loudnorm to -14 LUFS / -1 dBTP); `ms render` muxes it in (`--no-audio` to
skip). Check what you cannot hear: `.venv/Scripts/python.exe -m earshot timeline <wav>` lists the events it hears.
The studio's Sounds tab auditions every role. Music comes from the user; never claim a mix sounds good without saying it
was only measured, not heard.

Voice-over sits on the same timeline: `audio: { vo: [{ at: "<tween id>" | t: 0.3, text: "Satu garis untuk semua
trip.", voice?, gain?, provider? }] }`. Speech starts on the cue (the take's leading silence is measured and
skipped). Defaults come from MOTION.md `audio.vo`:

- `provider: edge` (default): free Microsoft Edge read-aloud voices via `pip install edge-tts`, good for drafts and
  timing. Indonesian: `id-ID-ArdiNeural`, `id-ID-GadisNeural`; `python -m edge_tts -l` lists the rest.
- `provider: elevenlabs`: paid. Needs `ELEVENLABS_API_KEY` in the env or in `.env` at the repo root (gitignored).
  Voice id and model under `audio.vo.elevenlabs`. Ask the user before switching a piece to it: every new or
  changed line costs credits.

Takes are cached in `sounds/vo/` by provider + voice + model + text, so an unchanged line is never synthesised (or
paid for) twice. Music ducks under the voice with a sidechain compressor (`audio.vo.duck`, the ratio; 3 measured
about 6 dB under an edge voice; 0 = off). `ms vo <scene>` synthesises the lines and prints each one's span and word
timings: write the line first, then fit the picture to it (land a reveal on the word, not the word on the reveal).
It warns when a line runs into the next one or past the end. Write lines short (one idea, 6-10 words) and read the
numbers aloud as words if the voice stumbles on them.

Music, the way the strongest published launch-film prompts do it:

- One licensed track (Mixkit, Pixabay, CC0/CC BY; raw files in `scenes/<id>/audio/raw/`, never committed) at about
  120-130 BPM. Measure its tempo and drop first, then place it with `from: <seconds>` so the drop lands on the hero
  reveal; let the picture follow the music's grid where you can (a bar is 4 beats of 60/BPM s).
- Measure, do not guess: `ms beat <song> [--scene id] [--length 20]` finds tempo, beats, downbeats, bar loudness
  and drops (pure JS on ffmpeg PCM). With `--length` and no `--from` it picks the window that puts the song's first
  drop about 40% in, starting on a downbeat. `--scene` copies the song to `audio/` and writes `beats.js`
  (`window.MS_BEATS`); load it before scene.js and place things on the grid: `MS.beat(i)`, `MS.bar(n, beat)` (both
  0-based, seconds into the piece), `MS.snap(t)` (nearest beat). Set `music.from` to the window it printed.
- Cut a hair early: in the studied Pinterest ad (150 BPM) the hard cuts land about 0.1 s (3 frames at 30 fps)
  before the beat they belong to, so the new shot is already on screen when the hit sounds. `MS.bar(n) - 0.1`.
- Effects only on real on-screen actions: one soft whoosh per real scene change, a click or pop per tap, one soft note
  on the logo. Keep them just above the bed, never louder than the music; fade the music under the end card.
- Banned: EDM risers, whooshes on everything, stock "tech interface" beds, a synthesized hit doubling the drop.

## Projects

The studio opens on a Projects home (posters, notes/lint/critic chips, hover plays the render, duplicate, new).
`#<id>` opens the editor. API: `GET /api/projects`, `POST /api/scenes/:id/poster`, `POST /api/scenes/:id/duplicate
{id}`, `GET /api/scenes/:id/sounds`.

## Video

`node bin/ms.mjs render <scene> [--fps 60] [--scale 1] [--encoder auto|nvenc|qsv|amf|cpu] [--workers N]` →
`scenes/<scene>/.ms/<scene>.mp4`, frame-exact with the studio. Needs ffmpeg on PATH. Output, stills, sheets and
reports go to `.ms/` (not source).

`node bin/ms.mjs export <scene> gif|webm|prores|png|poster [--width W] [--fps N] [--at T]` → `.ms/export/`: GIF
(two-pass palette) for chats and READMEs, WebM (VP9 + Opus) for the web, ProRes 422 HQ .mov for an editor, a PNG
per frame, or one poster still. Renders first when the MP4 is missing or older than the scene. The Files tab has
the same menu (the poster is taken at the playhead).

GPU first, always. Headless Chrome already composites and draws WebGL on the GPU. The encoder is picked by
`core/gpu.mjs`: NVIDIA NVENC, then Intel Quick Sync, then AMD AMF (each proven with a tiny test encode), libx264 on
the CPU only when none runs. `MS_ENCODER` or `--encoder` overrides; do not force `cpu` unless the GPU encoder fails.
Capture, not encoding, is the slow part (about 70 ms a frame on one page), so render splits the frames into
`--workers` (`MS_WORKERS`, default a third of the CPU threads up to 12, at least 2 s of frames each) contiguous
stretches, captures each in **its own headless Chrome** and joins the segments without re-encoding. One browser per
worker matters: pages of one browser queue on its single GPU process (8 pages of one browser 66 ms a frame, 8
browsers 18 ms). Frames are captured as JPEG q95 (`MS_CAPTURE=png` for lossless), twice as fast as PNG and invisible
after blur averaging and yuv420p. A 16 s stretch at blur 8 went from 189 s to 36 s. The studio's render
button and `ms make` use the same defaults. This only holds while seeking is deterministic: never let two tweens
write the same property of the same element at the same time (lint `overlap`).

Motion blur: `--blur 8` (or `render: { blur: 8 }` in the scene's MOTION.md) averages 8 subframes per frame across a
`--shutter 180` degree shutter, like After Effects. Still frames are captured once; subframes never cross an instant
set, so hard cuts stay clean. Lint then allows moves `limits.blurredPxScale` (3x) faster before `strobe`. Ads with
whips, snaps and bursts want it on; it multiplies capture time only where something moves.
