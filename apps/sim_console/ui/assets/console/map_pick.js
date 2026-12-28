/* Support-map click picking for the free-scenario goal field.
   Pure coordinate/surface logic, no DOM dependency, testable under node. */
(function (root, factory) {
  'use strict';
  var api = factory();
  if (typeof module === 'object' && module.exports) module.exports = api;
  else root.MapPick = api;
})(typeof globalThis !== 'undefined' ? globalThis : this, function () {
  'use strict';

  function finite(value) {
    return typeof value === 'number' ? isFinite(value) : (value !== null && value !== '' && isFinite(Number(value)));
  }

  function round(value, digits) {
    var factor = Math.pow(10, digits);
    return Math.round(Number(value) * factor) / factor;
  }

  function surfaceAt(map, x, y) {
    var surfaces = map && Array.isArray(map.surfaces) ? map.surfaces : [];
    var best = null;
    surfaces.forEach(function (surface) {
      if (!surface || surface.traversability !== 'supported') return;
      var footprint = surface.footprint;
      if (!footprint || !finite(footprint.min_x) || !finite(footprint.max_x) ||
          !finite(footprint.min_y) || !finite(footprint.max_y) || !finite(surface.z)) return;
      if (x < Number(footprint.min_x) || x > Number(footprint.max_x) ||
          y < Number(footprint.min_y) || y > Number(footprint.max_y)) return;
      var z = Number(surface.z);
      if (!best || z > best.z) best = { surface: surface, z: z };
    });
    return best;
  }

  function obstacleAt(map, x, y, z, envelope) {
    var obstacles = map && Array.isArray(map.obstacles) ? map.obstacles : [];
    var env = envelope || {};
    var radius = finite(env.robot_radius_m) ? Number(env.robot_radius_m) : 0;
    var height = finite(env.robot_height_m) ? Number(env.robot_height_m) : 0;
    for (var i = 0; i < obstacles.length; i++) {
      var obstacle = obstacles[i];
      if (!obstacle || !Array.isArray(obstacle.min) || !Array.isArray(obstacle.max)) continue;
      var min = obstacle.min, max = obstacle.max;
      if (!finite(min[0]) || !finite(min[1]) || !finite(min[2]) ||
          !finite(max[0]) || !finite(max[1]) || !finite(max[2])) continue;
      if (x >= Number(min[0]) - radius && x <= Number(max[0]) + radius &&
          y >= Number(min[1]) - radius && y <= Number(max[1]) + radius &&
          z >= Number(min[2]) - height && z <= Number(max[2]) - 1e-9) {
        return obstacle;
      }
    }
    return null;
  }

  function hasClearance(map, x, y, z, minClearance) {
    if (!finite(minClearance) || Number(minClearance) <= 2e-9) return true;
    var clearance = Number(minClearance);
    var surfaces = map && Array.isArray(map.surfaces) ? map.surfaces : [];
    for (var i = 0; i < surfaces.length; i++) {
      var surface = surfaces[i];
      var footprint = surface && surface.footprint;
      if (!footprint || !finite(surface.z)) continue;
      var height = Number(surface.z) - z;
      if (!(height > 1e-9 && height < clearance - 1e-9)) continue;
      if (x >= Number(footprint.min_x) && x <= Number(footprint.max_x) &&
          y >= Number(footprint.min_y) && y <= Number(footprint.max_y)) {
        return false;
      }
    }
    return true;
  }

  function pickGoal(map, point, scene, yaw) {
    if (!map || map.navigable === false || map.kind !== 'support_map') {
      return { ok: false, reason: 'reference' };
    }
    if (scene && scene.map_id && scene.map_id !== map.id) {
      return { ok: false, reason: 'scene_mismatch', expected: scene.map_id, map_id: map.id };
    }
    var origin = map.origin;
    var resolution = Number(map.resolution);
    var width = Number(map.width);
    var height = Number(map.height);
    if (!Array.isArray(origin) || !finite(origin[0]) || !finite(origin[1]) ||
        !(resolution > 0) || !(width > 0) || !(height > 0)) {
      return { ok: false, reason: 'bad_map' };
    }
    var x = Number(point && point.x);
    var y = Number(point && point.y);
    if (!finite(x) || !finite(y)) return { ok: false, reason: 'outside_map' };
    var minx = Number(origin[0]);
    var maxx = minx + width * resolution;
    var miny = Number(origin[1]);
    var maxy = miny + height * resolution;
    if (x < minx || x > maxx || y < miny || y > maxy) {
      return { ok: false, reason: 'outside_map' };
    }
    var found = surfaceAt(map, x, y);
    if (!found) return { ok: false, reason: 'no_support_surface' };
    var envelope = scene && scene.envelope ? scene.envelope : {};
    var obstacle = obstacleAt(map, x, y, found.z, envelope);
    if (obstacle) {
      return { ok: false, reason: 'obstacle',
               obstacle: obstacle.obstacle_id || 'obstacle' };
    }
    if (!hasClearance(map, x, y, found.z, envelope.min_clearance_m)) {
      return { ok: false, reason: 'clearance' };
    }
    var yawValue = finite(yaw) ? Number(yaw) : 0;
    var values = [round(x, 2), round(y, 2), round(found.z, 2), round(yawValue, 3)];
    return {
      ok: true,
      reason: 'ok',
      surface: { id: found.surface.id || '', z: found.z },
      values: values,
      point: { x: values[0], y: values[1], z: values[2], yaw: values[3] }
    };
  }

  return {
    surfaceAt: surfaceAt,
    pickGoal: pickGoal
  };
});
