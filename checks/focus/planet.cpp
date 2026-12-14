// One spherical body, external torque zero. Compare inertial vs rotating-Earth
// angular derivatives, both expressed in the body basis. This is a local
// derivative check, not a new integrator, contact test or multi-body solution.
#include "FGFDMExec.h"
#include "models/FGAccelerations.h"

#include <cmath>
#include <iostream>

int main() {
  using JSBSim::FGColumnVector3;
  using JSBSim::FGMatrix33;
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
  in.vGravAccel.InitMatrix();
  in.J = FGMatrix33(2, 0, 0, 0, 2, 0, 0, 0, 2);
  in.Jinv = in.J.Inverse();
  const auto near = [](double a, double b) { return std::abs(a-b) < 1e-11; };

  // At t=0, express the planet's inertial z axis along body z or body y.
  for (const bool turned : {false, true}) {
    in.Ti2b = turned ? FGMatrix33(1,0,0, 0,0,1, 0,-1,0) : FGMatrix33(1,0,0, 0,1,0, 0,0,1);
    for (const double omega : {0.0, 7.292115e-5}) {
      for (const double p : {-2.0, 2.0}) {
        in.vOmegaPlanet = FGColumnVector3(0, 0, omega);
        in.vPQRi = FGColumnVector3(p, 0, 0);
        in.vPQR = in.vPQRi - in.Ti2b * in.vOmegaPlanet;
        acc->InitializeDerivatives();

        // Independent kinematic oracle: constant inertial roll about x.
        // In the body basis the planet's axis rotates about x at -p.
        const auto rates = [&](double t) {
          const double co = std::cos(p*t), si = std::sin(p*t);
          return turned ? FGColumnVector3(p, -omega*co, omega*si)
                        : FGColumnVector3(p, -omega*si, -omega*co);
        };
        const double h = 1e-5;
        const auto derivative = (rates(h) - rates(-h)) * (0.5 / h);
        const auto earth = acc->GetPQRdot();
        const auto inertial = acc->GetPQRidot();
        if (!near((rates(0)-in.vPQR).Magnitude(), 0.0)
            || !near((earth-derivative).Magnitude(), 0.0)
            || !near(inertial.Magnitude(), 0.0)
            || !near(earth(2), sim.GetPropertyValue("accelerations/qdot-rad_sec2"))
            || !near(earth(3), sim.GetPropertyValue("accelerations/rdot-rad_sec2"))
            || !near(inertial(2), sim.GetPropertyValue("accelerations/qidot-rad_sec2"))
            || !near(inertial(3), sim.GetPropertyValue("accelerations/ridot-rad_sec2"))) return 1;
        std::cout << "axis=" << (turned ? "y" : "z") << " planet=" << omega
                  << " roll=" << p << " inertial_norm=" << inertial.Magnitude()
                  << " qdot=" << earth(2) << " rdot=" << earth(3) << "\n";
      }
    }
  }
}
