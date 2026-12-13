// Run the actual public helper in two frames. No new dynamics are implemented.
// Two extra *hypothetical* points probe the transfer of a central tensor. They
// are not components loaded into the fixture; they do not themselves move its CG.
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
  auto near = [](double x, double expected) { return std::abs(x - expected) < 1e-8; };

  auto check = [&](double z, double expected) {
    if (!near(mb->GetXYZcg(1), 0) || !near(mb->GetXYZcg(2), 0)
        || !near(mb->GetXYZcg(3), z)) return false;
    const auto one = mb->GetPointmassInertia(1, FGColumnVector3(0, 0, 12));
    if (!near(one(1, 1), expected) || !near(one(2, 2), expected) || !near(one(3, 3), 0))
      return false;

    // Each additional point is 1 slug. Their structural coordinates are in inches.
    const auto a = mb->GetPointmassInertia(1, FGColumnVector3(0, 0, 0));
    const auto b = mb->GetPointmassInertia(1, FGColumnVector3(24, 24, 24));
    const auto shift = mb->GetPointmassInertia(2, FGColumnVector3(12, 12, 12));
    // Distances from their OWN centre: +/-(1, 1, 1) ft in structural axes.
    // In body axes: +/-(-1, 1, -1) ft. Build the whole central matrix once.
    const int signs[] = {-1, 1, -1};
    for (int i = 1; i <= 3; ++i) {
      for (int j = 1; j <= 3; ++j) {
        const double central = i == j ? 4 : -2 * signs[i - 1] * signs[j - 1];
        if (!near(a(i, j) + b(i, j), central + shift(i, j))) return false;
      }
    }
    const double xy = a(1, 2) + b(1, 2);
    const double xz = a(1, 3) + b(1, 3);
    const double yz = a(2, 3) + b(2, 3);
    std::cout << "cg_z_in=" << z << " single_Jxx=" << one(1, 1)
              << " pair_Jxy=" << xy << " pair_Jxz=" << xz << " pair_Jyz=" << yz << "\n";
    return near(xy, 4) && near(yz, 4 - z / 6) && near(xz, -yz);
  };

  if (!check(0, 1)) return 1;
  // Three equal fixture masses; moving one by 18 inches shifts their CG by 6.
  sim.SetPropertyValue("inertia/pointmass-location-Z-inches", 18);
  if (!sim.Run() || !check(6, 0.25)) return 1;

  // If a 1-slug contribution is added to Weight as the bare number 1, the
  // upstream API sees one pound instead. Exercise both values on the stock path.
  auto weight = [&](double lbs) {
    constexpr double scale = 32.174049;
    sim.SetPropertyValue("inertia/pointmass-weight-lbs", lbs);
    if (!sim.Run()) return false;
    const double total = 2 * scale + lbs;
    std::cout << "weight_input_lb=" << lbs << " mass_slug=" << mb->GetMass()
              << " cg_x_in=" << mb->GetXYZcg(1) << " cg_z_in=" << mb->GetXYZcg(3) << "\n";
    return near(mb->GetMass(), total / scale)
           && near(mb->GetXYZcg(1), 24 * (scale - lbs) / total)
           && near(mb->GetXYZcg(3), 18 * lbs / total);
  };
  return weight(1) && weight(32.174049) ? 0 : 1;
}
