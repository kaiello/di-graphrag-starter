"""Fetch pinned public files only during setup. Verify bytes at inference."""
from hashlib import file_digest
from pathlib import Path
import shutil
from tempfile import NamedTemporaryFile
from urllib.request import urlopen

E5 = "intfloat/e5-small-v2/resolve/ffb93f3bd4047442299a41ebb6fa998a38507c52"
QWEN = "Qwen/Qwen2.5-0.5B-Instruct-GGUF/resolve/9217f5db79a29953eb74d5343926648285ec7e67"
FILES = {
    "tokenizer.json": (E5 + "/tokenizer.json",
                       "d241a60d5e8f04cc1b2b3e9ef7a4921b27bf526d9f6050ab90f9267a1f9e5c66"),
    "model.onnx": (E5 + "/model.onnx",
                   "4b8205be2a3c5fc53c6534d76a2012064f7309c162b806f2889c6ec8ec4fdcba"),
    "qwen.gguf": (QWEN + "/qwen2.5-0.5b-instruct-q4_k_m.gguf",
                  "74a4da8c9fdbcd15bd1f6d01d621410d31c6fc00986f5eb687824e7b93d7a9db"),
}


def checked(path, expected):
    with path.open("rb") as source:
        if file_digest(source, "sha256").hexdigest() != expected:
            raise ValueError(f"Model digest mismatch for {path.name}")
    return str(path)


def asset(name, directory=Path(".models"), *, download=False):
    remote, expected = FILES[name]
    path = directory / name
    if download and not path.exists():
        directory.mkdir(parents=True, exist_ok=True)
        handle = NamedTemporaryFile(dir=directory, prefix=name + ".", suffix=".part", delete=False)
        temp = Path(handle.name)
        try:
            with handle as dst, urlopen("https://huggingface.co/" + remote, timeout=120) as src:
                shutil.copyfileobj(src, dst)
            checked(temp, expected)
            try:
                # On Windows rename never replaces a concurrent winner while
                # the other process opens it. POSIX rename is atomic.
                temp.rename(path)
            except (FileExistsError, PermissionError):
                # Only the final digest check below can accept the winner.
                if not path.is_file():
                    raise
        finally:
            temp.unlink(missing_ok=True)
    return checked(path, expected)
