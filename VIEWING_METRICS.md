# CourtSense 4.1 — per-viewer playback metrics

The telemetry runs automatically in **both** the plain player and Court guide. It does not enable camera/microphone or put any analytics panel over the replay. First research data will appear only after viewers actually use this release.

## Identity and grouping

- `user_id`: random anonymous browser-profile ID kept in localStorage, not a fingerprint or verified human identity.
- `participant_id`: optional research code. Give a participant a link such as `https://your-host/?participant=P01` (letters, digits, underscore and hyphen only). The code persists in that browser until replaced. Use a separate profile for different participants on a shared computer, or replace the participant code before starting the next participant.
- `session_id`: unique on each page load, including refresh. Sessions/parallel tabs remain separate.
- Each summary row groups by user, participant, session and clip. Multiple concurrent viewers never share a global stopwatch.
- The existing interaction logs use the same session ID, allowing actions and viewing metrics to join.
- One actual person may use multiple browser profiles. Two visible tabs for the same person can overlap. Do not blindly sum simultaneous sessions as unique human attention. Run participant tests in one viewing tab, or inspect raw intervals for overlaps.

## What the metrics mean

`plain_video_playback_seconds`: visible wall-clock replay progress with Court guide off.

`court_guide_playback_seconds`: the same with Court guide on. Separate On demand and Instant subtotals are available.

`plain_video_visible_seconds` and `court_guide_visible_seconds`: visible page exposure, including pause/read/inspect time. They help distinguish interruption for explanation from time spent watching a moving replay.

A paused replay, seeking, buffering, an ended replay and a hidden tab do not increase playback time. A second of playback at 2x or 0.5x still counts as one real second. Rewatching counts again. This is not unique content coverage and does not establish that eyes or attention were on the screen. Do not subtract exposure minus playback and call it 'reading time': loading, inactivity and buffering can also contribute.

The monotonic clock determines elapsed time. Video progress bounds playback credit. Mode, video, visibility and media-event boundaries split the record. Unexpected scheduler gaps above 2.5 seconds receive no visible/playback credit and appear in `dropped_gap_seconds` rather than inflating results. Sampling is about once a second, so state changes, source replacement, buffering and browser scheduling can cause small undercounts. This is browser telemetry rather than a frame-perfect or tamper-proof attendance monitor.

## Recording and reliability

The browser persists immutable intervals locally, sends at most 30 per request on a 10-second schedule and at relevant transitions, and sends a bounded pagehide beacon. Exact server acknowledgements remove local records. Failed delivery retries at the next heartbeat, network return or later visit to the same origin. Primary keys and unique session sequence numbers deduplicate retries.

Metrics use the existing `generated/interactions-v2.sqlite3` with separate `viewing_sessions` and `viewing_intervals` tables, WAL journal mode and a 15-second SQLite busy timeout. Existing interaction records remain intact. The service's graceful shutdown handles in-flight requests. SQLite is appropriate for this single-instance research prototype, not an untested large-scale distributed collector.

Browser shutdown, cleared site data, storage restrictions, an offline viewer who never returns or a crash before persistence can still lose the last samples. Do not promise perfect recovery. A local-storage warning appears in the console if persistence fails. Client timestamps and identity codes are client supplied. They are suitable for a controlled study, not authenticated attendance.

## Export while the web service is stopped

From `/home/WangYikai/basketball-hai`:

```bash
/home/WangYikai/miniconda3/envs/bball/bin/python tools/export_viewing_metrics.py \
  --output generated/research/viewing-summary.csv

/home/WangYikai/miniconda3/envs/bball/bin/python tools/export_viewing_metrics.py \
  --participant P01 --kind raw --format json \
  --output generated/research/P01-intervals.json
```

CSV uses UTF-8 with BOM and seconds in the summary. Raw data uses milliseconds. Optional filters: `--participant`, `--user-id`, `--session-id`, `--video-id`. JSON export is also available.

When the web service runs, the corresponding endpoints are:

- `POST /api/analytics/viewing/intervals` (anonymous append-only ingestion).
- `GET /api/analytics/viewing/summary`.
- `GET /api/analytics/viewing/export?kind=summary&format=csv`.
- `GET /api/analytics/viewing/export?kind=raw&format=json`.

The read/export endpoints require `X-Analytics-Key`, read from `COURTSENSE_ANALYTICS_KEY` or a generated `generated/.analytics-key` (mode 0600). Keep that key server-side, outside a public frontend bundle. Existing legacy `/logs/export` authorization has not changed. For public production deployment, additionally restrict the legacy endpoint at the reverse proxy or add authentication.

No webcam frames, voice recordings, gaze coordinates, personal names or IP addresses are added to these telemetry tables. Explain research collection and retention to participants before the study. Existing system functionality may collect separate interaction information.

## Validation

New checks cover temporal mode boundaries, paused visible exposure, hidden/buffer/seek exclusions, rate normalization, scheduler gaps, clock changes, duplicate retries, 20 concurrent simulated viewers, access-key protection, filtering and session identity conflicts. Browser checks use a separate validation database and labelled DEMO participants. Test results are not real participant data or proof of learning benefits.
