"""Validate a field document and construct its in-memory support geometry."""
import re

from targets.lite3.paths import ROOT
from navigation_interfaces import validator

SITE = 'lite3.site/v1'


def check(ok, message):
    if not ok:
        raise ValueError(message)


def planner_map(site):
    """Build only the in-memory geometry required by the navigation algorithm."""
    check(isinstance(site, dict) and site.get('schema') == SITE, '需要 Lite3 现场地图')
    base = {'schema', 'name', 'survey', 'layers', 'origin', 'cell_m', 'size', 'stacked', 'obstacles'}
    paired = {'pair_id', 'prior_sha256', 'quality_sha256', 'transform_sha256'}
    check(set(site) in (base, base | paired), '现场图字段不匹配')
    survey = site['survey']
    check(isinstance(survey, dict) and set(survey) == {'id', 'revision', 'cloud', 'sha256'}
          and type(survey['revision']) is int and survey['revision'] > 0, '现场图来源不匹配')
    cloud = survey['cloud']
    check(isinstance(cloud, dict) and set(cloud) == {'uri', 'sha256'}
          and re.fullmatch(r'[a-z0-9_]{1,48}', survey['id'])
          and not survey['id'].startswith(('selfbuilt_', 'mapped_'))
          and re.fullmatch(r'[a-f0-9]{64}', survey['sha256'])
          and re.fullmatch(r'[a-f0-9]{64}', cloud.get('sha256', ''))
          and cloud['uri'].startswith('pcd://'), '需要带来源和校验值的现场点云')
    layers = [dict(layer['properties'], surface_id=layer['id'], z_reference=layer['z'],
                   cells=dict(encoding='rle', runs=layer['rows'])) for layer in site['layers']]
    check(layers and all(s['cells']['runs'] for s in layers), '缺少实测栅格')
    value = dict(schema_version=3, map_id=survey['id'], map_version=survey['revision'],
                 frame='map', kind='support_map', source=cloud, origin=site['origin'],
                 resolution=site['cell_m'], extent=site['size'], surfaces=layers,
                 cell_states=['free', 'occupied', 'unknown'], unknown_policy='unknown_not_traversable',
                 multiple_surfaces_per_xy=site['stacked'], obstacles=site['obstacles'])
    try:
        validator.validate('map', value, allow_obstacles=True)
    except validator.ContractError as error:
        raise ValueError('现场地图验证失败 ' + str(error)) from error
    return value
