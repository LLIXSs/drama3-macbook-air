"""Local TTS on Apple silicon. Built with Fish Audio."""

import argparse
from array import array
import hashlib
import json
import math
import os
from pathlib import Path
import platform
import re
import signal
import subprocess
import sys
import tempfile
import time
import wave

CLI_SHA = "6f38f2e122c3600cafffa80d6f930292ed74ca2975a49603f9df80bba82adcba"
GGUF_SHA = "5cb86588eff6404f4482830cfd3d69713f27115c02530a29f772535262fb7826"
SMOKE_TEXT = "Hoy es un día tranquilo."
OPTIONS = (
    "--task", "tts", "--family", "fish_drama3", "--backend", "metal", "--mode", "offline",
    "--threads", "4", "--moe-disk-experts", "true", "--moe-pin-experts", "false",
    "--moe-expert-cache-size", "8", "--moe-cpu-expert-layers", "0",
    "--moe-disk-expert-read-threads", "4",
    "--session-option", "fish_drama3.context_length=1024",
    "--session-option", "fish_drama3.backbone_prefill_cache_mb=32",
    "--session-option", "fish_drama3.tower_prefill_cache_mb=32",
    "--session-option", "fish_drama3.codec_encoder_chunk_samples=65536",
    "--max-tokens", "224",
)


def verify(path, size, expected, label):
    if not path.is_file() or path.stat().st_size != size:
        raise ValueError(f"{label}: missing or wrong size (expected {size} bytes)")
    digest = hashlib.sha256()
    with path.open("rb") as src:
        for block in iter(lambda: src.read(2**20), b""):
            digest.update(block)
    if digest.hexdigest() != expected:
        raise ValueError(f"{label}: SHA-256 mismatch")


def short_text(raw):
    text = raw.strip()
    if not text or len(text) > 200 or not text.isprintable() or text.startswith("-"):
        raise ValueError("Use one plain line of 1–200 characters, without a leading dash")
    return text


def inspect_audio(path):
    with wave.open(str(path), "rb") as wav:
        rate, count = wav.getframerate(), wav.getnframes()
        if (wav.getnchannels(), wav.getsampwidth(), rate) != (1, 2, 44100):
            raise ValueError("Expected 44.1 kHz mono PCM16")
        samples = array("h", wav.readframes(count))
    if len(samples) != count or count < 0.3 * rate:
        raise ValueError("Truncated or very short output")
    rms = math.sqrt(sum(x * x for x in samples) / count) / 32768
    if rms < 0.005:
        raise ValueError("Output is nearly silent")
    return dict(audio_s=round(count / rate, 4), sample_rate_hz=rate, rms=round(rms, 5))


def metrics(log):
    fields = {}
    for key, label in (("peak_footprint", "peak memory footprint"),
                       ("peak_rss", "maximum resident set size")):
        match = re.search(r"^\s*(\d+)\s+" + label + r"\s*$", log, re.MULTILINE)
        if match:
            size = int(match[1])
            fields[key + "_bytes"] = size
            fields[key + "_gib"] = round(size / 2**30, 4)
    match = re.search(r'^custom_schema_output=(.+)$', log, re.MULTILINE)
    if match:
        data = json.loads(match[1]).get("data", {})
        if isinstance(data.get("reached_limit"), bool):
            fields["reached_limit"] = data["reached_limit"]
    return fields


def synthesize(cli, model, text, output):
    # A private working directory also isolates auxiliary files from the sources.
    with tempfile.TemporaryDirectory(dir=output.parent if output else None) as tmp:
        root = Path(tmp).resolve()
        audio = root / "audio.wav"
        cmd = ["/usr/bin/time", "-l", str(cli), *OPTIONS, "--model", str(model),
               "--text", text, "--out", str(audio)]
        env = {"PATH": "/usr/bin:/bin", "LC_ALL": "C", "HF_HUB_OFFLINE": "1",
               "HOME": str(root), "TMPDIR": str(root)}
        start = time.monotonic()
        with subprocess.Popen(cmd, cwd=root, env=env, stdin=subprocess.DEVNULL,
                              stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                              start_new_session=True) as proc:
            try:
                raw = proc.communicate(timeout=480)[0]
            except (subprocess.TimeoutExpired, KeyboardInterrupt):
                # Stop the measured CLI as well as its time(1) parent.
                try:
                    os.killpg(proc.pid, signal.SIGKILL)
                except ProcessLookupError:
                    pass
                proc.wait()
                raise
        elapsed = time.monotonic() - start
        log = raw.decode("utf-8", errors="replace")
        if proc.returncode:
            if "Insufficient Memory" in log or "OutOfMemory" in log:
                raise ValueError("Insufficient Metal memory. Close heavy tasks before retrying")
            raise ValueError(f"Engine failed (status {proc.returncode}). Check Metal and macOS permissions")
        result = metrics(log)
        result.update(inspect_audio(audio))
        result.update(elapsed_s=round(elapsed, 3), rtf=round(elapsed / result["audio_s"], 2))
        if output:
            audio.chmod(0o600)
            os.link(audio, output)  # Same volume, atomic, never overwrite an existing file.
        return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cli", type=Path, required=True, help="audio.cpp v0.9.6 macOS arm64 Metal CLI")
    parser.add_argument("--model", type=Path, required=True, help="Jmica V2 Q8_0 / Q2_K GGUF")
    action = parser.add_mutually_exclusive_group(required=True)
    action.add_argument("--check", action="store_true", help="only verify inputs")
    action.add_argument("--smoke", action="store_true", help="use a neutral Spanish sentence")
    action.add_argument("--stdin", action="store_true", help="read one non-sensitive line from stdin")
    parser.add_argument("--out", type=Path, help="new WAV file (omit to discard audio)")
    args = parser.parse_args()
    if platform.system() != "Darwin" or platform.machine() != "arm64":
        parser.error("Run with native arm64 Python on macOS")
    if args.out and (args.check or args.out.suffix.lower() != ".wav"
                     or not args.out.parent.is_dir() or os.path.lexists(args.out)):
        parser.error("--out requires a new .wav path in an existing folder and a synthesis mode")
    text = short_text(sys.stdin.readline(202)) if args.stdin else SMOKE_TEXT
    cli, model = args.cli.resolve(), args.model.resolve()
    verify(cli, 42_465_536, CLI_SHA, "CLI")
    if not os.access(cli, os.X_OK):
        raise ValueError("CLI is not executable")
    verify(model, 17_053_647_360, GGUF_SHA, "GGUF")
    if args.check:
        print("CLI and GGUF verified (size + SHA-256)")
        return
    result = synthesize(cli, model, text, args.out)
    print(json.dumps(result, sort_keys=True))
    if result.get("reached_limit"):
        print("Token limit reached. Try a shorter sentence.", file=sys.stderr)


if __name__ == "__main__":
    try:
        main()
    except subprocess.TimeoutExpired:
        sys.exit("Synthesis exceeded 480 seconds")
    except (OSError, ValueError, wave.Error, EOFError) as exc:
        sys.exit(str(exc) if isinstance(exc, ValueError) else "Check input files, WAV format and permissions")
