import json
import shutil
import subprocess
import wave
from dataclasses import dataclass, asdict
from pathlib import Path
from typing import Optional


@dataclass
class Segment:
    kind: str          # "line_audio" | "micro_pause" | "response_audio" | "tail_pause"
    duration_ms: int
    start_ms: int
    end_ms: int
    source_wav: Optional[str] = None


def build_timeline(
    scene: dict,
    resolved_branch: dict,
    line_wav: Optional[str] = None,
    response_wav: Optional[str] = None,
    default_line_ms: int = 2400,
    default_response_ms: int = 2600,
) -> list[Segment]:
    branch_data = resolved_branch["data"]
    micro_pause_ms = int(branch_data.get("micro_pause_ms", 400))
    tail_pause_ms = int(scene.get("tail_pause_ms", 800))

    raw_items = [
        ("line_audio", default_line_ms, line_wav),
        ("micro_pause", micro_pause_ms, None),
        ("response_audio", default_response_ms, response_wav),
        ("tail_pause", tail_pause_ms, None),
    ]

    cursor = 0
    segments: list[Segment] = []
    for kind, duration_ms, src in raw_items:
        duration_ms = max(0, int(duration_ms))
        if duration_ms == 0 and src is None:
            continue
        seg = Segment(
            kind=kind,
            duration_ms=duration_ms,
            start_ms=cursor,
            end_ms=cursor + duration_ms,
            source_wav=src,
        )
        segments.append(seg)
        cursor += duration_ms

    return segments


def _probe_duration_ms(wav_path: Path) -> int:
    with wave.open(str(wav_path), "rb") as wf:
        frames = wf.getnframes()
        rate = wf.getframerate()
        return int(round((frames / rate) * 1000))


def _write_silence_wav(path: Path, duration_ms: int, sample_rate: int = 48000) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    frames = int(round((duration_ms / 1000.0) * sample_rate))
    with wave.open(str(path), "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)  # pcm_s16le
        wf.setframerate(sample_rate)
        wf.writeframes(b"\x00\x00" * frames)
    return path


def _concat_wavs(part_wavs: list[Path], output_wav: Path) -> None:
    output_wav.parent.mkdir(parents=True, exist_ok=True)
    with wave.open(str(part_wavs[0]), "rb") as first:
        params = first.getparams()

    with wave.open(str(output_wav), "wb") as out:
        out.setparams(params)
        for p in part_wavs:
            with wave.open(str(p), "rb") as wf:
                if wf.getparams()[:3] != params[:3]:
                    raise ValueError(f"WAV format mismatch in {p}: {wf.getparams()} vs {params}")
                out.writeframes(wf.readframes(wf.getnframes()))


def render_timeline_wav(
    segments: list[Segment],
    output_wav: Path,
    sample_rate: int = 48000,
) -> Path:
    output_wav.parent.mkdir(parents=True, exist_ok=True)
    temp_dir = output_wav.parent / "_parts"
    temp_dir.mkdir(parents=True, exist_ok=True)

    part_wavs: list[Path] = []
    for idx, seg in enumerate(segments):
        if seg.source_wav and Path(seg.source_wav).exists():
            src_path = Path(seg.source_wav)
            norm_path = temp_dir / f"part_{idx:02d}.wav"
            if shutil.which("ffmpeg") and src_path.suffix.lower() != ".wav":
                cmd = [
                    "ffmpeg", "-y",
                    "-i", str(src_path),
                    "-ac", "1",
                    "-ar", str(sample_rate),
                    "-c:a", "pcm_s16le",
                    str(norm_path),
                ]
                proc = subprocess.run(cmd, capture_output=True, text=True)
                if proc.returncode != 0:
                    raise RuntimeError(f"ffmpeg normalize failed for {src_path}:\n{proc.stderr}")
            else:
                shutil.copyfile(src_path, norm_path)
            seg.duration_ms = _probe_duration_ms(norm_path)
            part_wavs.append(norm_path)
        else:
            sil_path = temp_dir / f"part_{idx:02d}_silence.wav"
            _write_silence_wav(sil_path, seg.duration_ms, sample_rate=sample_rate)
            part_wavs.append(sil_path)

    cursor = 0
    for seg in segments:
        seg.start_ms = cursor
        seg.end_ms = cursor + seg.duration_ms
        cursor += seg.duration_ms

    _concat_wavs(part_wavs, output_wav)
    return output_wav


def export_manifest(segments: list[Segment], selected_branch: str, out_json: Path) -> None:
    out_json.parent.mkdir(parents=True, exist_ok=True)
    payload = {
        "selected_branch": selected_branch,
        "total_duration_ms": segments[-1].end_ms if segments else 0,
        "segments": [asdict(s) for s in segments],
    }
    out_json.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
