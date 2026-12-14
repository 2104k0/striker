// JSBSim x14: represent each body by actual points, rather than computing
// R I R^T. Probe the pinned public helper at the composite centre. The fixture
// provides an origin, not the masses of this separate thought experiment.
#include "FGFDMExec.h"
#include "models/FGMassBalance.h"

#include <cmath>
#include <iostream>

int main() {
  using JSBSim::FGColumnVector3;
  JSBSim::FGFDMExec sim;
  sim.SetDebugLevel(0);
  const SGPath cwd(".");
  if (!sim.LoadModel(cwd, cwd, cwd, "fixture", false)) return 2;
  sim.SetPropertyValue("ic/h-agl-ft", 10);
  if (!sim.RunIC()) return 2;
  auto mb = sim.GetMassBalance();
  auto near = [](double a, double b) { return std::abs(a - b) <= 1e-12; };
  for (int i = 1; i <= 3; ++i) if (!near(mb->GetXYZcg(i), 0)) return 2;

  // Each pair with total mass 1/3 slug has second moment S_i = r_i^2 / 3.
  // Jxx = Sy + Sz, etc. Hence root J=diag(1,1,1) and child J=diag(2,3,4).
  const double S[2][3] = {{0.5, 0.5, 0.5}, {2.5, 1.5, 0.5}};
  auto check = [&](double deg, double xx, double yy, double zz, double xz) {
    double J[3][3]{};
    double first[3]{};
    for (int body : {0, 1}) {
      const double theta = body * deg * std::acos(-1.0) / 180.0;
      const double c = std::cos(theta), s = std::sin(theta);
      for (int i = 0; i < 3; ++i) {
        for (double sign : {-1.0, 1.0}) {
          double p[3]{};
          p[i] = sign * std::sqrt(3.0 * S[body][i]);
          // Active +y rotation, structural centres x=0,1 ft relative to root.
          const double x = body + c * p[0] + s * p[2];
          const double y = p[1], z = -s * p[0] + c * p[2];
          first[0] += x / 6; first[1] += y / 6; first[2] += z / 6;
          // Place composite CG at fixture origin. Convert structural ft to inches.
          const FGColumnVector3 r(12 * (x - 0.5), 12 * y, 12 * z);
          const auto one = mb->GetPointmassInertia(1.0 / 6.0, r);
          for (int u = 0; u < 3; ++u)
            for (int v = 0; v < 3; ++v) J[u][v] += one(u + 1, v + 1);
        }
      }
    }
    const double target[3][3] = {{xx, 0, xz}, {0, yy, 0}, {xz, 0, zz}};
    for (int u = 0; u < 3; ++u) {
      if (!near(12 * first[u] / 2, u == 0 ? 6.0 : 0.0)) return false;
      for (int v = 0; v < 3; ++v) if (!near(J[u][v], target[u][v])) return false;
    }
    std::cout << "Ry=" << deg << " cg_x_in=" << 12 * first[0] / 2
              << " diag=" << J[0][0] << "," << J[1][1] << "," << J[2][2]
              << " J(1,3)=" << (near(J[0][2], 0) ? 0 : J[0][2]) << "\n";
    return true;
  };

  return check(90, 5, 4.5, 3.5, 0) && check(-90, 5, 4.5, 3.5, 0)
      && check(45, 4, 4.5, 4.5, 1) && check(-45, 4, 4.5, 4.5, -1) ? 0 : 1;
}
