// Current API contract: the two velocity derivatives are not interchangeable.
// No force, no gravity and no planetary rotation; only the body axes rotate.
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
  auto& in = acc->in;
  if (sim.GetHoldDown() || !in.MultipliersList->empty()) return 2;
  in.Force.InitMatrix();
  in.Moment.InitMatrix();
  in.vOmegaPlanet.InitMatrix();
  in.vGravAccel.InitMatrix();
  in.vUVW = JSBSim::FGColumnVector3(3.0, 0.0, 0.0);

  for (const double rate : {0.0, 2.0, -2.0}) {
    in.vPQRi = in.vPQR = JSBSim::FGColumnVector3(0.0, 0.0, rate);
    acc->InitializeDerivatives();
    // In a rotating frame v_y(t) = -3 sin(rate*t). In inertial space
    // the velocity remains constant regardless of initial orientation.
    const double body = acc->GetUVWdot(2);
    const double inertial = acc->GetUVWidot().Magnitude();
    std::cout << "rate=" << rate << " body_dv_y=" << body
              << " inertial_norm=" << inertial << "\n";
    if (!(std::abs(body + 3.0 * rate) < 1e-8 && inertial < 1e-8)) return 1;
  }
}
