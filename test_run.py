"""Fast offline checks. No model or native engine required."""

import hashlib
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
import wave

import run


def write_pcm(path, amplitude):
    with wave.open(str(path), "wb") as wav:
        wav.setparams((1, 2, 44100, 0, "NONE", ""))
        wav.writeframes(amplitude.to_bytes(2, "little") * 22050)


class LocalTests(unittest.TestCase):
    def test_integrity(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "input"
            path.write_bytes(b"abc")
            expected = hashlib.sha256(b"abc").hexdigest()
            run.verify(path, 3, expected, "test")
            path.write_bytes(b"xyz")
            with self.assertRaises(ValueError):
                run.verify(path, 3, expected, "test")
            with self.assertRaises(ValueError):
                run.verify(path, 42, expected, "test")

    def test_text(self):
        self.assertEqual(run.short_text(run.SMOKE_TEXT + "\n"), run.SMOKE_TEXT)
        for text in ("", " ", "--help", "a\nb", "\0", "x" * 201):
            with self.assertRaises(ValueError):
                run.short_text(text)

    def test_memory_counters(self):
        log = ("    11131944960  maximum resident set size\n"
               "     7258306528  peak memory footprint\n"
               'custom_schema_output={"data":{"reached_limit":false}}\n')
        result = run.metrics(log)
        self.assertEqual(result["peak_footprint_gib"], 6.7598)
        self.assertEqual(result["peak_rss_gib"], 10.3674)
        self.assertFalse(result["reached_limit"])
        self.assertEqual(run.metrics(""), {})

    def test_silence(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "silent.wav"
            write_pcm(path, 0)
            with self.assertRaises(ValueError):
                run.inspect_audio(path)

    @patch("run.subprocess.Popen")
    def test_local_only_and_no_overwrite(self, launch):
        proc = launch.return_value.__enter__.return_value
        proc.returncode = 0

        def simulate(timeout):
            args = launch.call_args.args[0]
            self.assertEqual(args[args.index("--task") + 1], "tts")
            self.assertEqual(args[args.index("--mode") + 1], "offline")
            self.assertEqual(args[args.index("--moe-disk-experts") + 1], "true")
            self.assertNotIn("--voice-ref", args)
            self.assertNotIn("--reference-text", args)
            self.assertEqual(launch.call_args.kwargs["env"]["HF_HUB_OFFLINE"], "1")
            write_pcm(Path(args[args.index("--out") + 1]), 8192)
            return b"", None

        proc.communicate.side_effect = simulate
        with tempfile.TemporaryDirectory() as tmp:
            output = Path(tmp) / "result.wav"
            args = ("cli", "model", run.SMOKE_TEXT, output)
            result = run.synthesize(*args)
            self.assertEqual(result["audio_s"], 0.5)
            self.assertEqual(result["rms"], 0.25)
            output.write_bytes(b"keep")
            with self.assertRaises(FileExistsError):
                run.synthesize(*args)
            self.assertEqual(output.read_bytes(), b"keep")
            self.assertEqual(list(output.parent.iterdir()), [output])


if __name__ == "__main__":
    unittest.main()
