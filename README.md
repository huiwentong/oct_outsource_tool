# Calibration Handoff

外包人员校准资料上传工具。桌面界面使用 Python 3.11 + PySide6，依赖与运行环境由 `uv` 管理。

## 功能

- FTP 地址、端口、用户名、密码连接。
- 按顺序选择 Project、Entity、Task name、Submit type。
- 从 FTP 目录自动读取层级：`Project/Entity/Task`。
- 通过任务目录内的 `_task.json` 或 `task.json` 识别 `step`。
- 选择上传文件、上传文件夹和 MOV/MP4 Preview。
- 最终素材上传到 `/{用户名}/{entity}/{step}/`。
- `Publish options` 为可按 `step` 注册独立组件的扩展容器。

任务清单示例：

```json
{
  "step": "animation"
}
```

若任务目录没有清单，工具以任务目录名作为 `step`，界面会明确显示识别来源。

## 开发运行

```powershell
uv sync
uv run calibration-handoff
```

也可以运行：

```powershell
uv run python -m calibration_handoff
```

## 测试

```powershell
uv run pytest
```

## 打包为单文件 EXE

```powershell
uv sync
powershell -ExecutionPolicy Bypass -File .\scripts\build-exe.ps1
```

输出文件为 `dist\CalibrationHandoff.exe`。这是 PyInstaller one-file/windowed 构建，不显示控制台窗口。

## 目录结构

```text
src/calibration_handoff/
  models/       纯工作流模型、校验和提交字典
  services/     FTP 连接、目录发现、上传
  controllers/  模型与界面之间的异步协调
  views/        PySide6 页面和可复用组件
tests/          模型与 FTP 集成测试
```
