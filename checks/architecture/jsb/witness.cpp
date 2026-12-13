// Run from the directory containing fixture.xml. No aircraft or engine assets.
#include "FGFDMExec.h"
#include "models/FGMassBalance.h"

#include <cmath>
#include <iostream>

int main() {
  JSBSim::FGFDMExec sim;
  sim.SetDebugLevel(0);
  const SGPath cwd(".");
  if (!sim.LoadModel(cwd, cwd, cwd, "fixture", false)) return 2;
  sim.SetPropertyValue("ic/h-agl-ft", 10);
  if (!sim.RunIC()) return 2;
  auto mb = sim.GetMassBalance();
  auto near = [](double x, double expected) {
    return std::abs(x - expected) < 1e-8;
  };
  auto observe = [&](const char* step, double x) {
    const double cg = (x + 24.0) / 3.0;
    auto shift = [cg](double position) {
      const double d = (position - cg) / 12.0;
      return d * d;
    };
    const double expected = 10 + shift(0) + shift(x) + shift(24);
    const double actual = mb->GetJ()(2, 2);
    std::cout << step << " cg_in=" << mb->GetXYZcg(1) << " Jyy=" << actual
              << " expected=" << expected << "\n";
    if (!near(mb->GetMass(), 3) || !near(mb->GetXYZcg(1), cg))
      return false;
    return near(actual, expected);
  };
  if (!observe("initial", -24)) return 2;
  sim.SetPropertyValue("inertia/pointmass-location-X-inches", 12);
  if (!sim.Run()) return 2;
  const bool first = observe("first", 12);
  if (!sim.Run()) return 2;
  const bool second = observe("second", 12);
  return first && second ? 0 : 1;
}
