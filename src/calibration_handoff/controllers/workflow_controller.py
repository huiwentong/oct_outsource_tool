from __future__ import annotations

import copy
import logging
from collections.abc import Callable, Iterable
from dataclasses import replace
from time import perf_counter
from typing import Any

from PySide6.QtCore import QObject, QRunnable, QThreadPool, QTimer, Signal, Slot

from calibration_handoff.models.domain import (
    AsyncStatus,
    ConnectionForm,
    ManifestContext,
    PageKey,
    RemoteOption,
    SelectedEntry,
    SubmitType,
    TaskOption,
    UploadResult,
)
from calibration_handoff.models.workflow import (
    WorkflowState,
    build_submission_dictionary,
    validate_connection,
    validate_content,
    validate_metadata,
)
from calibration_handoff.services import upload_check
from calibration_handoff.services.catalog_api import CatalogApiService
from calibration_handoff.services.ftp_service import FtpService, FtpServiceError, build_upload_plan
from calibration_handoff.services.settings_store import SavedSettings, SettingsStore


class WorkerSignals(QObject):
    succeeded = Signal(object)
    failed = Signal(str)
    completed = Signal()


class AsyncWorker(QRunnable):
    def __init__(self, function: Callable[[], Any]) -> None:
        super().__init__()
        self.function = function
        self.signals = WorkerSignals()

    @Slot()
    def run(self) -> None:
        task = getattr(self.function, "__qualname__", type(self.function).__name__)
        logging.debug("Starting %s", task)
        try:
            result = self.function()
        except Exception as exc:
            logging.exception("Background task failed: %s", task)
            self.signals.failed.emit(str(exc) or exc.__class__.__name__)
        else:
            logging.debug("Completed %s", task)
            self.signals.succeeded.emit(result)
        finally:
            self.signals.completed.emit()


def _merge_entries(
    current: Iterable[SelectedEntry],
    incoming: Iterable[SelectedEntry],
) -> tuple[SelectedEntry, ...]:
    entries = {entry.path: entry for entry in current}
    entries.update({entry.path: entry for entry in incoming})
    return tuple(entries.values())


