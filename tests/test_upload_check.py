from pathlib import Path

import pytest

from calibration_handoff.services.upload_check import check_before_upload, check_publish_files


def test_mod_extra_folder_expands_only_planned_files(tmp_path):
    root = tmp_path / "maya"
    folder = root / "sourceimages_model"
    nested = folder / "sub"
    nested.mkdir(parents=True)
    (nested / "a.jpg").touch()
    (folder / "b.jpg").touch()
    (root / "hero.ma").touch()
    (root / "sourceimages_model_old").mkdir()
    (root / "sourceimages_model_old" / "other.jpg").touch()
    (root / "empty").mkdir()
    data = dict(step="mod", submit_type="publish", upload_files=[str(root)],
                publish_options=dict(ma_file="maya/hero.ma", zb_file="maya/hero.ma"))
    for path in [str(folder), r"maya\sourceimages_model"]:
        data["publish_options"]["extra_files"] = [path, str(folder / "b.jpg")]
        assert check_publish_files(data) is None
        assert data["publish_options"]["extra_files"] == [
            "maya/sourceimages_model/b.jpg", "maya/sourceimages_model/sub/a.jpg",
        ]
    for invalid in (tmp_path, root / "empty"):
        data["publish_options"]["extra_files"] = [str(invalid)]
        assert "extra_files[0]" in check_publish_files(data)
    data["publish_options"]["ma_file"] = str(folder)
    assert "ma_file" in check_publish_files(data)


@pytest.mark.parametrize("step,field", [
    ("mod", "extra_files"), ("tex", "src_tex_files"), ("rig", "submit_picker_files"),
    ("fur", None), ("lay", None),
])
def test_step_files(tmp_path: Path, step, field):
    folder = tmp_path / "素材"
    folder.mkdir()
    scene = folder / "hero.ma"
    scene.touch()
    extra = folder / "extra.png"
    extra.touch()
    options = {"ma_file": str(scene)}
    if field:
        options[field] = [r"素材\extra.png"]
    if step == "tex":
        options["turntable_frame_step"] = 4
    if step == "mod":
        options["zb_file"] = "素材/hero.ma"
    data = dict(step=step, submit_type="publish", comment="ready",
                publish_options=options, upload_files=[str(folder)])
    assert check_publish_files(data) is None
    result = data["publish_options"]
    assert result["ma_file"] == "素材/hero.ma"
    if field:
        assert result[field] == ["素材/extra.png"]
        result[field].append("missing.png")
        assert field in check_before_upload(data)
    else:
        result["ma_file"] = "missing.ma"
        assert "ma_file" in check_before_upload(data)
    if step == "tex":
        assert result["turntable_frame_step"] == 4


def test_unselected_file_is_not_matched_by_basename(tmp_path):
    scene = tmp_path / "hero.ma"
    scene.touch()
    other = tmp_path / "other" / "hero.ma"
    other.parent.mkdir()
    other.touch()
    data = dict(step="fur", submit_type="publish", comment="ready",
                publish_options={"ma_file": str(other)}, upload_files=[str(scene)],
                previews=[str(other)])
    assert "upload_files" in check_before_upload(data)
    data["submit_type"] = "daily"
    assert check_before_upload(data) is None


def test_mapped_drive_fallback_resolves_only_unmatched_input(tmp_path, monkeypatch):
    scene = tmp_path / "hero.ma"
    scene.touch()
    mapped = tmp_path / "mapped" / scene.name
    from calibration_handoff.services.ftp_service import PlannedUpload
    from pathlib import PurePosixPath

    plan = [(PlannedUpload(scene, PurePosixPath(scene.name), "upload"), scene.name)]
    calls = []

    def resolve(path):
        calls.append(path)
        assert path == mapped
        return scene

    monkeypatch.setattr(Path, "resolve", resolve)
    data = dict(step="fur", submit_type="publish", publish_options={"ma_file": str(mapped)})
    assert check_publish_files(data, upload_plan=plan) is None
    assert data["publish_options"]["ma_file"] == scene.name
    assert calls == [mapped]
