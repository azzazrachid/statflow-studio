"""R in the workspace, through the user's own R installation (never shipped with StatFlow).

Each run starts Rscript, loads the workspace's saved R session (``.RData``), runs the code with plots sent to
PNG files, saves the session again and lists the variables. So variables persist between runs, as in an R
console, without keeping an R process (and its memory) alive.
"""

from __future__ import annotations

import base64
import os
import re
import shutil
import subprocess
from pathlib import Path
from typing import Any

TIMEOUT = 300
MARK = "@@SFVAR@@\t"  # lines R prints to list variables


def find_rscript() -> str | None:
    """STATFLOW_RSCRIPT, then the PATH, then the usual Windows install folders (newest version first)."""
    env = os.environ.get("STATFLOW_RSCRIPT")
    if env and Path(env).is_file():
        return env
    found = shutil.which("Rscript")
    if found:
        return found
    parents = [
        Path(os.environ.get("PROGRAMFILES", r"C:\Program Files")) / "R",
        Path(os.environ.get("LOCALAPPDATA", str(Path.home()))) / "Programs" / "R",
    ]
    candidates = [exe for parent in parents if parent.is_dir() for exe in parent.glob("R-*/bin/Rscript.exe")]

    def version(p: Path) -> tuple[int, ...]:
        m = re.search(r"R-(\d+)\.(\d+)\.(\d+)", str(p))
        return tuple(int(x) for x in m.groups()) if m else (0,)

    return str(max(candidates, key=version)) if candidates else None


def _r_string(path: Path) -> str:
    return '"' + str(path).replace("\\", "/").replace('"', '\\"') + '"'


WRAPPER = """
.sf_dir <- {dir}
if (file.exists(file.path(.sf_dir, ".RData"))) load(file.path(.sf_dir, ".RData"))
dir.create(file.path(.sf_dir, ".statflow", "rplots"), showWarnings = FALSE, recursive = TRUE)
unlink(list.files(file.path(.sf_dir, ".statflow", "rplots"), full.names = TRUE))
png(file.path(.sf_dir, ".statflow", "rplots", "plot%03d.png"), width = 800, height = 600, res = 110)
.sf_ok <- tryCatch({{
  source({code}, echo = FALSE, print.eval = TRUE, local = globalenv(), encoding = "UTF-8")
  TRUE
}}, error = function(e) {{ message("Error: ", conditionMessage(e)); FALSE }})
invisible(dev.off())
save.image(file.path(.sf_dir, ".RData"))
for (.n in ls(globalenv())) {{
  .v <- get(.n, envir = globalenv())
  .d <- dim(.v); if (is.null(.d)) .d <- length(.v)
  cat("{mark}", .n, "\\t", class(.v)[1], "\\t", paste(.d, collapse = " x "), "\\n", sep = "")
}}
if (!.sf_ok) quit(status = 1)
"""


def run(folder: Path, code: str, rscript: str | None = None, timeout: int = TIMEOUT) -> dict[str, Any]:
    exe = rscript or find_rscript()
    if exe is None:
        return {
            "ok": False,
            "stdout": "",
            "stderr": "",
            "plots": [],
            "vars": [],
            "error": "R is not installed.",
            "code": "no_r",
        }
    sf = folder / ".statflow"
    sf.mkdir(parents=True, exist_ok=True)
    (sf / "code.R").write_text(code, encoding="utf-8")
    wrapper = WRAPPER.format(dir=_r_string(folder), code=_r_string(sf / "code.R"), mark="@@SFVAR@@\\t")
    (sf / "run.R").write_text(wrapper, encoding="utf-8")
    try:
        proc = subprocess.run(
            [exe, "--vanilla", str(sf / "run.R")],
            cwd=folder,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=timeout,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        )
    except subprocess.TimeoutExpired:
        return {
            "ok": False,
            "stdout": "",
            "stderr": "",
            "plots": [],
            "vars": [],
            "error": f"The R code ran longer than {timeout} s and was stopped.",
        }
    lines, variables = [], []
    for line in proc.stdout.splitlines():
        if line.startswith("@@SFVAR@@\t"):
            _, name, kind, shape = [*line.split("\t"), "", "", ""][:4]
            variables.append(
                {"name": name, "type": kind, "shape": shape.replace(" x ", " × "), "preview": ""}
            )
        else:
            lines.append(line)
    stderr = proc.stderr
    error = None
    if proc.returncode != 0:
        errs = [x for x in stderr.splitlines() if x.startswith("Error")]
        error = errs[-1] if errs else f"R stopped (exit code {proc.returncode})."
    plots = [
        base64.b64encode(p.read_bytes()).decode()
        for p in sorted((sf / "rplots").glob("plot*.png"))
        if p.stat().st_size > 0
    ]
    return {
        "ok": error is None,
        "stdout": "\n".join(lines),
        "stderr": stderr,
        "plots": plots,
        "vars": variables,
        "error": error,
    }


def reset(folder: Path) -> None:
    (folder / ".RData").unlink(missing_ok=True)
