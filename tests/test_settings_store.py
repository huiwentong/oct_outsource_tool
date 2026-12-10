from __future__ import annotations

from pathlib import Path

from calibration_handoff.models.domain import ConnectionForm, SubmitType
from calibration_handoff.services.settings_store import SavedSettings, SettingsStore


def test_default_path_is_program_root() -> None:
    project_root = Path(__file__).resolve().parents[1]
    assert SettingsStore.default_path() == project_root / "calibration_handoff.ini"


def test_settings_round_trip_and_password_is_not_plaintext(tmp_path: Path) -> None:
    path = tmp_path / "calibration_handoff.ini"
    store = SettingsStore(path)
    expected = SavedSettings(
        connection_form=ConnectionForm(
            host="192.168.20.211",
            port="21",
            username="hwt_test",
            password="123456",
        ),
        project="tdtest",
        entity="flower_a",
        task="model",
        submit_type=SubmitType.PUBLISH,
        comment="保持换行\n和第二行",
        publish_options={"color": "rec709"},
    )

    store.save(expected)
    raw = path.read_text(encoding="utf-8")
    assert "123456" not in raw
    assert "dpapi:" in raw
    assert store.load() == expected
