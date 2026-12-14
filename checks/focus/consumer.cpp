// Exercise two existing handoffs in isolation; no new flight model or solver.
// The acceleration inputs below are deliberate test values, not outputs of MBD.
#include "FGFDMExec.h"
#include "models/FGAuxiliary.h"
#include "models/FGMassBalance.h"
#include "models/FGPropagate.h"
#include <cmath>
#include <iostream>

int main() {
  using JSBSim::FGColumnVector3;
  const auto near = [](double a, double b) { return std::abs(a-b) < 1e-7; };
  for (bool contact : {false, true}) {
    JSBSim::FGFDMExec sim;
    sim.SetDebugLevel(0);
    const SGPath cwd(".");
    if (!sim.LoadModel(cwd, cwd, cwd, "fixture", false)) return 2;
    sim.SetPropertyValue("ic/h-agl-ft", 10);
    if (!sim.RunIC() || sim.GetHoldDown()) return 2;
    const auto mb = sim.GetMassBalance();
    const auto p = sim.GetPropagate();
    if (!near(mb->GetXYZcg(1), 0)) return 2;
    const auto position = p->GetInertialPosition();
    const auto velocity = p->GetInertialVelocity();

    // Isolate one MassBalance call. No normal propagation between readings.
    sim.SetPropertyValue("inertia/pointmass-location-X-inches", 12);
    mb->in.WOW = contact;
    if (mb->Run(false)) return 2;
    const double dx = (p->GetInertialPosition() - position).Magnitude();
    const double dv = (p->GetInertialVelocity() - velocity).Magnitude();
    std::cout << "WOW=" << contact << " CGx_in=" << mb->GetXYZcg(1)
              << " shift_ft=" << dx << " velocity_change=" << dv << "\n";
    if (!near(mb->GetXYZcg(1), 12) || !near(dx, contact ? 1 : 0) || !near(dv, 0)) return 1;

    if (contact) continue;
    const auto aux = sim.GetAuxiliary();
    aux->in.vPQRi.InitMatrix();
    aux->in.ToEyePt = FGColumnVector3(1, 0, 0);
    for (bool translation : {false, true}) {
      for (bool rotation : {false, true}) {
        aux->in.vBodyAccel = FGColumnVector3(translation ? 3 : 0, 0, 0);
        aux->in.vPQRidot = FGColumnVector3(0, 0, rotation ? 2 : 0);
        if (aux->Run(false)) return 2;
        const auto result = aux->GetPilotAccel();
        std::cout << "body=" << translation << " angular=" << rotation
                  << " eye_x=" << result(1) << " eye_y=" << result(2) << "\n";
        if (!near(result(1), translation ? 3 : 0) || !near(result(2), rotation ? 2 : 0)
            || !near(result(3), 0)) return 1;
      }
    }
  }
}
