"""Compile the tested JSBSim revision in a temporary directory, run the CG fixture.

Requires a local Git checkout, Python 3.12+, GCC/G++ with C++17 and system
Expat headers/library. No build scripts, package downloads or aircraft assets.
"""
from argparse import ArgumentParser
from concurrent.futures import ThreadPoolExecutor
from io import BytesIO
from pathlib import Path
import os
import shutil
import subprocess
import tarfile
import tempfile

REV = "b67c47b0530c66e3a15d2c40d6c210f1272a911b"
HERE = Path(__file__).resolve().parent


def reproduce(repo, work, root_mass=False, transfer=False, frames=False, orientation=False, scheme=False, schema=False,
              coaxial=False, planet=False, constraint=False, consumer=False):
    data = subprocess.check_output(
        ["git", "--no-replace-objects", "-C", str(repo), "archive", "--format=tar", REV, "src"]
    )
    with tarfile.open(fileobj=BytesIO(data), mode="r:") as tar:
        if not all(m.isfile() or m.isdir() for m in tar):
            raise ValueError("Unexpected links in the pinned source tree")
        tar.extractall(work, filter="data")
    src = work / "src"
    sources = sorted(p for p in src.rglob("*")
                     if p.suffix in (".cpp", ".cxx") and p.name != "JSBSim.cpp"
                     and p.name in (p.parent / "CMakeLists.txt").read_text(encoding="utf-8"))
    sources += [src / "models/atmosphere/MSIS" / f for f in ("nrlmsise-00.c", "nrlmsise-00_data.c")]
    if len(sources) != 105:
        raise ValueError("Unexpected number of library source files")
    cpp = ["g++", "-std=c++17", "-O0", "-I", str(src), "-DSYSTEM_EXPAT",
           '-DJSBSIM_VERSION="1.3.4.dev1"']

    def build(source):
        obj = work / ("_".join(source.relative_to(src).parts) + ".o")
        compiler = ["gcc", "-O0"] if source.suffix == ".c" else cpp
        subprocess.run(compiler + ["-c", str(source), "-o", str(obj)], cwd=work, check=True)
        return str(obj)

    print(f"Compiling {len(sources)} source files at {REV}...", flush=True)
    with ThreadPoolExecutor(2) as pool:
        objects = list(pool.map(build, sources))
    shutil.copyfile(HERE / "fixture.xml", work / "fixture.xml")
    exe = work / "witness"
    subprocess.run(cpp + [str(HERE / "witness.cpp"), *objects, "-o", str(exe), "-lexpat", "-lm"],
                   cwd=work, check=True)
    result = subprocess.run([str(exe)], cwd=work, env=dict(os.environ, JSBSIM_DEBUG="0"),
                            timeout=15, capture_output=True, text=True)
    print(result.stdout.strip())
    expected = [
        "initial cg_in=0 Jyy=18 expected=18",
        "first cg_in=12 Jyy=15 expected=12",
        "second cg_in=12 Jyy=12 expected=12",
    ]
    if result.returncode != 1 or result.stdout.splitlines()[-3:] != expected:
        raise RuntimeError(f"Different result ({result.returncode}): {result.stderr}")
    print("Reproduced the first-step discrepancy, not an engine correctness pass.")

    for name, enabled in (("root_mass", root_mass), ("transfer", transfer),
                          ("frames", frames), ("orientation", orientation), ("scheme", scheme),
                          ("schema", schema), ("coaxial", coaxial), ("planet", planet),
                          ("constraint", constraint), ("consumer", consumer)):
        if not enabled:
            continue
        folder = "draft-first/jsb" if name in ("root_mass", "transfer", "frames") else "focus"
        test = HERE.parent.parent / folder / (name + ".cpp")
        probe = work / name
        subprocess.run(cpp + [str(test), *objects, "-o", str(probe), "-lexpat", "-lm"],
                       cwd=work, check=True)
        subprocess.run([str(probe)], cwd=work, env=dict(os.environ, JSBSIM_DEBUG="0"),
                       timeout=15, check=True)


if __name__ == "__main__":
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("checkout", type=Path)
    parser.add_argument("--root-mass", action="store_true", help="Also test the root-only reaction denominator")
    parser.add_argument("--transfer", action="store_true", help="Also test tensor origin and axis signs")
    parser.add_argument("--frames", action="store_true", help="Also test the two velocity derivatives")
    parser.add_argument("--orientation", action="store_true", help="Compare signed rotations at 90 and 45 degrees")
    parser.add_argument("--scheme", action="store_true", help="Run the integration schemes on a scalar oscillator")
    parser.add_argument("--schema", action="store_true", help="Exercise required elements and XML version checking")
    parser.add_argument("--coaxial", action="store_true", help="Compare joint reaction to a reduced torque")
    parser.add_argument("--planet", action="store_true", help="Distinguish inertial and Earth angular rates")
    parser.add_argument("--constraint", action="store_true", help="Check a moving distance constraint")
    parser.add_argument("--consumer", action="store_true", help="Test auxiliary acceleration and CG handoffs")
    args = parser.parse_args()
    with tempfile.TemporaryDirectory() as tmp:
        reproduce(args.checkout, Path(tmp), args.root_mass, args.transfer, args.frames, args.orientation,
                  args.scheme, args.schema, args.coaxial, args.planet, args.constraint, args.consumer)