class WorkflowController(QObject):
    state_changed = Signal(object)
    upload_check_failed = Signal(str)
    _upload_stage = Signal(str)

    def __init__(
        self,
        ftp_service: FtpService | None = None,
        catalog_api: CatalogApiService | None = None,
        settings_store: SettingsStore | None = None,
    ) -> None:
        super().__init__()
        self._ftp = ftp_service or FtpService()
        self._catalog = catalog_api or CatalogApiService()
        self._settings = settings_store or SettingsStore()
        self._saved = self._settings.load(reset_publish_options=True)
        self._state = WorkflowState(
            connection_form=self._saved.connection_form,
            comment=self._saved.comment,
            publish_options=(
                self._saved.publish_options
                if self._saved.submit_type is SubmitType.PUBLISH
                else {}
            ),
        )
        self._pool = QThreadPool(self)
        self._pool.setMaxThreadCount(3)
        self._workers: set[AsyncWorker] = set()
        self._entity_generation = 0
        self._task_generation = 0
        self._step_generation = 0
        self._restore_entity_name = ""
        self._restore_task_name = ""
        self._restore_submit_type: SubmitType | None = None
        self._save_timer = QTimer(self)
        self._save_timer.setSingleShot(True)
        self._save_timer.setInterval(700)
        self._save_timer.timeout.connect(self._save_settings)
        self.last_submission_dictionary: dict[str, Any] | None = None
        self._upload_stage.connect(self._set_upload_stage)

    @Slot(str)
    def _set_upload_stage(self, stage: str) -> None:
        if self._state.submission_status is AsyncStatus.LOADING:
            self._state.submission_stage = stage
            self._publish()

    @property
    def state(self) -> WorkflowState:
        return self._state

    def emit_current_state(self) -> None:
        self.state_changed.emit(copy.deepcopy(self._state))

    def _publish(self) -> None:
        self.state_changed.emit(copy.deepcopy(self._state))

    def _run(
        self,
        function: Callable[[], Any],
        on_success: Callable[[Any], None],
        on_error: Callable[[str], None],
    ) -> None:
        worker = AsyncWorker(function)

        def cleanup() -> None:
            self._workers.discard(worker)

        worker.signals.succeeded.connect(on_success)
        worker.signals.failed.connect(on_error)
        worker.signals.completed.connect(cleanup)
        self._workers.add(worker)
        self._pool.start(worker)

    def set_connection_field(self, field: str, value: str) -> None:
        self._state.connection_form = replace(
            self._state.connection_form,
            **{field: value},
        )
        if self._state.connection_status is AsyncStatus.ERROR:
            self._state.connection_status = AsyncStatus.IDLE
            self._state.connection_error = ""
        self._publish()

    def connect_ftp(self) -> None:
        validation_error = validate_connection(self._state.connection_form)
        if validation_error:
            self._state.connection_status = AsyncStatus.ERROR
            self._state.connection_error = validation_error
            self._publish()
            return

        self._state.connection_status = AsyncStatus.LOADING
        self._state.connection_error = ""
        self._publish()
        form = copy.copy(self._state.connection_form)

        def connect_all() -> Any:
            try:
                catalog_result = self._catalog.connect(form)
                self._ftp.connect(form)
                return catalog_result
            except Exception:
                self._catalog.disconnect()
                self._ftp.disconnect()
                raise

        def connected(result: Any) -> None:
            self._state.connection_status = AsyncStatus.SUCCESS
            self._state.connection_confirmed = True
            self._state.projects = result.projects
            if not result.projects:
                self._state.connection_status = AsyncStatus.ERROR
                self._state.connection_error = (
                    "API 登录成功，但当前账号没有可用的 Project 权限"
                )
                self._publish()
                return
            self._state.active_page = PageKey.METADATA
            self._publish()
            self._start_saved_selection_restore()

        def failed(message: str) -> None:
            self._state.connection_status = AsyncStatus.ERROR
            self._state.connection_error = message
            self._publish()

        self._run(connect_all, connected, failed)

    def set_project(self, project: RemoteOption | None) -> None:
        if project == self._state.project:
            return
        self._entity_generation += 1
        generation = self._entity_generation
        self._task_generation += 1
        self._step_generation += 1
        self._state.project = project
        self._state.entity = None
        self._state.task = None
        self._state.submit_type = None
        self._state.entities = ()
        self._state.tasks = ()
        self._state.entities_error = ""
        self._state.tasks_error = ""
        self._state.tasks_status = AsyncStatus.IDLE
        self._state.step_status = AsyncStatus.IDLE
        self._state.step_error = ""
        self._state.entities_status = AsyncStatus.IDLE
        self._state.publish_options = {}

        if project is None:
            self._publish()
            return

        self._state.entities_status = AsyncStatus.LOADING
        self._publish()

        def loaded(options: Any) -> None:
            if generation != self._entity_generation:
                return
            self._state.entities = tuple(options)
            self._state.entities_status = AsyncStatus.SUCCESS
            self._publish()
            restore_name = self._restore_entity_name
            self._restore_entity_name = ""
            if restore_name:
                entity = next(
                    (item for item in self._state.entities if item.name == restore_name),
                    None,
                )
                if entity is not None:
                    self.set_entity(entity)
                else:
                    self._restore_task_name = ""
                    self._restore_submit_type = None

        def failed(message: str) -> None:
            if generation != self._entity_generation:
                return
            self._state.entities_status = AsyncStatus.ERROR
            self._state.entities_error = message
            self._publish()

        self._run(lambda: self._catalog.list_entities(project.name), loaded, failed)

    def set_entity(self, entity: RemoteOption | None) -> None:
        if entity == self._state.entity:
            return
        self._task_generation += 1
        generation = self._task_generation
        self._step_generation += 1
        self._state.entity = entity
        self._state.task = None
        self._state.submit_type = None
        self._state.tasks = ()
        self._state.tasks_error = ""
        self._state.tasks_status = AsyncStatus.IDLE
        self._state.step_status = AsyncStatus.IDLE
        self._state.step_error = ""
        self._state.publish_options = {}

        project = self._state.project
        if entity is None or project is None:
            self._publish()
            return

        self._state.tasks_status = AsyncStatus.LOADING
        self._publish()

        def loaded(options: Any) -> None:
            if generation != self._task_generation:
                return
            self._state.tasks = tuple(options)
            self._state.tasks_status = AsyncStatus.SUCCESS
            self._publish()
            restore_name = self._restore_task_name
            self._restore_task_name = ""
            if restore_name:
                task = next(
                    (item for item in self._state.tasks if item.name == restore_name),
                    None,
                )
                if task is not None:
                    self._restore_submit_type = self._saved.submit_type
                    self.set_task(task)
                else:
                    self._restore_submit_type = None

        def failed(message: str) -> None:
            if generation != self._task_generation:
                return
            self._state.tasks_status = AsyncStatus.ERROR
            self._state.tasks_error = message
            self._publish()

        self._run(
            lambda: self._catalog.list_tasks(project.name, entity.name),
            loaded,
            failed,
        )

    def set_task(self, task: TaskOption | None) -> None:
        restore_submit_type = self._restore_submit_type
        self._restore_submit_type = None
        self._step_generation += 1
        generation = self._step_generation
        self._state.task = (
            replace(task, step="", step_source="api") if task is not None else None
        )
        self._state.step_status = (
            AsyncStatus.LOADING if task is not None else AsyncStatus.IDLE
        )
        self._state.step_error = ""
        self._state.publish_options = {}
        self._state.submission_status = AsyncStatus.IDLE
        self._state.submission_error = ""
        self._state.result_directory = None
        self._publish()

        project = self._state.project
        entity = self._state.entity
        if task is None or project is None or entity is None:
            return

        def loaded(step: Any) -> None:
            if generation != self._step_generation:
                return
            if self._state.task is None or self._state.task.path != task.path:
                return
            self._state.task = replace(
                self._state.task,
                step=str(step),
                step_source="api",
            )
            self._state.step_status = AsyncStatus.SUCCESS
            if restore_submit_type is not None:
                self._state.submit_type = restore_submit_type
                self._state.publish_options = (
                    copy.deepcopy(self._saved.publish_options)
                    if restore_submit_type is SubmitType.PUBLISH
                    else {}
                )
            self._publish()

        def failed(message: str) -> None:
            if generation != self._step_generation:
                return
            self._state.step_status = AsyncStatus.ERROR
            self._state.step_error = message
            self._publish()

        self._run(
            lambda: self._catalog.get_task_step(
                project.name,
                entity.name,
                task.name,
            ),
            loaded,
            failed,
        )

    def set_submit_type(self, submit_type: SubmitType | None) -> None:
        self._state.submit_type = submit_type
        if submit_type is SubmitType.DAILY:
            self._state.publish_options = {}
        self._state.submission_status = AsyncStatus.IDLE
        self._state.submission_error = ""
        self._state.result_directory = None
        self._publish()
        self._save_settings()

    def go_to_publish(self) -> None:
        error = validate_metadata(self._state)
        if error:
            self._state.step_error = error
            self._publish()
            return
        self._state.active_page = PageKey.PUBLISH
        self._publish()
        self._save_settings()

    def go_to_metadata(self) -> None:
        self._state.active_page = PageKey.METADATA
        self._publish()

    def set_comment(self, comment: str) -> None:
        self._state.comment = comment
        self._publish()
        self._save_timer.start()

    def add_upload_files(self, entries: Iterable[SelectedEntry]) -> None:
        self._state.upload_files = _merge_entries(
            self._state.upload_files,
            entries,
        )
        self._reset_submission_result()
        self._publish()

    def add_previews(self, entries: Iterable[SelectedEntry]) -> None:
        self._state.previews = _merge_entries(self._state.previews, entries)
        self._reset_submission_result()
        self._publish()

    def remove_upload_file(self, path: str) -> None:
        self._state.upload_files = tuple(
            entry for entry in self._state.upload_files if entry.path != path
        )
        self._reset_submission_result()
        self._publish()

    def remove_preview(self, path: str) -> None:
        self._state.previews = tuple(
            entry for entry in self._state.previews if entry.path != path
        )
        self._reset_submission_result()
        self._publish()

    def set_publish_options(self, options: dict[str, Any]) -> None:
        self._state.publish_options = copy.deepcopy(options)
        self._publish()
        self._save_timer.start()

    def submit(self) -> None:
        if self._state.submission_status is AsyncStatus.LOADING:
            return
        validation_error = validate_content(self._state)
        if validation_error:
            self._state.submission_status = AsyncStatus.ERROR
            self._state.submission_error = validation_error
            self._publish()
            return

        try:
            dictionary = build_submission_dictionary(self._state)
        except ValueError as exc:
            logging.exception("Could not build submission")
            self._state.submission_status = AsyncStatus.ERROR
            self._state.submission_error = str(exc)
            self._publish()
            return

        self.last_submission_dictionary = dictionary
        self._state.submission_status = AsyncStatus.LOADING
        self._state.submission_stage = "正在检查…"
        self._state.submission_error = ""
        self._state.result_directory = None
        self._state.uploaded_file_count = 0
        self._publish()

        upload_files = copy.copy(self._state.upload_files)
        previews = copy.copy(self._state.previews)

        def check_and_upload() -> UploadResult | str:
            checked = copy.deepcopy(dictionary)
            publish = checked["submit_type"] == SubmitType.PUBLISH.value
            try:
                started = perf_counter()
                problem = upload_check.check_required_fields(checked)
                logging.info("Required fields %s in %.3fs", "failed" if problem else "passed",
                             perf_counter() - started)
                if problem:
                    return problem
                self._upload_stage.emit("正在扫描文件…")
                plan = build_upload_plan(upload_files, previews)
                self._upload_stage.emit("正在核对文件…")
                started = perf_counter()
                problem = upload_check.check_before_upload(checked, upload_plan=plan)
                logging.info("Upload check %s in %.3fs", "failed" if problem else "passed",
                             perf_counter() - started)
                if problem is not None and not isinstance(problem, str):
                    raise TypeError("check_before_upload must return str or None")
            except (FtpServiceError, OSError) as exc:
                logging.exception("Could not prepare upload")
                return str(exc)
            except Exception:
                logging.exception("Upload pre-check crashed")
                return "上传前检查程序发生异常，已中止上传。请查看 app.log 中的错误堆栈。"
            if problem:
                return problem

            self._upload_stage.emit("正在上传…")
            return self._ftp.upload(
                dictionary["ftp"]["username"],
                dictionary["entity"],
                dictionary["step"],
                upload_files,
                previews,
                ManifestContext(
                    project=dictionary["project"],
                    entity_name=dictionary["entity"],
                    task_step=dictionary["step"],
                    task_name=dictionary["task_name"],
                    comment=dictionary["comment"],
                    publish_options=checked["publish_options"] if publish else {},
                ),
                upload_plan=plan,
            )

        def failed(message: str) -> None:
            self._state.submission_status = AsyncStatus.ERROR
            self._state.submission_error = message
            self._publish()

        def finished(result: UploadResult | str) -> None:
            if isinstance(result, str):
                failed(result)
                self.upload_check_failed.emit(result)
                return
            self._state.submission_status = AsyncStatus.SUCCESS
            self._state.result_directory = result.remote_directory
            self._state.uploaded_file_count = len(result.files)
            self._publish()
            self._save_settings()

        self._run(check_and_upload, finished, failed)

    def reset_session(self) -> None:
        self._entity_generation += 1
        self._task_generation += 1
        self._step_generation += 1
        self._catalog.disconnect()
        self._ftp.disconnect()
        self._state = WorkflowState()
        self.last_submission_dictionary = None
        self._publish()

    def shutdown(self) -> None:
        self._save_settings()
        self._pool.waitForDone(5000)
        self._catalog.disconnect()
        self._ftp.disconnect()

    def _reset_submission_result(self) -> None:
        self._state.submission_status = AsyncStatus.IDLE
        self._state.submission_error = ""
        self._state.result_directory = None
        self._state.uploaded_file_count = 0

    def _start_saved_selection_restore(self) -> None:
        saved = self._saved
        if not saved.project:
            return
        project = next(
            (item for item in self._state.projects if item.name == saved.project),
            None,
        )
        if project is None:
            return
        self._restore_entity_name = saved.entity
        self._restore_task_name = saved.task
        self._restore_submit_type = saved.submit_type
        self.set_project(project)

    def _save_settings(self) -> None:
        saved = SavedSettings(
            connection_form=self._state.connection_form,
            project=(
                self._state.project.name if self._state.project else self._saved.project
            ),
            entity=(
                self._state.entity.name if self._state.entity else self._saved.entity
            ),
            task=self._state.task.name if self._state.task else self._saved.task,
            submit_type=self._state.submit_type or self._saved.submit_type,
            comment=self._state.comment,
            publish_options=(
                copy.deepcopy(self._state.publish_options)
                if self._state.submit_type is SubmitType.PUBLISH
                else {}
            ),
        )
        try:
            self._settings.save(saved)
        except OSError:
            logging.exception("Could not save settings to %s", self._settings.path)
            return
        self._saved = saved
