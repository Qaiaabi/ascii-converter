from pathlib import Path

import pytest

from core.converter import convert_video


@pytest.fixture
def source_file(tmp_path):
    source = tmp_path / "source.mp4"
    source.write_bytes(b"placeholder")
    return source


@pytest.mark.parametrize("columns", [0, 19, 501, -1])
def test_rejects_invalid_density_before_starting_pipeline(source_file, tmp_path, columns):
    with pytest.raises(ValueError, match="density"):
        convert_video(source_file, tmp_path / "output.mp4", columns=columns)


@pytest.mark.parametrize("fps", [0, -1, 121])
def test_rejects_invalid_fps_before_starting_pipeline(source_file, tmp_path, fps):
    with pytest.raises(ValueError, match="FPS"):
        convert_video(source_file, tmp_path / "output.mp4", fps=fps)


def test_rejects_unknown_charset(source_file, tmp_path):
    with pytest.raises(ValueError, match="Character set"):
        convert_video(source_file, tmp_path / "output.mp4", charset_name="unknown")


def test_rejects_source_as_output(source_file):
    with pytest.raises(ValueError, match="tidak boleh sama"):
        convert_video(source_file, source_file)
