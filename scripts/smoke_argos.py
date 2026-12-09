import argparse
import json
import subprocess
import sys
import tempfile
from pathlib import Path

import fitz

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_SIDECAR = ROOT / "src-tauri" / "sidecar-dist" / "wavreader-sidecar" / "wavreader-sidecar.exe"
DEFAULT_ARCHIVE = ROOT / "src-tauri" / "argos-models" / "translate-en_zh-1_9.argosmodel"

SAMPLE_TEXT = (
    "The transformer architecture relies entirely on attention mechanisms. "
    "It removes recurrence and scales to very large datasets. "
    "Careful data curation matters as much as model size."
)


def fail(message: str) -> None:
    print(f"FAIL: {message}", file=sys.stderr)
    raise SystemExit(1)


def write_sample_pdf(path: Path) -> None:
    doc = fitz.open()
    page = doc.new_page(width=595, height=842)
    page.insert_textbox(fitz.Rect(72, 72, 523, 220), SAMPLE_TEXT, fontsize=11, fontname="helv")
    doc.save(str(path))
    doc.close()


class Sidecar:
    def __init__(self, executable: Path) -> None:
        self._process = subprocess.Popen(
            [str(executable)],
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=subprocess.DEVNULL,
        )
        self._next_id = 1
        self.progress = []

    def call(self, method: str, params: dict) -> dict:
        request_id = self._next_id
        self._next_id += 1
        request = json.dumps(
            {"jsonrpc": "2.0", "id": request_id, "method": method, "params": params},
            ensure_ascii=False,
        )
        assert self._process.stdin and self._process.stdout
        self._process.stdin.write((request + "\n").encode("utf-8"))
        self._process.stdin.flush()
        while True:
            line = self._process.stdout.readline()
            if not line:
                fail(f"sidecar exited while calling {method}")
            message = json.loads(line.decode("utf-8"))
            if message.get("id") == request_id:
                if "error" in message:
                    fail(f"{method}: {message['error'].get('message')}")
                return message.get("result") or {}
            if message.get("method") == "progress":
                payload = message.get("params") or {}
                self.progress.append(payload.get("message", ""))

    def close(self) -> None:
        try:
            if self._process.stdin:
                self._process.stdin.close()
        except OSError:
            pass
        self._process.kill()
        self._process.wait()


def main() -> None:
    parser = argparse.ArgumentParser(description="Smoke-test the packaged Argos sidecar.")
    parser.add_argument("--sidecar", type=Path, default=DEFAULT_SIDECAR)
    parser.add_argument("--archive", type=Path, default=DEFAULT_ARCHIVE)
    args = parser.parse_args()

    if not args.sidecar.is_file():
        fail(f"packaged sidecar not found: {args.sidecar}; run sidecar/build.ps1")
    if not args.archive.is_file():
        fail(f"offline model not found: {args.archive}; run sidecar/fetch-argos-model.ps1")

    with tempfile.TemporaryDirectory(prefix="wavreader-argos-smoke-") as workdir_text:
        workdir = Path(workdir_text)
        paper = workdir / "sample.pdf"
        write_sample_pdf(paper)
        model_dir = workdir / "model" / "1.9"
        cache_root = workdir / "cache"

        sidecar = Sidecar(args.sidecar)
        try:
            ensured = sidecar.call(
                "ensure_argos_model",
                {"archive": str(args.archive), "model_dir": str(model_dir)},
            )
            if ensured.get("version") != "1.9":
                fail(f"unexpected model version: {ensured.get('version')}")

            connection = sidecar.call(
                "test_connection",
                {"engine": "argos", "key": "", "model_dir": str(model_dir)},
            )
            if not connection.get("ok"):
                fail(f"model check failed: {connection.get('detail')}")

            params = {
                "path": str(paper),
                "engine": "argos",
                "target_language": "zh-CN",
                "cache_dir": str(cache_root),
                "key": "",
                "source_language": "en",
                "argos_model_dir": str(model_dir),
                "argos_archive": str(args.archive),
            }
            first = sidecar.call("generate_translation", params)
            if not first.get("complete") or not first.get("translated_path"):
                fail("first Argos generation did not complete")
            if "argos-en-zh@1.9" not in first["translated_path"]:
                fail(f"cache identity missing from path: {first['translated_path']}")

            document = fitz.open(first["translated_path"])
            try:
                text = "".join(page.get_text() for page in document)
            finally:
                document.close()
            if not any("\u4e00" <= char <= "\u9fff" for char in text):
                fail("translated PDF contains no Chinese text")

            second = sidecar.call("generate_translation", params)
            if not second.get("complete"):
                fail("cached Argos generation did not complete")
            if second.get("cached_blocks") != second.get("total_blocks"):
                fail(
                    "cache was not reused: "
                    f"{second.get('cached_blocks')}/{second.get('total_blocks')}"
                )
            if not any("离线模型" in message for message in sidecar.progress):
                fail("generation did not report model preparation progress")
        finally:
            sidecar.close()

    print("Argos smoke passed: extract, check, translate, cache reuse.")


if __name__ == "__main__":
    main()
