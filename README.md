# Calibration Handoff

外包人员校准资料上传工具。桌面界面使用 Python 3.11 + PySide6，依赖与运行环境由 `uv` 管理。

## 功能

- FTP 地址、端口、用户名、密码连接。
- 自动优先使用显式 FTPS，并兼容服务器要求的 TLS 会话复用；普通 FTP 服务器会自动回退。
- 按顺序选择 Project、Entity、Task name、Submit type。
- 使用 FTP 地址的 `8001` 端口调用权限与任务 API。
- 从 `/all_available_fields` 读取 Project 和 Entity。
- 从 `/query_sg_tasks` 的 `task["content"]` 读取 Task name。
- 选择 Task 后通过 `/query_sg_entity_task` 获取实际的 `step`。
- 选择上传文件、上传文件夹和 MOV/MP4 Preview。
- Submit type 为 `Daily` 时 Upload files 可以为空，Publish options 自动禁用；`Publish` 时 Upload files 必填。
- 最终素材上传到 `/{用户名}/{entity}/{step}/`。
- 全部素材上传完成后，在相同目录最后上传 `{task_name}_manifest.json`。
- `Publish options` 为可按 `step` 注册独立组件的扩展容器。
- 自动将最近填写的信息保存到程序根目录的 `calibration_handoff.ini`，下次启动自动填入。

## API 数据流

API 基础地址由连接页的 FTP 地址自动生成：

```text
http://{FTP地址}:8001
```

连接时调用：

1. `POST /auth/token`，请求体为 `{"vendor": 用户名, "passwd": 密码}`。
2. `GET /all_available_fields`，使用响应头 `token` 鉴权。
3. `GET /query_sg_tasks?project=...&entity=...`。
4. `POST /query_sg_entity_task`，从返回列表第二项的 `task["step"]` 获取 Step。

## 上次填写信息

程序会在以下时机保存配置：

- 进入上传页、提交完成或关闭程序时。
- Comment 和 Publish options 修改后自动保存。
- Submit type 修改后立即保存。

下次启动时自动填入 FTP 信息和 Comment。连接成功后，程序会按保存的 Project、Entity、Task 顺序自动恢复，并恢复 Submit type 和 Publish options。FTP 密码使用当前 Windows 用户的 DPAPI 加密保存，INI 中不会出现明文密码。

## Manifest

上传完成后生成的 `{task_name}_manifest.json` 包含：

- `upload_files`：普通素材相对目标目录的实际上传路径。
- `previews`：Preview 相对目标目录的实际上传路径。
- `publish_options`：Publish type 的配置；Daily 时为空对象。
- `entity_name`、`type`、`task_step`、`task_name`、`project`、`comment`。

文件夹上传会保留子目录结构，因此清单中的路径可能形如 `Textures/albedo.exr`。Daily 没有普通素材时，`upload_files` 为 `[]`。

Publish 提交时，当前环节中以 `_file` 结尾的单文件字段和以 `_files` 结尾的文件列表逐项检查。可填写已选素材的本地绝对路径或包含所选文件夹名称的上传相对路径。仅加入 Previews 的文件不能作为素材引用。同名文件建议填写本地绝对路径，以便对应 FTP 自动改名后的文件。清单中的这些字段与 `upload_files` 使用相同的相对路径。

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

输出文件为 `dist\CalibrationHandoff-v<版本号>.exe`，采用单文件无控制台模式。版本统一读取 `src/calibration_handoff/__init__.py` 中的 `__version__`，同步显示在窗口标题、Windows 文件属性和运行日志中。发布流程见 [agent.md](agent.md)。

## 诊断日志

打包后，程序在 exe 同级目录追加写入 `app.log`。源码运行时，日志位于项目根目录。如果该目录不可写，日志会保存到 `%TEMP%\CalibrationHandoff\app.log`。

日志使用 UTF-8，包含启动和退出记录、`print`、标准错误、DEBUG 及以上级别的日志、Qt 消息和异常堆栈。排查时可从最近一条 `Application started` 开始查看。转发日志前请检查是否包含敏感信息。日志不会自动清空，关闭程序后可按需归档或删除。

## 目录结构

```text
src/calibration_handoff/
  models/       纯工作流模型、校验和提交字典
  services/     API、FTP 上传和 INI 配置持久化
  controllers/  模型与界面之间的异步协调
  views/        PySide6 页面和可复用组件
tests/          模型、API、FTP、配置恢复和界面测试
```
