# CourtSense 4.2 篮球回放助手 · 复现指南

本包对应学校服务器提交 `aaa2985`。目标是在一台 CPU 服务器上重现 11 段固定回放的播放、Court guide、裁判信号与规则示例、视线选人、上下文语音问答和观看时长记录。系统界面为英文。

## 1. 准备环境

推荐 Ubuntu 22.04 x86_64、Python 3.11（含 venv）、4 核 CPU 和 8 GB 内存。以下命令在解压后的 `CourtSense-4.2` 根目录运行。首次安装需要访问 PyPI、Hugging Face、GitHub Releases 和 npm。服务器使用编译好的 React 页面，运行时无需安装 Node 或 CUDA。

```bash
cd CourtSense-4.2
python3.11 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements-lightweight.txt
sha256sum -c config/precomputed.sha256
bash tools/restore_release_assets.sh
python tools/build_answer_library.py
```

完整性检查应输出 373 个 OK，覆盖全部视频、人物轨迹、证据和答案文件。如只需验证 11 个视频，可运行 `sha256sum -c config/videos.sha256`。资源恢复脚本下载权重到项目路径并校验摘要，再将浏览器资源复制到编译好的页面。脚本下载报错时检查目标机器的出口网络，再运行同一命令。若目标机器访问 Hugging Face 超时，可以通过环境变量 `HF_ENDPOINT` 指定可访问的兼容镜像，再执行恢复脚本。脚本会按同一 SHA-256 清单验证权重。部署隔离网络时，在一台可联网的 Linux 机器完成安装与权重恢复，再迁移已恢复的资源。

## 2. 权重、来源和推理设置

ZIP 提供固定版本、权重校验值及恢复命令。实际推理需要按第 1 步取得训练好的权重。团队使用预训练权重，没有在这 11 段录像上微调。个人视线校准参数由每个参与者使用时生成。

| 功能 | 权重与版本 | 复现设置 |
|---|---|---|
| 语音识别 | Hugging Face `Systran/faster-whisper-small`，修订 `536b0662742c02347bc0e980a01041f333bce120` | CTranslate2，CPU INT8，默认 2 个推理线程，英文，beam size 3，VAD。首次提问才加载。单个活跃推理，允许一个请求排队。 |
| 深度视线估计 | `yakhyo/gaze-estimation` 的 `mobileone_s0_gaze.onnx`，MobileGaze MobileOne S0，Gaze360 预训练 | 浏览器 ONNX Runtime Web 1.22.0，WASM 单线程。448×448 RGB、NCHW、ImageNet 归一化。yaw/pitch 各 90 个输出，结合个人岭回归校准。 |
| 人脸与眼部定位 | npm `@mediapipe/face_mesh@0.4.1633559619`，配合随源码提供的 WebGazer | Face Mesh 资源恢复到 `frontend/public/vendor/mediapipe/face_mesh`，摄像头画面在浏览器处理。 |
| 比赛人物、裁判和事件 | 现成的 YOLO11s-seg、BoT-SORT、姿态和 Qwen3-VL 离线复核结果 | 默认播放直接查询结果。服务器不加载上述分析模型。新增片段并重做视觉识别属于单独的离线分析流程，代码在 `pipeline/`。 |

Whisper 主权重 `model.bin` 的 SHA-256 为 `3e305921506d8872816023e4c273e75d2419fb89b24da97b4fe7bce14170d671`。所有语音文件摘要在 `config/whisper-small.sha256`。眼动 ONNX 的 SHA-256 为 `8b4fdc4e3da44733c9a82e7776b411e4a39f94e8e285aee0fc85a548a55f7d9f`。下载地址和推理运行库摘要见 `config/gaze-model.json`。

## 3. 启动与验收

```bash
.venv/bin/python tools/service_control.py start
curl -fsS http://127.0.0.1:8010/health
curl -fsS http://127.0.0.1:8010/api/videos | .venv/bin/python -c 'import json,sys; v=json.load(sys.stdin); assert len(v)==11 and all(c["available"] for c in v); print("11 clips ready")'
```

健康接口应显示 `profile=lightweight`、`answer_bank.ready=true` 和 `speech_available=true`。首次提问前 `speech_loaded=false`。答案库覆盖 11 段录像、9 个保存的事件、108 条按比赛恢复时机组织的答案，以及 24 个通用规则主题。部分录像没有确认的判罚事件。

在服务器本机打开 `http://localhost:8010`。在自己电脑上访问远程服务器时，可用 SSH 本地端口转发（将用户名与主机名改成自己的），然后打开 `http://localhost:15180`。

```bash
ssh -N -L 15180:127.0.0.1:8010 USER@HOST
```

1. 播放一段录像，进入 **Court guide** 后切换视频，再点 **Video only** 返回纯播放。此包每段录像提供一份 MP4，后端自动选择该播放源。
2. 在有事件的片段中点击时间轴标记，查看裁判证据和 **Rule example**。证据不足时，界面应说明判罚或罚球数量无法确定。
3. 开启麦克风，在事件后说 **How many free throws?**。系统应显示转写文本，并按说话开始时的事件作答。首次加载语音模型需要额外时间。
4. 在 **Eye tracking settings** 开启摄像头，完成个人校准与独立验证。验证通过后，注视单个球员可触发轮廓，转向空地后轮廓应消失。浏览器需要 localhost 或 HTTPS 以及摄像头、麦克风权限。
5. 加上 `?participant=P01` 后分别观看两种模式，几秒后切换或暂停。在下方导出表中检查相应参与者、视频和会话的两列播放秒数。

## 4. 数据位置与维护

- `frontend/src/`、`backend/` 为前后端源码，`frontend/dist/` 含当前生产页面。修改前端后，在已恢复浏览器资源的项目中使用 Node 22.12+，运行 `cd frontend && npm ci && npm run build`。
- `generated/catalog.json` 是片段目录，`generated/media/` 含 11 段 MP4 及海报。压缩包省略重复的 HLS 分段副本。
- `generated/events/` 和 `generated/gestures/` 保存事件与裁判动作，`generated/evidence/` 和 `generated/gesture-clips/` 保存证据，`generated/people-chunks/` 保存按视频时间切分的人物掩膜与轨迹。
- `generated/answers/` 保存答案库。修改事件或规则后执行 `.venv/bin/python tools/build_answer_library.py` 再启动。
- 新部署首次启动会建立自己的 SQLite 日志。观看时长与“页面可见但视频暂停”的停留时间分别统计。实验详情见 `VIEWING_METRICS.md`。

```bash
.venv/bin/python tools/service_control.py stop
.venv/bin/python tools/service_control.py status
.venv/bin/python tools/export_viewing_metrics.py --output generated/research/viewing-summary.csv
```

状态应显示 `running: false`。导出无需重新启动服务。需要多台设备直接访问时，请使用 HTTPS 反向代理，同时限制日志导出接口的访问权限。

## 5. 定位常见故障

| 现象 | 检查方法 |
|---|---|
| 启动提示答案库缺失或过期 | 确认在项目根目录，重新运行答案库生成命令。 |
| 能播放，但语音不可用 | 查看健康接口的 `speech_available` 和 `speech_error`，重新执行权重恢复，再用 `sha256sum -c config/whisper-small.sha256` 校验。 |
| 摄像头能打开，但不能选人 | 检查独立验证是否通过，以及浏览器能否访问 `/vendor/gaze/mobileone_s0_gaze.onnx`、Face Mesh 和 WASM 文件。窗口或坐姿改变后重新校准。 |
| 视频列表为空或视频打不开 | 核对解压目录层级、目录文件以及 11 个 MP4 的校验结果。 |
