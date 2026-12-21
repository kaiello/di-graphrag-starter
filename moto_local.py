"""Rehearsal only. One loopback S3 server, no SDK session or credential chain."""
from contextlib import contextmanager
from hashlib import sha256
from http.client import HTTPConnection, HTTPException
import os
from pathlib import Path
import re
import socket
import subprocess
import sys
from tempfile import TemporaryDirectory
from threading import Thread
import time


class LocalError(ValueError):
    """Bounded failure code. Never include response bodies or request headers."""


def port(endpoint):
    match = re.fullmatch(r"http://127\.0\.0\.1:([1-9][0-9]{3,4})", endpoint)
    if not match or not 1024 <= int(match[1]) <= 65535:
        raise LocalError("invalid_loopback_endpoint")
    return int(match[1])


def server_env():
    # Only OS bootstrap settings cross the process boundary.
    env = {k: os.environ[k] for k in ("SYSTEMROOT", "WINDIR", "TEMP", "TMP", "TMPDIR") if k in os.environ}
    return dict(env, AWS_ACCESS_KEY_ID="moto-only", AWS_SECRET_ACCESS_KEY="dummy",
                AWS_DEFAULT_REGION="us-east-1", AWS_EC2_METADATA_DISABLED="true",
                AWS_CONFIG_FILE=os.devnull, AWS_SHARED_CREDENTIALS_FILE=os.devnull,
                BOTO_CONFIG=os.devnull)


def _verify_windows_listener(number):
    # An exclusive IPv4 bind on Windows can still coexist with an earlier
    # wildcard listener. Check the active socket, without a probe connection
    # or releasing the bound port between verification and startup.
    import ctypes
    import struct

    table = ctypes.WinDLL("iphlpapi.dll", winmode=0x800).GetExtendedTcpTable
    size = ctypes.c_uint32(4096)
    # TCP_TABLE_OWNER_PID_LISTENER = 3. Each MIB_TCPROW_OWNER_PID has six
    # DWORDs. Addresses and the low 16 bits of ports are in network order.
    row = struct.Struct("=I4sI4sII")
    for _ in range(3):
        data = ctypes.create_string_buffer(size.value)
        result = table(data, ctypes.byref(size), False, socket.AF_INET, 3, 0)
        if result == 122:  # ERROR_INSUFFICIENT_BUFFER, size updated
            continue
        if result:
            break
        count, = struct.unpack_from("=I", data)
        owners = [(host, pid) for _, host, port, _, _, pid in
                  row.iter_unpack(data[4:4 + count * row.size])
                  if socket.ntohs(port & 0xffff) == number
                  and host in (socket.inet_aton("0.0.0.0"), socket.inet_aton("127.0.0.1"))]
        if owners == [(socket.inet_aton("127.0.0.1"), os.getpid())]:
            return
        break
    raise LocalError("moto_listener_unverified")


def serve(endpoint, ready):
    number = port(endpoint)
    clean = server_env()
    os.environ.clear()
    os.environ.update(clean)
    from moto.server import create_backend_app
    from werkzeug.serving import ThreadedWSGIServer

    class LoopbackServer(ThreadedWSGIServer):
        allow_reuse_address = sys.platform != "win32"

        def server_bind(self):
            if sys.platform == "win32":
                self.socket.setsockopt(socket.SOL_SOCKET, socket.SO_EXCLUSIVEADDRUSE, 1)
            super().server_bind()

    with LoopbackServer("127.0.0.1", number, create_backend_app("s3")) as server:
        if sys.platform == "win32":
            _verify_windows_listener(number)
        worker = Thread(target=server.serve_forever, daemon=True)
        worker.start()
        try:
            ready.touch(exist_ok=False)
            # EOF covers an interrupted operator, too.
            sys.stdin.buffer.read(1)
        finally:
            server.shutdown()
            worker.join()


