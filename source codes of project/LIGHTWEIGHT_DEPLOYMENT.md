# CourtSense 4.2 — lightweight playback deployment

The default playback service no longer starts Qwen, GPU speech, YOLO or video re-analysis. It serves the finite replay library, precomputed event/rule answers, browser eye tracking and research logs. Live speech remains a real-time operation: a local **Whisper small** checkpoint loads lazily on **CPU with INT8**, two model-inference threads by default, bounded BLAS/OpenMP pools and one active inference. One additional speech request can wait, while excess requests receive a retryable busy response. This is appropriate for a small study, not unlimited simultaneous speech.

## Preparation and ordinary startup

From the project root, with Python 3.11:

```bash
python tools/build_answer_library.py
python tools/service_control.py start
# Equivalent default entry point:
# python run.py start
python tools/service_control.py status
python tools/service_control.py stop
```

Only one loopback web/API process starts, normally on 8010. There is no Vite development server, model worker on 8011 or speech warm-up. `python run.py stop` also invokes the current service controller. The old `--without-model` switch remains a compatibility alias for the lightweight profile. The model checkpoint files can remain on disk in the school installation without occupying GPU memory. They are excluded from the minimal migration package.

The browser eye model still runs on the viewer's computer, with individual calibration and validation. Always-listening fixed questions, speech-onset focus snapshots, outline selection, explicit follow, rule animations, replay controls and per-viewer logs remain available. The first speech question can take longer while the small CPU model loads. Later questions reuse that model until service shutdown. The interface is configured for English questions.

## Prepared answers and evidence

`generated/answers/` contains a per-video answer bank, a general rule bank and a manifest. Current coverage is 11 clips, 9 saved events, six event-question intents, two restart-time variants per event (108 prepared answers), and 24 general rule topics. Gaze/person commands and recap use existing local person/event state and do not need a generative model. This preparation does not add new visual evidence, establish missing player identities or invent free throws/possession.

Answers preserve the speech-onset event/time and change the possession response only after the recorded restart time, if one exists. An explicit unresolved visual review takes priority over a stale gesture-type label when the service exposes an event. Original analysis files stay unchanged. Unknown gestures link to the stopped-play teaching reference.

Runtime answers validate event, related-event and rule hashes. If an individual bank entry is missing or stale after a file change, the API uses deterministic current rules instead of sending a network/model request. The launcher refuses a missing/stale video bank until it is rebuilt. Rebuild after changing the catalog, event facts or rule corpus. The generator never loads a VLM, YOLO or ASR.

Open-ended conversational generation is deliberately absent in the default finite prototype. The fixed questions and named rule-topic requests are supported. Unsupported requests receive help about the supported questions. A specific rule example is not evidence that the current clip contains that violation.

## Small migration package

Inspect included size without producing an archive:

```bash
python tools/package_lightweight.py --dry-run
```

Create a new archive when needed:

```bash
python tools/package_lightweight.py --output /absolute/path/courtsense-lightweight.tar.gz
```

The allowlist includes backend code, compiled frontend **including browser gaze/ONNX/WASM assets**, runtime config, HLS + MP4 fallback media, event/gesture evidence, person chunks, prepared answers, the small CPU speech checkpoint, requirements and lifecycle/export tools. It excludes Qwen weights, Whisper large-v3, YOLO weights, original sources, enhanced masters, intermediate frames, historical backups, Conda, node_modules and validation data. Full person JSON is optional with `--legacy-people`; the current viewer uses chunk manifests.

Research logs and analytics keys are not included by default. If prior research data must move, use SQLite's backup API to obtain a consistent snapshot of `generated/interactions-v2.sqlite3` and migrate it separately. Do not tar a live SQLite main file while its WAL is changing. Preserve the confidential key separately only when continuity of the researcher API key is required. The new target generates a fresh key otherwise.

## New CPU-only server

A **4-vCPU, 8GiB RAM, 100GiB SSD x86_64 Ubuntu 22.04** server is a reasonable starting configuration for a small study, not a proven concurrency guarantee. GPU, CUDA, PyTorch, Transformers, Ultralytics, OpenCV and a Node runtime are not required for this playback profile. If rebuilding the frontend, install the appropriate Node build toolchain separately.

```bash
# After extracting courtsense-lightweight/ and installing Python 3.11 + venv:
python3.11 -m venv .venv
.venv/bin/python -m pip install -r requirements-lightweight.txt
.venv/bin/python tools/build_answer_library.py
.venv/bin/python tools/service_control.py start
```

Use the same `.venv/bin/python` to stop it. The compact runtime still includes CTranslate2, PyAV, ONNX Runtime and other transitive CPU speech dependencies installed by faster-whisper. Browser asset size is not the total installed environment size. Small speech is approximately 464MiB on disk and remains included for offline microphone support. Removing it would require moving speech inference to the browser or another service; that is not the deployed design.

For access from other computers, configure an HTTPS reverse proxy to the loopback API. Non-localhost camera/microphone features require a secure context. Keep the current static/API paths, HLS content types and byte ranges intact. Protect both analytics exports and the legacy `/logs/export` endpoint before exposing participant data publicly. The new key-protected export API and offline export command work as in `VIEWING_METRICS.md`.

Video egress is still about 3.5Mbps average per active viewer. Pre-analysis reduces GPU/CPU inference, not video bandwidth. Measure playback buffering and speech queue delay at the intended number of simultaneous participants. Speech requests serialize to keep CPU/RAM bounded; first-use and concurrent speech latency on an inexpensive cloud CPU may exceed measurements on the school machine.

## Offline analysis and explicit full mode

The full environment and all original checkpoints remain in the school project. For new videos, run the existing analysis pipelines there, review/publish their timestamped outputs, rebuild the answer bank, then migrate only updated playback assets. Do not run analysis as part of ordinary web startup.

An explicit maintenance/full-model start remains available:

```bash
python tools/service_control.py start --profile full --vision-gpu 0 --speech-gpu 0
```

Use GPU IDs available on the actual host, not necessarily 0 on the shared school machine. This opt-in profile loads the original Qwen and large-v3 models and therefore requires the full environment/checkpoints. Do not invoke it in the minimal release, which intentionally contains neither. No full/GPU model was started for this lightweight upgrade.

## Verification and service state

Automated checks cover default CPU settings even when legacy CUDA/WARM_SPEECH flags are present, prepared answers, missing/stale-bank fallback, future-possession guards, explicit unknown classification, forbidden network inference, bounded speech queueing and all prior gaze/context/metrics invariants. `tools/validate_lightweight_runtime.py` additionally forbids imports of torch, transformers, ultralytics and cv2 while exercising every current event question. Synthetic English utterance tests validate fixed-question transcription separately from real participant speech accuracy. Their data is confined to `generated/validation/`.

All web/model/test services are stopped after validation. CPU speech memory belongs to its host process and is released when that process stops.
