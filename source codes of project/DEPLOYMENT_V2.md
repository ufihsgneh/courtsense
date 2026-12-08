# Courtside V2

Private course prototype for two continuous NBA replay excerpts. No paid model API or key is required.

## Installed services

- Project: `/home/WangYikai/basketball-hai`
- Environment: `/home/WangYikai/miniconda3/envs/bball`
- Web: loopback 5173; API: loopback 8000; local model worker: loopback 8011.
- Whisper large-v3 on GPU 4; Qwen3-VL-8B on GPU 5; offline pose detection on GPU 6. Do not use GPUs occupied by other users.
- Existing assets and V1 interaction logs are preserved. V2 logs use `generated/interactions-v2.sqlite3`.

```bash
conda activate bball
cd /home/WangYikai/basketball-hai
python run.py build       # UI only; never replaces videos or event data
python run.py test
python run.py start       # checks ports; loads the local models
python run.py stop        # stops only this project's recorded process groups
```

The frontend is also served by the API after a production build. Access through an authenticated SSH local forward. Microphone capture requires localhost or HTTPS and browser permission.

## Actual behavior

- Two extended excerpts: 10:42 (Q1) and 14:03 (Q2), with 6 and 8 record-aligned calls.
- Timing-aware mode: short prompt at a call, detailed explanation during a detected dead-ball interval, collapsed on resumption; manual expansion remains under user control.
- Instant mode: immediately opens the current explanation and future call explanations. Mode changes apply even while paused.
- Event timeline, same-stoppage related calls, rule classroom, separate evidence dialog, contextual text/voice questions, editable speech transcript, feedback and interaction export.
- Eleven rule topics; generic offensive fouls and charges remain separate.
- The scene is a teaching illustration, not a reconstruction of the actual contact.

## How facts are produced

1. Source broadcast segments are joined automatically; provenance JSON records the selected range. Originals are retained under `generated/sources`.
2. RapidOCR reads the broadcast clock; quarter and clock align ESPN play-by-play records to video time.
3. **Call type, responsible player and penalty come from match records.** They are not claimed as deductions from a pose skeleton. Stoppages at the same game clock can contain several calls; their ordering is not a verified frame-perfect referee timeline.
4. YOLO11s-pose produces person boxes and 17 keypoints. Uniform filtering and normalized KNN propose referee actions. Qwen3-VL reviews actual YOLO crops, including partial-body closeups. Language-model-generated bounding-box coordinates were rejected after visual inspection and are not used as detections. Record labels are never used as visual gesture labels.
5. Specific questions use event facts and reviewed rules. Open questions retrieve rule entries and use the local Qwen model. Unknown contact sites, motives and future outcomes must not be invented.

## Sources and limits

- Broadcast: https://huggingface.co/datasets/shesel08/basketball-segments (selected ranges only: 92–152 and 180–262).
- Match: https://www.espn.com/nba/playbyplay/_/gameId/401326991 — 2021 Warriors at Lakers play-in.
- Rules: https://official.nba.com/rule-no-12-fouls-and-penalties/ and https://official.nba.com/rule-no-10-violations-and-penalties/
- Pose: https://github.com/ultralytics/ultralytics — upstream AGPL/commercial licensing applies.
- Visual model: https://huggingface.co/Qwen/Qwen3-VL-8B-Instruct
- Speech: https://huggingface.co/Systran/faster-whisper-large-v3
- Gesture numeric training reference: https://github.com/boyleerock/Basketball-referees-foul-gesture-recognition-system — named CSVs only, no untrusted pickle loading. This repository has no clear license declaration; retain attribution and do not describe its data as permissively licensed or redistribute it as your own.

Not every foul includes a clear referee closeup. Raised arms and directional pointing alone do not establish a specific foul. Pose and visual-model outputs can still miss or misclassify actions. A class existing in the classifier does not mean it occurs in these videos. No detection-accuracy percentage is claimed without an annotated held-out test set.

The software smoke tests and synthesized speech checks verify implementation; they are not the coursework's participant study. Comprehension, attention, interference and questionnaire evaluation remain manual.

## Reprocessing

`python run.py analyze` realigns existing selected videos; `python run.py gestures` generates raw pose/KNN proposals; `python run.py review-gestures` reviews proposals and samples referee signals. Keep the local model worker running for the review stage. Review files under `generated/gesture-review` and `generated/pose-signals` retain model outputs for inspection. Reprocessing should be done in an isolated checkout before promoting the generated assets.
