# Calibration Handoff 版本与打包交接

当前发布版本为 **0.0.2**。版本唯一来源是 `src/calibration_handoff/__init__.py` 中的 `__version__`。使用三段数字，例如 `0.0.2`。发布新版本时同步更新本文件的当前版本记录。重复打包同一版本时沿用原版本号。

## 每次打包

1. 用 `uv sync --frozen` 同步环境，再运行 `.venv\Scripts\python.exe -m pytest -q`。Hatch 从 `__version__` 读取包版本，保持 `pyproject.toml` 的动态版本配置。
2. 运行 `powershell -ExecutionPolicy Bypass -File .\scripts\build-exe.ps1`。交付 `dist\CalibrationHandoff-v<版本号>.exe`。脚本会核对安装包版本以及 Windows 文件版本、产品版本。四段数字资源的最后一位补零。
3. 把生成的 EXE 复制到独立空目录，启动并正常关闭。确认主窗口标题带 `v<版本号>`，同目录实际生成的 `app.log` 中启动、退出记录都含有 `[v<版本号>]`。测试启动会重置 INI 的发布选项，请保护用户已有的 INI 和日志。
4. 交付前确认版本一致，报告版本、EXE 路径及验证结果。版本不一致时先修正并重新打包。

## 日志

保持 `app.log` 的 UTF-8 追加模式。每条应用日志都应有版本标识，包括启动、退出、Qt 消息、后台任务及异常记录。打印到标准输出和标准错误的文本也要标注版本。禁止将明文密码或令牌写入日志。
