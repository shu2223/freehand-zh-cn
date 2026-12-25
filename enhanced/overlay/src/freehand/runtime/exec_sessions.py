"""Opt-in terminals. No process registry, threads or output buffers shared by conversations."""
from __future__ import annotations

import codecs
import contextlib
import os
import re
import select
import signal
import struct
import subprocess
import sys
import tempfile
import threading
import time
import uuid

if __package__:
    from . import osutil
else:  # standalone runtime
    import osutil

# Keep unread output small even if the model never comes back. Preserve the tail after the spool fills.
SPOOL_LIMIT = 4_000_000
TAIL = 16384
ANSI = re.compile(r"\x1b(?:\[[0-?]*[ -/]*[@-~]|\][^\x07\x1b]*(?:\x07|\x1b\\))")


def _pty(argv, cwd, env):
    if osutil.WINDOWS:
        from ..winpty import ConPty
        return ConPty(argv, cwd, env, cols=160, managed=True), None
    import fcntl
    import termios
    master, slave = os.openpty()
    try:
        os.set_blocking(master, False)
        fcntl.ioctl(slave, termios.TIOCSWINSZ, struct.pack("HHHH", 30, 160, 0, 0))
        # Acquire a controlling terminal after setsid without preexec_fn in a threaded server.
        child = ([sys.executable, "__terminal__"] if getattr(sys, "frozen", False) else
                 [sys.executable, "-I", "-S", "-c", "import os,sys,fcntl,termios;fcntl.ioctl(0,termios.TIOCSCTTY,0);"
                  "os.execv(sys.argv[1],sys.argv[1:])"])
        return osutil.popen(child + argv, cwd=cwd, env=env, stdin=slave, stdout=slave, stderr=slave), master
    except BaseException:
        os.close(master)
        raise
    finally:
        os.close(slave)


class SessionError(ValueError):
    def __init__(self, status: str, message: str):
        super().__init__(message)
        self.status = status


