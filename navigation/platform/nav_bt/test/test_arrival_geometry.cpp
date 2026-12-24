// Host-only checks for the WaitArrival 3D criterion.
#include <nav_bt/arrival_geometry.hpp>

#include <cstdio>

static int failures = 0;

static void check(bool cond, const char* what)
{
  std::printf("%s  %s\n", cond ? "PASS" : "FAIL", what);
  if (!cond) ++failures;
}

int main()
{
  check(nav_bt::arrival_reached(0.10, 0.10, 0.01, 0.20, 0.02),
        "inside XY and Z tolerances reaches");
  check(!nav_bt::arrival_reached(0.0, 0.0, 0.05, 0.20, 0.02),
        "same XY with wrong Z does not reach");
  check(!nav_bt::arrival_reached(0.21, 0.0, 0.0, 0.20, 0.02),
        "outside XY does not reach");
  check(!nav_bt::arrival_reached(0.0, 0.0, 0.0, -0.20, 0.02),
        "negative XY tolerance fails closed");
  check(nav_bt::arrival_reached(0.0, 0.0, 0.0, 0.20, 0.0),
        "zero Z tolerance accepts exact height");
  check(!nav_bt::arrival_reached(0.0, 0.0, 0.001, 0.20, 0.0),
        "zero Z tolerance rejects any height error");
  check(!nav_bt::arrival_reached(NAN, 0.0, 0.0, 0.20, 0.02),
        "NaN measurement fails closed");
  check(nav_bt::arrival_distance_m(3.0, 4.0, 12.0) == 13.0,
        "progress distance is three-dimensional");
  return failures ? 1 : 0;
}
