# CourtSense basketball replay assistant — 4.2

**Current default: lightweight playback.** Ordinary startup runs one web process, uses prepared event answers and lazy CPU/INT8 Whisper small. It does not load Qwen, large-v3 or GPU analysis models. See `LIGHTWEIGHT_DEPLOYMENT.md`; the latest 4.2 settings supersede historical full-model startup examples below.

Small ISA401 human–AI interaction prototype. Ten user-provided replays are
imported from the November 23 archive (about eleven minutes total). The English
interface keeps the replay centred and uses a short prompt and one collapsible
inspection dock. Rule examples illustrate general rules, not reconstructed
contact or automatic ground truth for every clip.

## Current server deployment

- Project: `/home/WangYikai/basketball-hai`
- Conda: `/home/WangYikai/miniconda3/envs/bball`
- Web/API: `127.0.0.1:8010`; shared local Qwen worker: `127.0.0.1:8011`.
- On the viewer's Mac: existing SSH forward `http://localhost:15180`.
- All listeners bind loopback. The browser requests camera/microphone permission
  once; camera frames and gaze samples stay in the browser. Voice utterances go
  to the school server for Whisper transcription.

## Plain player and assistance mode

The first screen is a plain replay player with play/pause, seek, time, volume
and fullscreen controls. It intentionally has no analysis overlays. `Court
guide` is the single entry point into the assistance surface. It reveals replay
selection, timing controls, call prompts, referee signal inspection, rule
examples, voice controls and eye tracking. Exiting the app or selecting another
clip does not automatically turn sensors on; camera and microphone still require
their explicit controls.

## Enhanced delivery

`pipeline/enhance_media.py` creates a sharper high-definition master for every
clip using FFmpeg temporal denoising, unsharp masking, Lanczos resampling to
1920 pixels, H.264 High Profile and NVENC. Real-ESRGAN was evaluated, but its
release/model hosts were unreachable from the lab network. FFmpeg's
enhancement chain improves perceived edges without inventing unseen players or
gestures.

`pipeline/prepare_fast_hls.py` creates 1600-pixel HLS VOD bundles with
2-second independent segments. The browser uses Safari HLS or local
`hls.js`; the API points a clip to `master.m3u8` whenever it exists. This
starts playback from a small initial segment instead of buffering a full MP4.

## Build and analysis

Activate `bball`, then:

```bash
python run.py build
python run.py test
python run.py import-replays --archive /absolute/path/to/archive.zip
python run.py analyze --detector-gpu 6 --speech-gpu 4
```

`build` compiles only the frontend. Import retains original recordings and
SHA256 provenance, creates H264/AAC faststart replay copies, and publishes the
catalog only after all clips decode. Analysis uses the original recordings,
not the smaller display copies. Preserve `generated/sources`, `models`, audit
JSON and model-path markers when moving this project.

The inference worker must already be running for analysis. For a cold start,
`python run.py start --port 8010 --worker-port 8011 --vision-gpu 5 --speech-gpu 4`
starts the worker, warmed speech backend and optional developer frontend.
`python run.py stop` stops only processes recorded in the project's PID file,
after checking their working directories. Do not call start over running
services. The launcher's historical PID filename is retained for compatibility.

## Open models and tools

- YOLO11s-pose: pretrained person boxes and 17 body keypoints, approximately 4 fps.
- Qwen3-VL-8B-Instruct: separate clothing/identity, context and signal reviews;
  raised-fist labels additionally require a hand-shape check. Unreadable fingers
  never become a closed-fist label: a context-supported report may instead use
  the neutral “Referee report” label. Players, rest, live-play signals and
  routine restarts are omitted. The model phase classification is fallible.
- YOLO11n-seg: optional silhouette matched to the proposed person's torso;
  shoulder–elbow–wrist traces remain body landmarks, not finger reconstruction.
- Whisper large-v3 / faster-whisper: local speech recognition. Six fixed English
  questions; limited Chinese aliases. No paid API required.
- WebGazer 3.5.3 with MediaPipe FaceMesh, bundled local WASM/model assets.
- React 18, TypeScript, Vite 7, SVG scenes, FastAPI, SQLite, FFmpeg, OpenCV.

No new model was trained or fine-tuned for this revision. All analysis is
precomputed for this finite clip library; replay annotations are timestamped
inference outputs, not live official adjudication. Exact fouling player,
penalty and possession remain unestablished unless supported by clip evidence.
Commentary-derived foul types retain the exact ASR quote. No team-foul total
is inferred from a partial clip.

## Eye tracking demonstration

1. Open **Eye tracking settings → Enable camera** (or **Enable sensors** for
   both microphone and camera). A camera preview and face status appear.
2. Choose **Calibrate & check**. Look at each of nine targets and click four
   times. Continue looking at three held-out validation targets without clicking.
3. If validation is too imprecise, recalibrate. Gaze dot, dwell interaction and
   recording require passed validation; no mouse-position fallback is used.
4. Toggle **Show heatmap** or **Look at a call to expand**. The latter uses a
   1.2-second dwell on the compact call prompt and honours pause-on-inspection.
