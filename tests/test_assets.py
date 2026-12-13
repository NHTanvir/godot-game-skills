import io
import struct
import wave
import zlib

import make_placeholder
import pytest
import sfx


def decode(data):
    assert data[:8] == b"\x89PNG\r\n\x1a\n"
    chunks, i = {}, 8
    while i < len(data):
        size = struct.unpack(">I", data[i : i + 4])[0]
        kind, body = data[i + 4 : i + 8], data[i + 8 : i + 8 + size]
        assert struct.unpack(">I", data[i + 8 + size : i + 12 + size])[0] == zlib.crc32(kind + body)
        chunks[kind] = body
        i += 12 + size
    return struct.unpack(">IIBB", chunks[b"IHDR"][:10]), zlib.decompress(chunks[b"IDAT"])


def test_png_is_valid_and_has_the_right_size(tmp_path):
    out = tmp_path / "art/p.png"
    assert (
        make_placeholder.main(["sprite", str(out), "--size", "32x48", "--color", "#102030", "--label", "P1"])
        == 0
    )
    header, rows = decode(out.read_bytes())
    assert header == (32, 48, 8, 6)
    assert len(rows) == 48 * (1 + 32 * 4)
    assert bytes((16, 32, 48, 255)) in rows and bytes((255, 255, 255, 255)) in rows  # body and label


def test_label_that_does_not_fit_is_left_out_and_said(tmp_path, capsys):
    assert make_placeholder.main(["ui", str(tmp_path / "a.png"), "--size", "8", "--label", "LONG TEXT"]) == 0
    assert "does not fit" in capsys.readouterr().err


@pytest.mark.parametrize(
    "args",
    [
        ["a.gif"],
        ["a.png", "--size", "0"],
        ["a.png", "--size", "99999"],
        ["a.png", "--color", "red"],
        ["a.png", "--label", "é"],
    ],
)
def test_bad_placeholder_options(args, tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    with pytest.raises(SystemExit) as error:
        make_placeholder.main(["tile", *args])
    assert error.value.code == 2 and not list(tmp_path.iterdir())


@pytest.mark.parametrize("tool, args", [(make_placeholder, ["tile", "x.png"]), (sfx, ["hit", "x.wav"])])
def test_existing_files_are_kept_without_force(tool, args, tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    (tmp_path / args[1]).write_bytes(b"mine")
    with pytest.raises(SystemExit):
        tool.main(args)
    assert (tmp_path / args[1]).read_bytes() == b"mine"
    assert tool.main([*args, "--force"]) == 0


@pytest.mark.parametrize("name", sorted(sfx.PRESETS))
def test_sound_length_level_and_seed(name):
    sound = sfx.PRESETS[name]
    data = sfx.wav(sfx.samples(sound))
    with wave.open(io.BytesIO(data)) as file:
        assert (file.getnchannels(), file.getsampwidth(), file.getframerate()) == (1, 2, 44100)
        assert file.getnframes() == round((sound.attack + sound.hold + sound.decay) * 44100)
        frames = file.readframes(file.getnframes())
    assert len(data) == 44 + len(frames)
    values = struct.unpack(f"<{len(frames) // 2}h", frames)
    assert 8000 < max(map(abs, values)) <= 16384  # audible, at half volume
    assert abs(values[-1]) < 200  # ends quietly, without a click
    again = [sfx.samples(sfx.vary(sound, 7), seed=7) for _ in range(2)]
    assert again[0] == again[1] != sfx.samples(sound)
