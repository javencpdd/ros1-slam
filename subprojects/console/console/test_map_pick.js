/* Offline tests for support-map click picking.
   Run: node subprojects/console/console/test_map_pick.js */
'use strict';

const fs = require('fs');
const path = require('path');
const M = require('./ui/assets/console/map_pick.js');

let failures = 0;
function check(cond, what) {
  if (!cond) { failures += 1; console.log('FAIL  ' + what); }
  else console.log('PASS  ' + what);
}

const maps = JSON.parse(fs.readFileSync(path.join(__dirname, 'ui/assets/data/maps.json'), 'utf8'));
const open = maps.maps.find((item) => item.id === 'two_floor_nav');
const reference = maps.maps.find((item) => item.kind === 'reference_preview');
const openScene = { id: 'two_floor_open', map_id: 'two_floor_nav' };

check(!!open && !!reference, 'fixtures present in maps.json');
check(open && open.kind === 'support_map' && open.navigable !== false,
      'open map is navigable support map');

const ground = M.pickGoal(open, { x: 5.0, y: 1.0 }, openScene, 0);
check(ground.ok && ground.surface.id === 'ground_floor' &&
      ground.values.join(',') === '5,1,0,0',
      'ground-floor click picks z=0 and preserves yaw');

const upper = M.pickGoal(open, { x: -5.0, y: -2.0 }, openScene, 90);
check(upper.ok && upper.surface.id === 'upper_floor' &&
      upper.surface.z === 1.1 && upper.values.join(',') === '-5,-2,1.1,90',
      'upper-floor click picks highest support surface and keeps yaw');

const step = M.pickGoal(open, { x: 3.6, y: 1.0 }, openScene, 0);
check(step.ok && step.surface.id === 'step01' &&
      step.values.join(',') === '3.6,1,0.11,0',
      'stair click picks the declared step surface');

const outside = M.pickGoal(open, { x: 9.0, y: 0.0 }, openScene, 0);
check(!outside.ok && outside.reason === 'outside_map',
      'outside map bounds rejected');

const referencePick = M.pickGoal(reference, { x: 0.0, y: 0.0 }, openScene, 0);
check(!referencePick.ok && referencePick.reason === 'reference',
      'reference preview is not clickable for goals');

const mismatch = M.pickGoal(open, { x: 5.0, y: 1.0 }, { map_id: 'two_floor_blocked' }, 0);
check(!mismatch.ok && mismatch.reason === 'scene_mismatch' &&
      mismatch.expected === 'two_floor_blocked',
      'scene/map mismatch rejected with expected map id');

const noSurface = {
  id: 'fixture', kind: 'support_map', navigable: true,
  origin: [0, 0, 0], resolution: 1, width: 4, height: 4,
  surfaces: [
    { id: 'hole', z: 0, traversability: 'unsupported',
      footprint: { min_x: 1, max_x: 2, min_y: 1, max_y: 2 } },
    { id: 'floor', z: 0, traversability: 'supported',
      footprint: { min_x: 0, max_x: 0.5, min_y: 0, max_y: 0.5 } },
  ],
};
const hole = M.pickGoal(noSurface, { x: 1.5, y: 1.5 }, null, 0);
check(!hole.ok && hole.reason === 'no_support_surface',
      'non-supported area rejected');

const yawFallback = M.pickGoal(open, { x: 5.0, y: 1.0 }, openScene, 'not-a-number');
check(yawFallback.ok && yawFallback.values[3] === 0,
      'invalid yaw falls back to zero');

const sceneWithEnvelope = Object.assign({}, openScene, {
  envelope: { robot_radius_m: 0.35, robot_height_m: 0.5, min_clearance_m: 0.55 },
});
const nearObstacle = M.pickGoal(open, { x: -5.48, y: -3.55 }, sceneWithEnvelope, 0);
check(!nearObstacle.ok && nearObstacle.reason === 'obstacle' &&
      nearObstacle.obstacle === 'upper_detour_box',
      'obstacle envelope intersects are rejected (failed run regression)');

const clearanceMap = {
  id: 'clearance', kind: 'support_map', navigable: true, origin: [0, 0, 0],
  resolution: 1, width: 4, height: 4, obstacles: [],
  surfaces: [
    { id: 'low', z: 0, traversability: 'supported',
      footprint: { min_x: 0, max_x: 4, min_y: 0, max_y: 4 } },
    { id: 'high', z: 0.4, traversability: 'unsupported',
      footprint: { min_x: 2, max_x: 4, min_y: 0, max_y: 4 } },
  ],
};
const lowUnderHigh = M.pickGoal(clearanceMap, { x: 2.5, y: 1.0 },
  { map_id: 'clearance', envelope: { min_clearance_m: 0.55 } }, 0);
check(!lowUnderHigh.ok && lowUnderHigh.reason === 'clearance',
      'insufficient clearance under another surface rejected');

const wiring = fs.readFileSync(path.join(__dirname, 'ui/assets/console/console.js'), 'utf8');
const html = fs.readFileSync(path.join(__dirname, 'ui/console.html'), 'utf8');
check(html.indexOf('assets/console/map_pick.js') >= 0 &&
      html.indexOf('assets/console/map_pick.js') < html.indexOf('assets/console/console.js'),
      'console.html loads map_pick before console.js');
check(wiring.indexOf('MapPick') >= 0 && wiring.indexOf('fillFreeGoalFromMap') >= 0 &&
      wiring.indexOf('fillFreeGoalFromMap(event)') >= 0,
      'console.js wires map click to free-scenario goal fill');

console.log((failures ? 'FAILED' : 'ALL PASS') + ' (' + failures + ' failures)');
process.exit(failures ? 1 : 0);
