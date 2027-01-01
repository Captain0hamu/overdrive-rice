"""Exercise the interactive Bash hook with fake Oh My Posh, no desktop required."""
import json
import os
from pathlib import Path
import shlex
import subprocess
import sys
import tempfile
import unittest


ROOT = Path(__file__).resolve().parents[1]


class HookTest(unittest.TestCase):
    def test_reselect_refreshes_existing_shell(self):
        with tempfile.TemporaryDirectory() as tmp:
            home = Path(tmp)
            prompt = home / "prompt.json"
            prompt.write_text('{"template":"first","color":"#ff0000"}\n')
            log = home / "prompt-log.jsonl"
            bin_dir = home / "bin"
            bin_dir.mkdir()
            omp = bin_dir / "oh-my-posh"
            omp.write_text(
                f"#!{sys.executable}\n"
                "import json, os, pathlib, sys\n"
                "path = pathlib.Path(sys.argv[sys.argv.index('--config') + 1])\n"
                "with open(os.environ['PROMPT_LOG'], 'a') as log:\n"
                "    log.write(json.dumps(json.loads(path.read_text())) + '\\n')\n"
                "print(':')\n"
            )
            omp.chmod(0o755)
            env = {
                "HOME": str(home),
                "PATH": str(bin_dir) + os.pathsep + os.environ["PATH"],
                "XDG_CONFIG_HOME": str(home / "config"),
                "XDG_STATE_HOME": str(home / "state"),
                "RICE_PROMPT": str(prompt),
                "RICE_PLASMA": "0",
                "RICE_INTRO": "0",
                "PROMPT_LOG": str(log),
                "TERM": "dumb",
            }
            rice = shlex.join([sys.executable, str(ROOT / "rice.py")])
            script = f"""
set -e
source <({rice} init)
_rice_sync
{rice} ocean
_rice_sync
_rice_sync
printf '%s\\n' '{{"template":"second","color":"#ff0000"}}' > "$RICE_PROMPT"
{rice} ocean
_rice_sync
_rice_sync
{rice} matrix
_rice_sync
{rice} reset
_rice_sync
_rice_sync
"""
            result = subprocess.run(
                ["bash", "--noprofile", "--norc", "-i", "-c", script],
                env=env, capture_output=True, text=True, timeout=20,
            )
            self.assertEqual(result.returncode, 0, result.stderr)
            calls = [json.loads(line) for line in log.read_text().splitlines()]
            self.assertEqual(calls, [
                {"template": "first", "color": "#ff0000"},
                {"template": "first", "color": "#46aaff"},
                {"template": "second", "color": "#46aaff"},
                {"template": "second", "color": "#34ff59"},
                {"template": "second", "color": "#ff0000"},
            ])
            self.assertEqual(prompt.read_text(), '{"template":"second","color":"#ff0000"}\n')
            overlays = home / "state" / "overdrive-rice"
            self.assertFalse((overlays / "prompt.omp.json").exists())
            self.assertFalse((overlays / "kitty.conf").exists())


if __name__ == "__main__":
    unittest.main()
