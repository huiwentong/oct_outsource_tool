from __future__ import annotations

import os
from dataclasses import dataclass, field

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import pytest
from PySide6.QtWidgets import QApplication, QCheckBox, QLineEdit, QSpinBox

from calibration_handoff.services.upload_check import check_before_upload
from calibration_handoff.views.pages.publish_page import PublishPage
from calibration_handoff.views.widgets.publish_options import (
    PUBLISH_OPTION_COMPONENTS,
    OptionDictWidget,
)


@dataclass
class ExampleOptions:
    count: int = 4
    settings: dict[str, object] = field(default_factory=dict)
    extra: dict = field(default_factory=lambda: {"enabled": True})


@pytest.mark.parametrize("step", ["blk", "ani"])
def test_split_task_checkbox(step, tmp_path):
    app = QApplication.instance() or QApplication([])
    scene = tmp_path / "hero.ma"
    scene.touch()
    page = PublishPage()
    changes = []
    page.options_host.bind(step, {}, changes.append)
    checkbox = page.options_host.findChild(QCheckBox, "optionBool")
    assert not checkbox.isChecked()
    page.options_host.findChild(QLineEdit, "optionPath").setText(str(scene))
    for expected in (False, True, False):
        if checkbox.isChecked() != expected:
            checkbox.click()
        data = dict(step=step, submit_type="publish", comment="ready",
                    upload_files=[str(scene)], publish_options=changes[-1])
        assert check_before_upload(data) is None
        assert data["publish_options"]["ma_file"] == "hero.ma"
        assert data["publish_options"]["is_split_task"] is expected
    page.close()
    app.processEvents()


def test_integer_and_dictionary_inputs(monkeypatch):
    app = QApplication.instance() or QApplication([])
    monkeypatch.setitem(PUBLISH_OPTION_COMPONENTS, "example", ExampleOptions)
    page = PublishPage()
    changes = []
    submissions = []
    page.submit_requested.connect(lambda: submissions.append(changes[-1]))
    page.options_host.bind("example", {}, changes.append)
    spin = page.options_host.findChild(QSpinBox)
    assert spin.value() == 4
    spin.setValue(120)
    settings, extra = page.options_host.findChildren(OptionDictWidget)
    settings.editor.setPlainText('{"颜色": [1, 2, 3]}')
    for invalid in ("{", "[]"):
        extra.editor.setPlainText(invalid)
        assert extra.error.text()
        page.submit_button.click()
        assert not submissions
    extra.editor.clear()
    page.submit_button.click()
    assert submissions == [{"count": 120, "settings": {"颜色": [1, 2, 3]}, "extra": {}}]
    page.close()
    app.processEvents()
