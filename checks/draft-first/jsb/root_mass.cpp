// Isolate the denominator used for an internal reaction at the root.
// This is an input contract check on the stock engine, not a multibody solver.
#include "FGFDMExec.h"
#include "models/FGAccelerations.h"

#include <cmath>
#include <iostream>

int main() {
  JSBSim::FGFDMExec sim;
  sim.SetDebugLevel(0);
  const SGPath cwd(".");
  if (!sim.LoadModel(cwd, cwd, cwd, "fixture", false)) return 2;
  sim.SetPropertyValue("ic/h-agl-ft", 10);
  if (!sim.RunIC()) return 2;
  auto acc = sim.GetAccelerations();
  auto near = [](double a, double b) { return std::abs(a - b) < 1e-8; };

  // The XML contains three 1-slug masses. Suppose we separate one payload
  // from the other two and inject a +3 lbf internal force into the root.
  // Its partner sees -3 lbf. Only the root calculation uses the real engine.
  const double combined = acc->in.Mass;
  if (!near(combined, 3.0)) return 2;
  const double root = 2.0;
  const double reaction = 3.0;
  acc->in.Force = JSBSim::FGColumnVector3(reaction, 0.0, 0.0);

  auto observe = [&](double mass, double expected) {
    acc->in.Mass = mass;
    acc->InitializeDerivatives();
    const double body = acc->GetBodyAccel(1);  // force/mass term before gravity
    const double residual = root * body - reaction;
    std::cout << "mass=" << mass << " root_ax=" << body
              << " net_internal_force=" << residual << "\n";
    return near(body, expected) && near(residual, root * expected - reaction);
  };
  return observe(combined, 1.0) && observe(root, 1.5) ? 0 : 1;
}
