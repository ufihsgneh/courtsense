# CourtSense deployment and migration assessment — 26 November 2026

**Update: release 4.2 now defaults to CPU-only lightweight playback. See `LIGHTWEIGHT_DEPLOYMENT.md`. The full-model GPU recommendations below apply only to the explicit full/analysis profile.**

This is a planning estimate based on the installed software and measured files, not an Alibaba Cloud load benchmark. No cloud server has been purchased, created or deployed.

## Installed deployment inspected

Ubuntu 22.04 x86_64, Python 3.11 Conda environment, PyTorch 2.6.0+cu124, Transformers 5.23.0, CTranslate2 4.9.0, FastAPI, React/TypeScript static frontend. The school machine has seven RTX A6000 48GB cards and 503GiB RAM, but the application does not need the whole machine.

Qwen3-VL-8B-Instruct uses BF16 on one CUDA device. Its checkpoint is **17GiB** under an external Hugging Face cache path. The application `models/` directory alone (**3.4GiB**) does not include it. Whisper large-v3 is about 2.9GiB of those files. The Conda environment is about **9GiB**. `generated/` is **6.4GiB**, including about **3GiB of historical backups**. The built browser assets occupy about **37MiB**. Actual disk requirements need room for the OS, package downloads, new analysis outputs, database/WAL files and backups.

The 11 clips total **736.266 seconds**. HLS files average **3.47–3.54 Mbps per replay**, measured as MPEG-TS bytes divided by clip duration. These are averages, not peak segment bitrates. Budget at least 4–5 Mbps per simultaneous viewer plus analysis JSON, burst buffering, camera model downloads and other overhead. Ten simultaneous viewers suggest roughly 50 Mbps or more usable sustained egress as a starting point, followed by testing. A 200 Mbps 'peak bandwidth' advertisement is not a promise of sustained performance or free unlimited transfer.

## Deployment choices

| Use | Starting configuration | Limits |
|---|---|---|
| Replay, saved overlays, client-side gaze, rules and metrics | 4 vCPU, 8GiB RAM, 100GiB SSD, Ubuntu 22.04 x86_64 | CPU-only web tier. No unchanged full-speed local Qwen/Whisper service. Speech/model APIs must be offloaded or separately adapted. Validate actual viewer concurrency. |
| Full current local-model system | At least 8 vCPU, 32GiB RAM, preferably 64GiB, one NVIDIA GPU with 48GB VRAM, 100GiB minimum SSD, 200GiB recommended | Engineering recommendation rather than a measured minimum. The current model and speech workers serialize requests. Simultaneous viewers do not imply simultaneous low-latency voice answers. |
| Alibaba Cloud concrete candidate | `ecs.gn8is.2xlarge`, 8 vCPU, 64GiB RAM, one L20 48GB, 200GiB SSD | Official family listing checked. Availability, region, quota, pricing, public bandwidth and actual throughput must be checked at purchase time. |
| 24GB A10 GPU ECS | Possible optimization project, not unchanged deployment | Quantize or reduce Qwen, schedule speech separately or use another device. Current BF16 code does not automatically support a quantized checkpoint. Validate memory and response latency before choosing this to save cost. |

The user's screenshot shows ordinary 2-core/2GiB, 2-core/4GiB, 4-core/8GiB lightweight servers and a 2-core/6GiB credits product, with no dedicated GPU shown. **None should be purchased on the assumption that it can run the unchanged full local-model stack.** The 4-core/8GiB option is a reasonable small web tier candidate for a split deployment. The credits product's credit allotment is not VRAM and does not demonstrate CUDA support.

## What moves and what needs reconfiguration

1. Copy source, frontend/dist, config and locked dependency manifests. Recreate a Python 3.11 environment on the target Linux server rather than copying an arbitrary Conda directory. Install and verify a driver compatible with the selected PyTorch/CUDA build, FFmpeg and FFprobe. Run frontend builds on Node 20.19+ or 22.12+; the direct TypeScript logic tests currently require a Node version supporting strip-types, such as Node 24, or a TypeScript runner/transpilation step.
2. Copy all used `generated/media`, `hls`, `evidence`, `gesture-clips`, `events`, `gestures`, `people-chunks`, catalog and provenance. Preserve `generated/sources`, enhanced masters, models and upstream checkpoints if future analysis must remain reproducible. Historical backups and obsolete intermediate frames are optional, not required serving assets.
3. Copy the Qwen checkpoint separately from `/home/WangYikai/.cache/huggingface/hub/...`. Use dereferenced files or preserve its `snapshots` and `blobs` relationships, otherwise Hugging Face symlinks can break. Check hashes and model configs.
4. Replace absolute paths in `generated/vision-model-path.txt`, `speech-model-path.txt`, `model-path.txt`, `model3-path.txt` and any pipeline config actually used. In the new server with a single GPU, explicitly use `--vision-gpu 0 --speech-gpu 0`, not school GPU index 4 or 5. Confirm runtime memory using representative Qwen prompts, speech and optional video analysis jobs.
5. Back up the live SQLite database with Python's SQLite backup API, not a bare main-file copy while WAL writes continue. Restore `interactions-v2.sqlite3`, preserve the confidential analytics key separately, and retain participant-code mappings according to the research protocol. `COURTSENSE_LOG_DB` can override the database path. Exclude labelled validation databases from participant datasets.
6. Keep the model worker on loopback. For multi-computer access, add Nginx/Caddy HTTPS reverse proxying to the loopback web API. HTTPS is needed for camera/microphone on non-localhost hosts. Serve HLS with correct MIME types and byte-range behavior, and preserve `/api/`, `/media/`, `/hls/`, `/vendor/`, `/assets/`, `/evidence/` and `/gesture-clips/` paths.
7. Open only required public HTTPS and administrative access. Protect **both** the new analytics export and the pre-existing legacy `/logs/export` endpoint before publishing to participants. Keep keys out of frontend JS. Check region-specific domain/public website filing requirements if applicable.
8. Benchmark 1, 5 and 10 simultaneous viewers for segment startup, rebuffering, analysis chunk delivery, database write latency and voice response queueing. The current Qwen and speech locks are serial per process. Add bounded queues, worker separation or scaling before claiming higher concurrent Q&A capacity. Consider OSS/CDN for video delivery if the web tier becomes egress limited; keep origins and browser sensor permissions compatible.
9. Run program checks, browser playback/mode/seek/voice/gaze tests and independent personal gaze validation on participant devices. Verify CSV totals and real participant IDs before collecting research data. Shut down services when the demonstration or study ends. Cloud billing for disks, addresses and storage may continue even after a process stops.

## Official sources consulted

- Alibaba Cloud GPU ECS product: https://www.aliyun.com/product/egs
- ECS family specifications, including gn8is/L20 and gn7i/A10: https://help.aliyun.com/zh/ecs/user-guide/overview-of-instance-families
- Lightweight server scope: https://help.aliyun.com/zh/simple-application-server/product-overview/what-is-simple-application-server

These are planning sources. This report does not quote prices or promise region availability.