5. Inspect court share / current area; export timestamped gaze CSV with clip,
   video time, normalized video coordinates and interface AOI.

Screen resize invalidates calibration. Webcam gaze is approximate and suited to
broad regions, not player-level measurement without participant validation.
Face/no-face tests and a deliberately constant-face validation were run using
synthetic camera input. A separate mocked tracker checks UI/CSV/dwell wiring;
its zero error is not an accuracy result. Camera frames never enter the server.

## Gaze-selected people

After calibration and validation pass, a stable gaze inside the video selects
one person and draws a light outline; a blank area clears it after a short
delay. Person outlines are precomputed for all 11 replays with YOLO11n-seg at
about 15 fps, a shot-aware IoU tracker, simplified polygons, and normalized
coordinates. A shot change resets IDs. The selected person must stay stable for
about 250 ms; a different candidate must be clearly separated from the runner-up.
Tracking quality, shot ID and role are stored with every sample. Referee roles
come from the reviewed referee actions; player names, teams, possession and foul
responsibility are not inferred from gaze or a detection box.

Fixed voice questions now include `Who am I looking at?`,
`What is this player doing?`, `Follow this player.`, `Stop following.`, and
`Replay this player's last event.` Speech onset pins the focused person and
video time. A person/event relation is shown only when the precomputed referee
match supports it; otherwise the answer states the limitation. Selection
requires validation error at most `max(70 px, 12% of the short viewport side)`.

Eye selection uses MediaPipe FaceMesh through WebGazer with a neural regression
model, 13-point calibration, four held-out validation targets and an exponential
smoothing filter. This is still webcam gaze estimation, not a hardware eye
tracker.

## Rule linking and gesture replay

`pipeline/refine_rule_links.py` re-examines accepted referee moments from the
enhanced masters with Qwen3-VL. A relation is published only when the reviewed
confidence is at least 0.70. The rule animation opens with that rule, the call
panel shows the visual confidence and literal evidence, and Signal shows a
short looping crop of the referee action. Current enhanced-frame review linked
8 accepted actions to a rule; three clips still have no confidently identified
referee moment. All calls remain provisional because no independent match
record exists.

`generated/people/video-XX.json` contains normalized contours by video time;
the backend exposes them through `/videos/{video_id}/people`. The automated
mock-gaze check verifies outline show/clear and UI errors. It does not measure
real-user selection accuracy, tracking quality or learning outcomes.

## Interaction and rule examples

Default **On demand** displays a compact five-second call chip. **Instant**
opens the small dock at an event. Explicit inspection pauses the replay by
default; users can change this in **Voice questions**, minimize or close the
dock, select a marker or return to an exact signal frame. Voice onset pins the
clip/event/time and ducks replay audio. The answer can be corrected to another
fixed question; call details offer recognition-error feedback.

Twenty-three separate SVG scenes show Setup / Action / Outcome with players,
ball paths, contact markers and count timers. They distinguish blocking/charge/
moving screen, goaltending/basket interference, and different dribbling and
clock violations. FIBA and NBA variants are identified; bonus examples do not
claim every later foul automatically creates free throws.

Interaction logs are available through `/logs/export?format=csv`; gaze CSV is
exported locally. User studies, questionnaire responses and gaze accuracy
measurements must be collected with participants, not generated by the program.

### 3.2 — gaze selection and referee evidence repair (2026-11-23)

- `Video only` exits Court guide, closes every assistance panel, clears gaze/follow state and stops the camera/microphone.
- WebGazer uses its supported ridge regressor. Thirteen automatically sampled calibration targets are followed by four independent validation targets. The same screen-relative error threshold gates validation and person selection. A speed-adaptive filter smooths coordinates; stale samples and lost faces clear natural selection.
- All eleven clips were reprocessed with pretrained YOLO11s-seg and ByteTrack; IDs reset at shot changes. Normalized IoU arithmetic was repaired. Video-frame callbacks synchronize overlays, and seeking clears old selections.
- Full referee teaching illustrations replace the isolated hand drawing. Teaching poses are distinct from observed footage and unknown signals do not imply a specific violation.
- MediaPipe hand crops are computed in pixel space from the same official's elbow/wrist and reviewed across nearby frames. A hand must match that wrist. Handedness score is not reported as gesture accuracy. Two of the ten accepted signal windows passed wrist association for finger landmarks. The UI always includes the official context; other windows show no speculative finger crop. Landmark fitting does not establish a specific foul.
- Temporal Qwen review uses track-specific crops, corrected basketball signal descriptions, and posture checks before linking a specific rule. Unresolved calls offer a selectable general rule reference rather than an automatically asserted call.
- Analysis JSON is compressed; video/HLS responses are excluded from compression.

Validation: frontend production build; 30 Python tests; browser navigation through 11 clips; simulated gaze calibration/person selection/empty-space clearing/guide exit and reentry. Simulated gaze tests establish software behavior only. Personal webcam gaze accuracy requires calibration and validation on the viewer's computer. No model was fine-tuned on these clips.

### 4.0 — gaze-based selection and basketball context (2026-11-25)

