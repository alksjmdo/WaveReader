import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

SIDECAR_DIR = Path(__file__).resolve().parents[1]


def test_sidecar_opens_non_ascii_paths_under_a_non_utf8_stdio(text_paper, tmp_path):
    chinese = tmp_path / "测试论文-蛇形卷积.pdf"
    shutil.copyfile(text_paper, chinese)
    request = (
        json.dumps(
            {
                "jsonrpc": "2.0",
                "id": 1,
                "method": "open_paper",
                "params": {"path": str(chinese)},
            },
            ensure_ascii=False,
        ).encode("utf-8")
        + b"\n"
    )
    env = os.environ.copy()
    env["PYTHONIOENCODING"] = "cp936"
    env.pop("PYTHONUTF8", None)

    proc = subprocess.run(
        [sys.executable, "-m", "wavreader_sidecar"],
        input=request,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        cwd=SIDECAR_DIR,
        env=env,
    )

    response = json.loads(proc.stdout.decode("utf-8"))
    assert "result" in response, response
    assert response["result"]["page_count"] == 2
