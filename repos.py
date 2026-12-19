import os
import subprocess
import sys
import threading
import traceback
from dataclasses import dataclass
from pathlib import Path
from typing import Optional

githuburl = "https://github.com/{}/{}.git"
# githuburl = "git@github.com:{}/{}.git"
githubs_work = [
    ("AllenCell", "agave"),
    ("AllenCell", "aics-lims"),
    ("AllenCell", "aics-tools"),
    ("AllenCell", "aicsfiles-python"),
    ("AllenCell", "ansible-platform"),
    ("AllenCell", "biofile-segmentation"),
    ("AllenCell", "cell-feature-data"),
    ("AllenCell", "cell-feature-explorer"),
    ("AllenCell", "internal-docs"),
    ("AllenCell", "kevinmitcham-development"),
    ("AllenCell", "lumenoid-radii-explorer"),
    ("AllenCell", "orchestra-figure-viewer"),
    ("AllenCell", "orchestra-planner"),
    ("AllenCell", "program-pipelines"),
    ("AllenCell", "segmentation-workbench"),
    ("AllenCell", "terraform-platform"),
    ("AllenCell", "tfe-data"),
    ("AllenCell", "timelapse-colorizer"),
    ("AllenCell", "vole-app"),
    ("AllenCell", "vole-core"),
    ("AllenInstitute", "biofile-finder"),
    ("allen-cell-animated", "MolSimUnity"),
    ("allen-cell-animated", "ao-baking"),
    ("allen-cell-animated", "integrated-mitotic-cell-scripts"),
    ("allen-cell-animated", "marion"),
    ("allen-cell-animated", "pca-viewer"),
    ("allen-cell-animated", "temporary-file-service"),
    ("allen-cell-animated", "threejs-cell-test"),
    ("allen-cell-animated", "upy-scripts"),
    ("allen-cell-animated", "z-stack-scroller"),
    ("bioio-devs", "aicspylibczi"),
    ("bioio-devs", "bioio"),
    ("bioio-devs", "bioio-base"),
    ("bioio-devs", "bioio-bioformats"),
    ("bioio-devs", "bioio-conversion"),
    ("bioio-devs", "bioio-czi"),
    ("bioio-devs", "bioio-imageio"),
    ("bioio-devs", "bioio-lif"),
    ("bioio-devs", "bioio-nd2"),
    ("bioio-devs", "bioio-ome-tiff"),
    ("bioio-devs", "bioio-ome-zarr"),
    ("bioio-devs", "bioio-sldy"),
    ("bioio-devs", "bioio-tifffile"),
    ("bioio-devs", "cookiecutter-bioio-reader"),
    ("simularium", "nbsv"),
    ("simularium", "octopus"),
    ("simularium", "simularium-engine"),
    ("simularium", "simularium-viewer"),
    ("simularium", "simularium-website"),
    ("simularium", "simulariumXR"),
    ("simularium", "simulariumio"),
]
githubs_personal = [
    ("antoineborensztejn", "Total-microscope"),
    ("toloudis", "RayTracingInVulkan"),
    ("toloudis", "biocomputeserver"),
    ("toloudis", "biofile-finder"),
    ("toloudis", "bioprism"),
    ("toloudis", "calendar"),
    ("toloudis", "cell-feature-explorer"),
    ("toloudis", "headslayer"),
    ("toloudis", "heisenshadow"),
    ("toloudis", "homepage"),
    ("toloudis", "msp"),
    ("toloudis", "painter"),
    ("toloudis", "py_viewer"),
    ("toloudis", "raygbiv-electron"),
    ("toloudis", "simularium-viewer"),
    ("toloudis", "simularium-website"),
    ("toloudis", "timelapse-colorizer"),
    ("toloudis", "vole-app"),
    ("toloudis", "vole-core"),
    ("toloudis", "vv-webgpu"),
    ("toloudis", "zarr-webgpu-multicanvas-demo"),
]


@dataclass(frozen=True)
class GitResult:
    success: bool
    error: Optional[str]
    stdout: str
    returncode: Optional[int]


