// Compatibility check for the stock XML loader, not a new parser.
// Run via build_probe.py in an empty temporary working directory.
#include "FGFDMExec.h"
#include "models/FGMassBalance.h"
#include "input_output/FGLog.h"

#include <cmath>
#include <filesystem>
#include <fstream>
#include <iostream>
#include <string>

bool check(const std::string& model, const char* version, bool body, bool ground, bool aero) {
  const std::string filename = model + ".xml";
  if (std::filesystem::exists(filename)) return false;
  std::ofstream out(filename);
  out << "<?xml version=\"1.0\"?>\n<fdm_config version=\"" << version << "\" name=\"schema probe\" release=\"ALPHA\">\n"
      << R"(<metrics/>
  <mass_balance>
    <ixx unit="SLUG*FT2">10</ixx>
    <iyy unit="SLUG*FT2">10</iyy>
    <izz unit="SLUG*FT2">10</izz>
    <emptywt unit="LBS">32.174049</emptywt>
    <location name="CG" unit="IN"><x>0</x><y>0</y><z>0</z></location>
)";
  if (body) out << R"(<body name="rod">
      <mass unit="SLUG">1</mass>
      <joint type="revolute" parent="root"/>
    </body>
)";
  out << "</mass_balance>\n";
  if (ground) out << "<ground_reactions/>\n";
  if (aero) out << "<aerodynamics/>\n";
  out << "</fdm_config>\n";
  out.close();
  if (!out) return false;

  JSBSim::FGFDMExec sim;
  sim.SetDebugLevel(0);
  const SGPath cwd(".");
  const bool loaded = sim.LoadModel(cwd, cwd, cwd, model, false);
  std::cout << "loader=" << model << " loaded=" << loaded;
  if (!loaded) {
    std::cout << "\n";
    return !ground;
  }
  try {
    sim.SetPropertyValue("ic/h-agl-ft", 10);
    if (!sim.RunIC()) return false;
  } catch (const JSBSim::LogException& error) {
    std::cout << " RunIC=axis-error\n";
    return !aero && ground && std::string(error.what()).find("proper axis type") != std::string::npos;
  }
  const double mass = sim.GetMassBalance()->GetMass();
  std::cout << " mass_slug=" << mass << "\n";
  return ground && aero && std::abs(mass - 1) < 1e-8;
}

int main() {
  return check("base", "2.0", false, true, true)
      && check("missing-ground", "2.0", true, false, false)
      && check("missing-aero", "2.0", true, true, false)
      && check("body-v2", "2.0", true, true, true)
      && check("body-v3", "3.0", true, true, true) ? 0 : 1;
}
