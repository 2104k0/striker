// Two concentric rigid bodies, one free axis, at rest. The motor applies
// +u to the moving part and -u to the base. Zero external torque.
// Only the stock root angular derivative is exercised in JSBSim here.
// The second body's exact response follows from its independent moment balance.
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
  in.vOmegaPlanet.InitMatrix();
  in.vGravAccel.InitMatrix();
  in.vPQRi.InitMatrix();
  in.vPQR.InitMatrix();

  const auto near = [](double a, double b) { return std::abs(a-b) < 1e-10; };
  const auto root = [&](double inertia, double torque) {
    in.J = JSBSim::FGMatrix33(inertia, 0, 0, 0, inertia, 0, 0, 0, inertia);
    in.Jinv = in.J.Inverse();
    in.Moment = JSBSim::FGColumnVector3(0, 0, torque);
    acc->InitializeDerivatives();
    return acc->GetPQRidot(3);
  };
  // Inertias in slug ft^2; torques in lbf ft; angular accelerations in rad/s^2.
  for (const double jb : {4.0, 1.0}) {
    const double jc = 5.0 - jb;
    for (const double u : {2.0, -2.0}) {
      const double child = u / jc;
      const double reference = -u / jb;
      const double relative = child - reference;
      const double split = root(jb, -u);
      const double mixed = root(jb+jc, -u);
      // 0 = (jb+jc)*alpha_base + jc*alpha_relative. This replacement
      // requires a coupled solution, NOT an additional physical reaction.
      const double reduced = root(jb+jc, -jc*relative);
      const auto residual = [&](double a) { return jb*a + jc*child; };
      std::cout << "J_base=" << jb << " J_child=" << jc << " u=" << u
                << " split=" << split << " mixed=" << mixed
                << " reduced=" << reduced << " mixed_residual=" << residual(mixed) << "\n";
      if (!(near(split, reference) && near(reduced, reference)
            && near(residual(split), 0.0) && near(residual(reduced), 0.0)
            && near(residual(mixed), u*jc/(jb+jc)) && !near(mixed, reference))) return 1;
    }
  }
}