def git_run(cmd_args, work_dir: Path, show_output=True):
    if work_dir is None:
        work_dir = "."
    if cmd_args[0] != "git":
        cmd_args.insert(0, "git")
    try:
        if show_output:
            process = subprocess.Popen(
                cmd_args,
                cwd=work_dir,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                text=True,
                bufsize=1,
            )
            stdout_parts = []
            stderr_parts = []

            def stream_output(pipe, parts, destination):
                for line in pipe:
                    parts.append(line)
                    print(line, end="", file=destination, flush=True)

            stdout_thread = threading.Thread(
                target=stream_output,
                args=(process.stdout, stdout_parts, sys.stdout),
            )
            stderr_thread = threading.Thread(
                target=stream_output,
                args=(process.stderr, stderr_parts, sys.stderr),
            )
            stdout_thread.start()
            stderr_thread.start()
            returncode = process.wait()
            stdout_thread.join()
            stderr_thread.join()
            stdout = "".join(stdout_parts)
            stderr = "".join(stderr_parts)
        else:
            result = subprocess.run(
                cmd_args,
                cwd=work_dir,
                capture_output=True,
                text=True,
            )
            returncode = result.returncode
            stdout = result.stdout
            stderr = result.stderr
    except OSError as error:
        return GitResult(False, str(error), "", None)
    if returncode != 0:
        detail = stderr.strip() or stdout.strip()
        error = detail or f"git exited with status {returncode}"
        return GitResult(False, error, stdout.strip(), returncode)
    return GitResult(True, None, stdout.strip(), returncode)


def git_clone(repo_dir, remoterepo, parent_dir):
    if not repo_dir.exists():
        repo_dir.mkdir(parents=True, exist_ok=True)
        cmd_args = ["clone", "--progress", remoterepo]
        result = git_run(cmd_args, work_dir=parent_dir)
        return result.success, None, result.error
    else:
        return git_pull(repo_dir, remoterepo, parent_dir)


def git_pull(repo_dir, remoterepo, parent_dir):
    print(repo_dir)
    current_branch = git_run(
        ["symbolic-ref", "--quiet", "--short", "HEAD"],
        work_dir=repo_dir,
        show_output=False,
    )
    result = git_run(["pull", "--all"], work_dir=repo_dir)
    if not result.success and current_branch.success:
        error = f"git pull failed on branch '{current_branch.stdout}':\n{result.error}"
        return False, None, error
    return result.success, None, result.error


def git_current_branch(repo_dir, remoterepo, parent_dir):
    result = git_run(["rev-parse", "--abbrev-ref", "HEAD"], work_dir=repo_dir)
    return result.success, None, result.error


def iterate_git(parent_dir: Path, git_command, githubs):
    failures = []
    warnings = []
    for i in githubs:
        project = i[0]
        repo = i[1]
        repo_dir: Path = parent_dir / project / repo
        remoterepo = githuburl.format(project, repo)
        print(f"\n{project}/{repo}")
        try:
            success, warning, error = git_command(
                repo_dir, remoterepo, parent_dir / project
            )
            if warning:
                warnings.append((f"{project}/{repo}", warning))
            if not success:
                failures.append(
                    (f"{project}/{repo}", error or "git command reported failure")
                )
        except Exception as e:
            failures.append((f"{project}/{repo}", str(e)))
    return failures, warnings


# status
if __name__ == "__main__":
    try:
        which = sys.argv[1] if len(sys.argv) > 1 else "work"
        if which == "work":
            githubs = githubs_work
        elif which == "personal":
            githubs = githubs_personal
        else:
            print("Usage: python repos.py [work|personal]")
            sys.exit(1)

        # parent_dir = Path("/Users/danielt/src")
        # parent_dir = Path('C:\\Users\\danielt\\source\\repos')

        homedir = Path.home()
        osname = os.name
        if osname == "nt":
            parent_dir = Path(homedir / "source/repos")
        else:  # posix ... or java?
            parent_dir = Path(homedir / "src")

        print(f"Parent Dir: {parent_dir}\n\n")
        # failures, warnings = iterate_git(parent_dir, git_current_branch, githubs)
        failures, warnings = iterate_git(parent_dir, git_clone, githubs)
        # failures, warnings = iterate_git(parent_dir, git_pull, githubs)

        print("\n\n=============================================")
        if failures:
            print(f"{len(failures)} repo(s) failed:")
            for name, reason in failures:
                indented_reason = reason.replace("\n", "\n    ")
                print(f"  - {name}: {indented_reason}")
        else:
            print("All repos processed successfully.")
        if warnings:
            print(f"\n{len(warnings)} warning(s):")
            for name, reason in warnings:
                print(f"  - {name}: {reason}")
        print("=============================================")
    except Exception as e:
        print("=============================================")
        print("\n\n" + traceback.format_exc())
        print("=============================================")
        print("\n\n" + str(e) + "\n")
        print("=============================================")
        sys.exit(1)
