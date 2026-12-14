"""One-row test of the v13 PGS update versus the actual pinned JSBSim loop.

Compile only the iteration in FGAccelerations.cpp with a scalar fixture that
provides the already-normalised matrix. No multibody solver is implemented.
"""
import argparse
from hashlib import sha256
from pathlib import Path
import subprocess
import tempfile


def fixture(repo):
    raw = (repo / "src/models/FGAccelerations.cpp").read_bytes()
    if sha256(raw).hexdigest() != "06ff08e3b8b7dba41cd4d36db0e4c15078652e9c6876c553e9a0393e2d314ad1":
        raise ValueError("Check out JSBSim b67c47b0530c66e3a15d2c40d6c210f1272a911b")
    loop = "\n".join(raw.decode().splitlines()[290:308])
    return r"""
#include <algorithm>
#include <cmath>
#include <iostream>

double Constrain(double lo, double value, double hi) {
    return std::clamp(value, lo, hi);
}

int main() {
    using std::fabs;
    // 2*x=1. The source divides matrix rows and RHS by the diagonal first.
    const unsigned n = 1;
    struct Row { double Min, value, Max; } row{-100., 0., 100.};
    Row* multipliers[]{&row};
    const double rhs[]{0.5}, a[]{1.};
""" + loop + r"""
    // Literal proposed update: off-diagonal sum is empty for one row.
    double x = 0;
    for (int iter = 1; iter <= 50; ++iter) {
        double delta = (1.0 - 0.0) / 2.0;
        x = Constrain(row.Min, x + delta, row.Max);
        if (iter == 1 || iter == 2 || iter == 50)
            std::cout << iter << " steps: proposal=" << x << ", residual=" << 2*x - 1 << '\n';
        if (fabs(delta) < 1E-5) break;
    }
    std::cout << "pinned loop=" << row.value << ", residual=" << 2*row.value - 1 << '\n';
    return !(row.value == 0.5 && x == 25.0);
}
"""


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("repo", type=Path)
    source = fixture(parser.parse_args().repo)
    with tempfile.TemporaryDirectory() as work:
        exe = Path(work) / "one-row"
        subprocess.run(["g++", "-std=c++17", "-x", "c++", "-", "-o", str(exe)], input=source,
                       encoding="utf-8", cwd=work, check=True)
        subprocess.run([str(exe)], cwd=work, check=True)
