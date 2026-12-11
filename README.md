# 基于 MediaPipe 的深蹲计数与动作反馈系统

Python 综合课程设计，个人成员：白宗育（2413917），队伍名称：gulp。

## 启动

当前电脑已准备好项目 `.venv` 后，双击 **启动应用.cmd**。首次使用其他电脑时，安装 64 位 Python 3.11 或 3.12（须包含 Tcl/Tk），双击 **准备环境.cmd**，然后启动应用。联网安装使用清华 PyPI 镜像；模型已附带，样例视频已附带。

在 PowerShell 的项目目录也可运行：

```powershell
.\.venv\Scripts\python.exe main.py
.\.venv\Scripts\python.exe main.py --source video --input samples/side_squats.webm
.\.venv\Scripts\python.exe main.py --source demo
```

## 如何使用

1. 选择摄像头、视频文件或算法演示，设置目标次数。设备编号默认 0。
2. 点击开始。摄像头模式下侧身站立、全身入镜，保证髋、膝、踝可见；稳定站立后自动计数。
3. 暂停会中断当前未完成动作；继续时请重新站稳。达到目标后可以继续训练。
4. 点击结束并保存，切换历史记录页，选择会话查看分次记录，再导出 CSV。
5. 关闭窗口会结束会话并释放摄像头。保存失败时可以重试，或选择其他恢复目录；结果未保存前不会允许新建会话。

摄像头和视频模式通过 **MediaPipe Pose Landmarker Tasks** 检测关键点。算法演示使用明确标注的合成关键点，仅验证计数、交互和恢复，**不是视觉识别效果证据**。历史中的 `demo`、`video`、`camera` 分别标明来源。

第一版适用于单人侧身、固定机位、光线充足的徒手深蹲。不能保证正面、多人、严重遮挡和人物更换时仍可靠。所谓“有效”只表示达到配置中的幅度和时序规则；躯干提示是二维观测，不构成医疗或专业运动诊断。

## 计数规则

膝角在原始帧像素坐标计算，使用时间相关指数平滑。就绪站立要求至少160度、连续300毫秒；低于145度连续150毫秒开始动作；底部要求至多110度连续200毫秒；回升离开角为120度；回到稳定站立时最多记一次。达到底部且时长在0.8至12秒之间才计入有效次数。阈值见 `config/default.json`，修改前请保存原值。

无效关键点不推进连续停留计时，短暂缺失清零稳定计时；丢失超过250毫秒则中断候选并重新就绪。同一次动作锁定一侧。肩部不可见只关闭躯干提示，腿部不可靠则停止计数。

## 复现测试和视频分析

```powershell
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
.\.venv\Scripts\python.exe main.py --headless --source demo --output exports/demo.json
.\.venv\Scripts\python.exe main.py --headless --source video --input samples/side_squats.webm --output exports/sample_analysis.json --annotated exports/sample_annotated.mp4
```

`--annotated` 才会输出画面；默认只存 SQLite 明细。命令行视频分析逐帧处理，动作时长使用媒体时间戳。统计 JSON 中 `analysis_ms_*` 是采集与推理耗时，不是 GUI 显示帧率；`wall_seconds` 包含可选视频编码时间。未授权自录多用户数据时不编造泛化准确率。

测试覆盖：角度退化与宽高比、稳定时间边界、防重计、浅蹲、短暂缺失、长遮挡、暂停结束、时长提示、配置校验、SQLite事务与幂等、保存重试、异常输入、中文CSV及完整流水线。

## 项目结构

```text
main.py                 桌面与命令行入口
squat_app/config.py     配置加载与校验
squat_app/geometry.py   角度计算与平滑
squat_app/counter.py    独立计数状态机
squat_app/pose.py       MediaPipe适配
squat_app/source.py     摄像头、视频与合成演示输入
squat_app/pipeline.py   共用分析流水线
squat_app/storage.py    会话调度、事务、历史与导出
squat_app/app.py        Tkinter界面
squat_app/render.py     预览与显式标注视频导出
models/                 模型文件
samples/                公开授权样例视频
tests/                  自动化测试
tools/                  数据下载和验证工具
data/ logs/ exports/    本地运行结果
```

程序只在主线程更新 Tk 控件和写 SQLite。预览队列只保留最新帧；完成、错误和结束事件使用可靠队列。每次往返以会话ID和序号去重，计数摘要从明细计算。重启时将遗留运行会话标为异常结束，保留已有数据。

## 环境与数据

实际验证版本见 `requirements-lock.txt`、验证结果和提交报告；首选设计 Python 3.12，当前电脑使用已安装的 Python 3.11.8 完成验证。不要混用多个 OpenCV 发行包。应用目录需有写权限；实际项目默认数据位于 `data/training.sqlite3`。卸载或移动前保留该文件。

应用自身不上传画面，默认不保存原始帧。MediaPipe 的发行说明提到可能发送使用与性能指标，详见其 PyPI 隐私说明；请勿把本地推理理解为对所有第三方网络行为的保证。

常见故障：摄像头打不开时退出占用设备的程序、检查Windows相机权限，或改用视频；缺少模型时重新运行准备环境；无次数时按侧身引导站稳、改善光线；CSV保存失败时更换目录，原数据库不变。

## 原创与第三方来源

业务、界面、状态机、存储、验证工具和测试为本课程项目实现，未克隆或复制第三方成品系统。第三方库、模型和视频仅提供基础能力与样例。来源、作者、许可和SHA-256见 `assets_manifest.json` 和 `THIRD_PARTY_NOTICES.txt`。模型接口参考 Google AI Edge 官方文档。

项目文档和报告另存于上级“项目文档”与“交付材料”目录；最终按课程要求将报告、演示和分工合并到一份提交文档，不自动向课程平台发送。

## 本人录制演示

可先拍摄25至35秒本人深蹲原片，放到samples目录；运行“启动应用.cmd”，选择“视频文件”导入原片，在电脑前操作系统、现场识别并口播。交付材料中的“真人演示录制脚本_分段录制版”写明文件、按钮和录屏麦克风设置，成片约2分20秒；另附纯台词文本。开场说明使用本人预录素材，次数和判定以实际识别结果为准。

现有“真人录屏.cmd”是可选的窗口录屏辅助工具：先关闭普通应用，再双击启动；窗口获得焦点时按F8开始或停止，默认不自动录制，文件写入exports目录。该工具不收录麦克风；分段口播方案请使用新版脚本说明的录屏方式。公开视频仅作为技术验证，最终演示由本人后续录制。
