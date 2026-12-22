"""Bootstrap for the Python lab: runs ``main.py`` from the current directory behind an audit hook.

Started as ``python -I sandbox_boot.py`` with the run's temporary folder as the working directory.
The hook stops learners' code from:

* reading files outside the run folder and the Python installation (so ``data/atlas.db``, ``.env``
  and your home folder stay out of reach), and writing anywhere outside the run folder;
* opening network sockets, starting processes, or loading native code through ``ctypes``.

Audit hooks are defence in depth, not a security boundary: CPython documents that determined code
can get around them. Atlas pairs them with resource limits in ``python_runner.py`` and only runs
code when nothing but this machine can reach the server (see ``ATLAS_ALLOW_CODE_RUN``).
"""

import os
import sys
import traceback

_CWD = os.path.normcase(os.path.realpath(os.getcwd()))
# Time-zone databases (for zoneinfo) and harmless devices are readable as well as Python itself.
_SYSTEM_READ = ("/usr/share/zoneinfo", "/usr/lib/zoneinfo", "/usr/share/lib/zoneinfo", "/etc/zoneinfo", "/etc/localtime",
                "/dev/null", "/dev/urandom")
_READ_ROOTS = tuple(sorted({
    os.path.normcase(os.path.realpath(p))
    for p in (sys.prefix, sys.base_prefix, sys.exec_prefix, sys.base_exec_prefix, *sys.path, *_SYSTEM_READ)
    if p and os.path.isabs(p)
}))

_BLOCKED_PREFIXES = (
    "socket.", "subprocess.", "os.exec", "os.spawn", "os.posix_spawn", "os.fork", "os.forkpty",
    "os.system", "os.kill", "os.killpg", "os.startfile", "ctypes.", "winreg.", "_winapi.",
    "pty.", "webbrowser.", "urllib.Request", "http.client.", "ftplib.", "smtplib.", "imaplib.",
    "poplib.", "nntplib.", "telnetlib.", "sys.addaudithook", "sys.remote_exec",
)
_WRITE_FLAGS = os.O_WRONLY | os.O_RDWR | os.O_CREAT | os.O_TRUNC | os.O_APPEND
_WRITE_EVENTS = {
    "os.remove", "os.rename", "os.rmdir", "os.mkdir", "os.chmod", "os.chown", "os.symlink", "os.link",
    "os.truncate", "os.utime", "shutil.rmtree", "shutil.copyfile", "shutil.copytree", "shutil.move",
    "os.chdir",
}
_LIST_EVENTS = {"os.listdir", "os.scandir", "glob.glob", "os.walk"}
# Native modules that start processes or touch memory directly without raising their own audit events.
_BLOCKED_MODULES = {"_posixsubprocess", "_ctypes", "_winapi", "_testcapi", "_xxsubinterpreters", "_interpreters"}


def _real(path):
    if isinstance(path, int):
        return None  # already-open file descriptor
    if isinstance(path, bytes):
        path = os.fsdecode(path)
    return os.path.normcase(os.path.realpath(os.path.join(os.getcwd(), os.fspath(path))))


def _inside(path, roots):
    return any(path == root or path.startswith(root.rstrip(os.sep) + os.sep) for root in roots)


def _deny(what):
    raise PermissionError(f"Atlas Python lab: {what} is not allowed here.")


def _hook(event, args):
    if event.startswith(_BLOCKED_PREFIXES):
        _deny(event.split(".")[0] + " access")
    if event == "import" and args and str(args[0]).split(".")[0] in _BLOCKED_MODULES:
        # ImportError (not PermissionError) so optional imports in the stdlib fall back cleanly.
        raise ImportError(f"Atlas Python lab: importing {args[0]} is not allowed here.")
    if event == "open":
        path, mode, flags = args[0], args[1], args[2] if len(args) > 2 else None
        real = _real(path)
        if real is None:
            return
        writing = any(ch in str(mode or "") for ch in "wax+") or (isinstance(flags, int) and bool(flags & _WRITE_FLAGS))
        if _inside(real, (_CWD,)):
            return
        if not writing and _inside(real, _READ_ROOTS):
            return
        _deny("opening files outside your project folder")
    elif event == "sqlite3.connect":
        real = _real(args[0]) if args and isinstance(args[0], (str, bytes, os.PathLike)) else None
        if real is not None and not real.endswith(":memory:") and not _inside(real, (_CWD,)):
            _deny("opening databases outside your project folder")
    elif event in _WRITE_EVENTS:
        for path in args[:2]:
            if isinstance(path, (str, bytes, os.PathLike)):
                real = _real(path)
                if real is not None and not _inside(real, (_CWD,)):
                    _deny("changing files outside your project folder")
    elif event in _LIST_EVENTS and args:
        path = args[0] if args[0] is not None else "."
        if isinstance(path, (str, bytes, os.PathLike)):
            real = _real(path)
            if real is not None and not _inside(real, (_CWD,) + _READ_ROOTS):
                _deny("listing folders outside your project folder")


def _limit_resources():
    """Cap CPU time, memory, file sizes, open files and child processes (POSIX only)."""
    try:
        import resource
    except ImportError:  # Windows: the wall-clock timeout in python_runner.py still applies
        return
    cpu = int(os.environ.get("ATLAS_RUN_CPU_SECONDS", "5"))
    limits = {
        "RLIMIT_CPU": cpu,
        "RLIMIT_FSIZE": 8 * 1024 * 1024,   # also caps captured stdout/stderr
        "RLIMIT_NOFILE": 64,
        "RLIMIT_NPROC": 0,                 # no new processes (ignored for root)
        "RLIMIT_CORE": 0,
        "RLIMIT_AS": 1024 * 1024 * 1024,   # enforced on Linux; macOS ignores address-space limits
    }
    for name, value in limits.items():
        which = getattr(resource, name, None)
        if which is None:
            continue
        try:
            _soft, hard = resource.getrlimit(which)
            if hard != resource.RLIM_INFINITY:
                value = min(value, hard)
            resource.setrlimit(which, (value, value))
        except (ValueError, OSError):
            pass


def main():
    _limit_resources()
    with open("main.py", encoding="utf-8") as fh:
        source = fh.read()
    code = compile(source, "main.py", "exec")
    sys.argv = ["main.py"]
    sys.addaudithook(_hook)
    namespace = {"__name__": "__main__", "__file__": "main.py", "__builtins__": __builtins__}
    try:
        exec(code, namespace)
    except SystemExit:
        raise
    except BaseException as exc:
        # Hide this bootstrap frame so learners see a normal traceback for main.py.
        tb = exc.__traceback__.tb_next if exc.__traceback__ else None
        traceback.print_exception(type(exc), exc, tb)
        sys.exit(1)


if __name__ == "__main__":
    main()