@contextmanager
def standalone(endpoint):
    port(endpoint)
    exe, env = sys.executable, server_env()
    if sys.platform == "win32" and sys.prefix != sys.base_prefix:
        # As in multiprocessing, launch the interpreter directly. Killing
        # the Windows venv launcher alone would leave its child behind.
        env["__PYVENV_LAUNCHER__"] = exe
        exe = sys._base_executable
    with TemporaryDirectory() as directory:
        ready = Path(directory) / "ready"
        args = [exe, "-I", "-B", str(Path(__file__).resolve()), "--serve", endpoint, str(ready)]
        with subprocess.Popen(args, env=env, stdin=subprocess.PIPE,
                              stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL) as child:
            started = False
            try:
                deadline = time.monotonic() + 30
                while child.poll() is None and time.monotonic() < deadline:
                    if ready.is_file():
                        started = True
                        break
                    time.sleep(0.05)
                if not started or child.poll() is not None:
                    raise LocalError("moto_start_failed")
                yield
            finally:
                child.stdin.close()
                if not started:
                    if child.poll() is None:
                        child.kill()
                else:
                    try:
                        child.wait(timeout=10)
                    except subprocess.TimeoutExpired:
                        child.kill()


def version_id(value):
    # Moto uses UUIDs. Do not treat the S3 null version as a usable pin.
    if not isinstance(value, str) or not re.fullmatch(
            r"[0-9a-f]{8}(?:-[0-9a-f]{4}){3}-[0-9a-f]{12}", value):
        raise LocalError("invalid_version")
    return value


class Store:
    def __init__(self, endpoint, bucket):
        self.port = port(endpoint)
        if not re.fullmatch(r"di-briar-[a-z0-9]{4,32}", bucket):
            raise LocalError("invalid_bucket")
        self.bucket = bucket
        self.reads = 0

    def _request(self, method, path, body=b""):
        # Sign with fixed dummy values. HTTPConnection uses a literal address
        # and never follows redirects or discovers endpoints from the host.
        from botocore.auth import S3SigV4Auth
        from botocore.awsrequest import AWSRequest
        from botocore.credentials import Credentials

        url = f"http://127.0.0.1:{self.port}{path}"
        req = AWSRequest(method=method, url=url, data=body)
        S3SigV4Auth(Credentials("moto-only", "dummy"), "s3", "us-east-1").add_auth(req)
        conn = HTTPConnection("127.0.0.1", self.port, timeout=10)
        try:
            conn.request(method, path, body=body, headers=dict(req.headers))
            response = conn.getresponse()
            if response.status != 200:
                raise LocalError(f"object_http_{response.status}")
            return response.getheader("x-amz-version-id"), response.read()
        except (HTTPException, OSError) as exc:
            raise LocalError("object_transport_failed") from exc
        finally:
            conn.close()

    def create(self):
        self._request("PUT", "/" + self.bucket)
        self._request("PUT", "/" + self.bucket + "?versioning",
                      b'<VersioningConfiguration xmlns="http://s3.amazonaws.com/doc/2006-03-01/">'
                      b"<Status>Enabled</Status></VersioningConfiguration>")

    def _path(self, key):
        if not re.fullmatch(r"[a-z][a-z0-9-]{0,62}\.(pdf|md)", key):
            raise LocalError("invalid_key")
        return f"/{self.bucket}/{key}"

    def put(self, key, raw):
        version, _ = self._request("PUT", self._path(key), raw)
        return version_id(version)

    def latest_id(self, key):
        """Test control only. Never retrieve bytes without a version."""
        version, _ = self._request("HEAD", self._path(key))
        return version_id(version)

    def get(self, key, version, expected):
        path = self._path(key) + "?versionId=" + version_id(version)
        self.reads += 1
        observed, raw = self._request("GET", path)
        if observed != version:
            raise LocalError("object_version_mismatch")
        if sha256(raw).hexdigest() != expected:
            raise LocalError("object_digest_mismatch")
        return raw


if __name__ == "__main__":
    if len(sys.argv) != 4 or sys.argv[1] != "--serve":
        raise SystemExit("Use moto_replay.py")
    serve(sys.argv[2], Path(sys.argv[3]))