This release is installed offline. Web, vision and temporary test services remain stopped until explicitly started. Use the Conda Python with `tools/service_control.py start`, `stop`, or `status`. A static production build is served directly; no Vite development server is required. `start --without-model --port 8012` is reserved for temporary tests and does not load GPU models.

- Recognized events automatically select their rule example, including after seeking and reopening. Unresolved official reports link to a distinct stopped-play teaching sequence, rather than inventing a specific foul. Automatic topic selection does not force a long explanation on a viewer in on-demand mode.
- Native HLS/MSE failure and `NotSupportedError` trigger progressive MP4 fallback. Playback preserves a pending user play request, ignores source-change `AbortError`, checks fullscreen support, tolerates unsupported volume assignment and chooses a supported recording MIME type. Court guide no longer covers the plain player's fullscreen control.
- MobileGaze MobileOne S0 (L2CS family, pretrained on Gaze360) runs locally through ONNX Runtime Web 1.22, one WASM thread. RGB/ImageNet-normalized 448×448 face crops produce yaw/pitch distributions. Personal ridge calibration maps directions and normalized head features to screen coordinates. No network was fine-tuned on the eleven demonstration clips. Camera images never leave the browser.
- WebGazer ridge remains a selectable baseline. Thirteen training targets and four independent validation targets compare the two mappings. Automatic mode selects the lower-error available mapping, subject to the unchanged precision gate. A head-position shift, long face loss or viewport change invalidates selection; a short recheck is available. First-time model initialization can take time. An unvalidated deep model never silently supplies a screen coordinate.
- A bounded Gaussian uncertainty region is integrated over instance masks. Quality weighting, identity continuity, a score margin and 320 ms dwell handle overlaps. Empty court clears selection. Temporary ambiguity is held briefly, then cleared. Point-in-mask remains independently selectable for research comparisons.
- All eleven clips use YOLO11s-seg + BoT-SORT with sparse optical-flow camera-motion compensation at the source 30 fps. This is not SAM 2 and does not guarantee long-term re-identification. Short occlusions preserve an active follow without drawing invisible parts; loss and shot changes release it. Source-frame PTS come from FFprobe rather than the decoder's next-frame cursor. Five-second chunks bound playback-time data transfers.
- Speech onset saves video, shot, time, an immutable person snapshot, selection quality, associated event and mode. Gaze changes during transcription do not change the referent. Following requires the ID still to be in the current shot. Person replay and referee-signal requests require an established event link. Gaze alone never establishes foul responsibility, possession or free throws. Optional viewing guidance and “What just happened?” use preceding event facts.
- Shaded FIBA-style referee illustrations add face details, motion cues, pause/replay controls and linked captions. Referee context remains visible alongside wrist-associated hand evidence.

Model provenance, preprocessing, upstream URL and SHA-256 are pinned in `config/gaze-model.json`. Reproduce browser assets with `python tools/install_gaze_assets.py`. Regenerate analysis with `pipeline/analyze_people_library.py`, then `pipeline/synchronize_people_pts.py` to verify source PTS and regenerate chunks.

Program checks are separate from participant evaluation: 32 Python checks, eight TypeScript logic checks, browser compatibility failure injection, automatic rule linking, eleven-clip navigation, simulated gaze/follow tests, genuine ONNX inference and fixed-face calibration rejection. The fixed-face negative check is not evidence of real-viewer gaze accuracy. Personal accuracy, identity switches, learning and viewing burden require the planned participant study.

### 4.1 — anonymous per-viewer replay metrics (2026-11-26)

Both plain playback and Court guide now emit separate visible-playback and visible-exposure intervals. Anonymous browser IDs, optional `?participant=P01` study codes, per-load sessions and per-video rows isolate simultaneous viewers. Mode changes, pausing, buffering, seeking, playback speed and hidden tabs have explicit accounting. An immutable local outbox retries after disconnection; SQLite interval IDs deduplicate repeated requests. Researcher exports require an access key, or run `tools/export_viewing_metrics.py` locally with every service stopped. See `VIEWING_METRICS.md` for exact definitions, limitations and commands, and `MIGRATION_20261126.md` for the inspected deployment and Alibaba Cloud options. Validation data is stored separately from real participant logs. Web/model services remain stopped after verification.

### 4.2 — precomputed replay assistance and CPU-only serving (2026-11-26)

`python tools/service_control.py start` and `python run.py start` now default to lightweight playback. Eleven replay banks contain 108 before/after-restart answers for nine existing events plus 24 general rule entries. There is no online Qwen call in lightweight mode. Source/rule hashes detect stale data, and deterministic rules handle a missing entry safely. Unresolved visual reviews supersede stale gesture labels without overwriting source analysis. Browser gaze, person follow/replay, speech-onset context and viewer metrics remain. Whisper small loads only when needed, on CPU/INT8 with two threads and bounded queueing. Full models require explicit `--profile full`. Use `tools/build_answer_library.py` after changing analysis, `requirements-lightweight.txt` on a CPU host and `tools/package_lightweight.py` for an allowlisted migration archive. No GPU model was started for this upgrade, and all temporary services are stopped after checks.