class Process:
    def __init__(self, shell, cwd, env, timeout, command, post, origin=None, on_exit=None):
        self.id = uuid.uuid4().hex[:12]
        self.origin = origin
        self.on_exit = on_exit
        self.timeout = timeout
        self.busy = threading.Lock()
        self.lock = threading.Lock()
        self.done = threading.Event()
        self.reason = ""
        self.started = time.monotonic()
        self.tail = b""
        self.dropped = self.last_dropped = 0
        self.cr = False
        self.tty = True
        # A login profile can exec another shell when it sees a TTY, discarding the command.
        argv = osutil.bash_argv(shell, command, env, login=False)
        try:
            self.proc, self.fd = _pty(argv, cwd, env)
        except (ImportError, AttributeError, OSError):  # PTY unavailable; no program has run yet
            self.tty, self.fd = False, None
            self.proc = osutil.popen(argv, cwd=cwd, env=env, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                                     stderr=subprocess.STDOUT, bufsize=0)
        self.pending = tempfile.SpooledTemporaryFile(max_size=131072)
        self.console = self.tty and osutil.WINDOWS
        self.reader = threading.Thread(target=self._read, daemon=True, name="exec-output")
        try:
            if not self.tty:
                fd = self.proc.stdin.fileno()
                if osutil.WINDOWS:
                    import ctypes
                    import msvcrt
                    osutil.own_job(self.proc, int(self.proc._handle))
                    # os.set_blocking on Windows pipes requires Python 3.12.
                    handle = ctypes.c_void_p(msvcrt.get_osfhandle(fd))
                    if not ctypes.windll.kernel32.SetNamedPipeHandleState(handle, ctypes.byref(ctypes.c_ulong(1)),
                                                                         None, None):
                        raise OSError("could not configure interactive pipe")
                else:
                    os.set_blocking(fd, False)
            self.reader.start()
            threading.Thread(target=self._watch, args=(timeout, command, post), daemon=True, name="exec-wait").start()
        except BaseException:
            self.stop("failed")
            self._finish()
            self.pending.close()
            raise

    def _read(self):
        decoder = codecs.getincrementaldecoder("utf-8")("replace")
        try:
            while True:
                if self.console:
                    chunk = self.proc.read()
                elif self.fd is None:
                    chunk = self.proc.stdout.read(TAIL)
                else:
                    if not select.select([self.fd], [], [], 0.2)[0]:
                        if self.proc.poll() is not None:
                            break
                        continue
                    try:
                        chunk = os.read(self.fd, TAIL)
                    except BlockingIOError:
                        continue
                    except OSError:  # Linux PTY EOF
                        break
                data = decoder.decode(chunk, final=not chunk).encode()
                with self.lock:
                    if self.done.is_set():
                        break
                    if self.pending.tell() + len(data) <= SPOOL_LIMIT and not self.tail:
                        self.pending.write(data)
                    else:
                        extra = self.tail + data
                        self.tail = extra[-TAIL:]
                        self.dropped += len(extra) - len(self.tail)
                if not chunk:
                    break
        except (OSError, ValueError) as exc:
            self.stop(f"output error: {exc}")

    def _watch(self, timeout, command, post):
        try:
            self.proc.wait(timeout=timeout)
        except subprocess.TimeoutExpired:
            self.stop(f"{timeout}s timeout")
        self._finish()
        if post:
            with contextlib.suppress(Exception):
                post(command, self.proc.poll(), time.monotonic() - self.started)

    def _kill(self):
        if self.fd is not None:  # job control may have given the foreground to another process group
            with contextlib.suppress(OSError):
                group = os.tcgetpgrp(self.fd)
                if group > 0 and group != self.proc.pid:
                    os.killpg(group, signal.SIGKILL)
        osutil.kill_tree(self.proc)

    def stop(self, reason):
        with self.lock:
            if not self.done.is_set() and self.proc.poll() is None:
                self.reason = self.reason or reason
                self._kill()

    def _finish(self):
        self.proc.wait()
        with self.lock:
            self._kill()  # descendants holding the output pipe open must not delay EOF
        if self.reader.ident is not None:
            self.reader.join(2)
        with self.lock:
            if self.reader.is_alive():
                self.reason = self.reason or "output drain timed out"
            if self.console:
                self.proc.dispose()
            elif self.fd is not None:
                os.close(self.fd)
            else:
                self.proc.stdin.close()
                self.proc.stdout.close()
        if self.on_exit:
            with contextlib.suppress(Exception):
                self.on_exit(self.origin, self.status(self.proc.poll()), self.proc.poll(),
                             round((time.monotonic() - self.started) * 1000))
        self.done.set()  # publish exit only after the last output

    def status(self, rc):
        if rc is None:
            return "running"
        if self.reason:
            return {"closed": "closed", "cancelled": "cancelled",
                    f"{self.timeout}s timeout": "timeout"}.get(self.reason, "error")
        return "ok" if rc == 0 else "nonzero"

    def write(self, text):
        if len(text.encode()) > 65536:
            raise SessionError("input_limit", "input exceeds 64 KiB")
        if self.console:
            # Enter is CR on ConPTY, including when CRLF is split over consecutive calls.
            raw = text[1:] if self.cr and text.startswith("\n") else text
            self.cr = text.endswith("\r")
            text = raw.replace("\r\n", "\r").replace("\n", "\r").replace("\b", "\x7f")
        data = text.encode()
        deadline = time.monotonic() + 2
        while data:
            if time.monotonic() >= deadline:
                raise SessionError("input_blocked", "terminal input blocked; some input may have been accepted")
            try:
                with self.lock:
                    if self.proc.poll() is not None:
                        return False
                    if self.console:
                        n = self.proc.write(data)
                    elif self.fd is not None:
                        n = os.write(self.fd, data)
                    else:
                        n = self.proc.stdin.write(data) or 0
                data = data[n:]
                if not n:
                    time.sleep(0.01)
            except BlockingIOError:
                time.sleep(0.01)
            except OSError:
                if self.done.wait(0.2):
                    return False
                raise
        return True

    def take(self, wait_ms):
        self.done.wait(wait_ms / 1000)
        with self.lock:
            spool = self.pending
            if not self.done.is_set():
                self.pending = tempfile.SpooledTemporaryFile(max_size=131072)
            # The exclusive session lease covers take() and reporting this exchange, not the next reader chunk.
            self.last_dropped, self.dropped = self.dropped, 0
            tail, self.tail = self.tail, b""
            rc = self.proc.poll() if self.done.is_set() else None
        with spool:
            spool.seek(0)
            text = spool.read().decode()
        if self.last_dropped:
            text += f"\n…[{self.last_dropped} bytes discarded: spool limit]…\n"
        text += tail.decode("utf-8", "replace")
        if self.tty:
            text = ANSI.sub("", text).replace("\r\n", "\n")
        return text, rc


class Sessions:
    def __init__(self):
        self.live: dict[str, Process] = {}
        self.lock = threading.Lock()

    @contextlib.contextmanager
    def acquire(self, sid, limit, launch, check_cancel):
        with self.lock:
            check_cancel()
            if launch:
                if len(self.live) >= limit:
                    for key, old in self.live.items():
                        if old.done.is_set() and not old.busy.locked():
                            old.pending.close()
                            del self.live[key]
                            break
                    else:
                        raise SessionError("session_limit", "session limit reached; close a session first")
                p = Process(*launch)
                self.live[p.id] = p
            else:
                p = self.live.get(sid)
                if p is None:
                    raise SessionError("unknown_session", "unknown or closed session_id")
            if not p.busy.acquire(blocking=False):
                raise SessionError("busy", "session is busy")
        try:
            yield p
        finally:
            with self.lock:
                p.busy.release()
                if p.id not in self.live and p.done.is_set():
                    p.pending.close()

    def forget(self, p):
        with self.lock:
            self.live.pop(p.id, None)

    def close(self):
        with self.lock:
            processes, self.live = self.live, {}
        for p in processes.values():
            p.stop("cancelled")
        deadline = time.monotonic() + 3
        for p in processes.values():
            if p.done.wait(max(0, deadline - time.monotonic())) and not p.busy.locked():
                p.pending.close()
