"""Append observed Qatar qualifying and reviewed FIA declarations, without forecasts.

Run with python -B -m reports.catar_carros_20261129.build from the repository.
Existing events are retained exactly; race results remain explicitly unknown.
"""
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path
import hashlib
import json

from pitwall.data.car_comparison import validate
from pitwall.research.car_comparison import TEAMS, digest, evaluate_driver, legal_q1, team_metric
from . import filter_reference as filters

ROOT = Path(__file__).resolve().parents[2]
REPORT = Path(__file__).resolve().parent
ASSET = ROOT / 'frontend_assets/car_comparison_2026.json'
TEAM_IDS = {'rb': 'racing_bulls', **{k: k for k in TEAMS}}
PAGES = dict(zip(TEAMS, [2, 3, 4, 5, 6, 7, 8, 9, 10, 12, 13]))


def read(path):
    return json.loads(path.read_text())


def checked(path, sha256):
    body = path.read_bytes()
    if hashlib.sha256(body).hexdigest() != sha256:
        raise ValueError(f'Captured source hash mismatch: {path.name}')
    return body


def prepare_laps():
    captures = read(REPORT / 'sources/native-captures.json')
    raw = {}
    for source in captures:
        rows = json.loads(checked(REPORT / source['file'], source['sha256']))
        if not rows or any(r['session_key'] != 11424 or r['meeting_key'] != 1301 for r in rows):
            raise ValueError('Qualifying raw data must match Qatar 2026 meeting and session')
        raw[source['endpoint']] = rows
    if set(raw) != {'laps', 'stints', 'weather', 'race_control'}:
        raise ValueError('The four reviewed qualifying sources are required')
    def loader(rnd, session, endpoint, event):
        if (rnd, session) != (22, 'qualifying'):
            raise ValueError('Only Qatar qualifying is admitted by this receipt')
        return raw[endpoint]
    filters.checked_rows = loader
    return filters.prepare_session({'round': 22, 'meeting_key': 1301,
        'qualifying': {'session_key': 11424, 'date_start': '2026-11-28T18:00:00+00:00'}}, 'qualifying')


def build(previous):
    prior = [e for e in previous['events'] if e['round'] < 22]
    if len(prior) != 21 or previous.get('forecast_input') is not False:
        raise ValueError('The 21 reviewed descriptive events must be preserved')
    laps, quality = prepare_laps()
    if quality['status'] != 'prepared':
        raise ValueError('Incomplete qualifying evidence')
    capture = read(REPORT / 'sources/qualifying.capture.json')
    payload = json.loads(checked(REPORT / 'sources/qualifying.json', capture['sha256']))
    race = payload['MRData']['RaceTable']['Races'][0]
    if (race['season'], race['round'], race['Circuit']['circuitId']) != ('2026', '22', 'losail'):
        raise ValueError('Canonical qualifying belongs to another event')
    rows = race['QualifyingResults']
    if len(rows) != 22 or len({r['number'] for r in rows}) != 22:
        raise ValueError('Exactly 22 distinct observed qualifying entrants are required')
    reviewed = read(REPORT / 'sources/official-qualifying-reviewed.json')
    if reviewed['identity'] != [2026, 22, 'losail']:
        raise ValueError('Reviewed official times belong to another event')
    checked(ROOT / reviewed['source_pdf'], reviewed['sha256'])
    times = {r['number']: r for r in reviewed['rows']}
    if len(times) != 22 or any(times[r['number']]['position'] != r['position'] for r in rows):
        raise ValueError('Official qualifying and canonical entrant ranks differ')
    qrows = [{**r, **times[r['number']], 'No.': r['number'], 'Pos.': r['position'],
              'name': r['Driver']['givenName'] + ' ' + r['Driver']['familyName']} for r in rows]
    reference = min((r for r in qrows if legal_q1(r) is not None), key=legal_q1)
    groups = defaultdict(list)
    for row in qrows:
        team = TEAM_IDS[row['Constructor']['constructorId']]
        groups[team].append({'number': int(row['number']), 'name': row['name'], 'team_id': team,
            'driver_id': row['Driver']['driverId'], 'qualifying_status': row['position'],
            'q1': evaluate_driver(row, reference, laps, quality['wet_or_mixed_session']),
            'race_position': None, 'race_status': None, 'race_points': None,
            'race_is_result_not_pace': True})
    if set(groups) != set(TEAMS) or any(len(ds) != 2 for ds in groups.values()):
        raise ValueError('The observed grid must contain two cars from each of eleven teams')
    technical = next(s for s in read(REPORT / 'sources/car-and-tyre-captures.json')
                     if s['name'] == 'car_presentation')
    checked(REPORT / 'sources/car_presentation.pdf', technical['sha256'])
    teams = []
    for team_id, name in TEAMS.items():
        component = [{'component_original': 'Front Corner',
                      'declared_purpose_original': 'Performance – Flow Conditioning',
                      'geometric_change_original': 'Updated front brake duct deflector',
                      'source_page': 10, 'source_row_number': 1, 'category': 'wheels_brakes',
                      'used_exact_driver_session': None, 'version_id': None}] if team_id == 'audi' else []
        declaration = {'season': 2026, 'round': 22, 'team_id': team_id,
            'no_updates_declared': not component, 'components': component,
            'extraction_method': 'manual review of FIA Doc 12; Audi table and drawing visually verified',
            'event_scope_status': 'source_document_event', 'extraction_status': 'reviewed',
            'status': 'updates_declared' if component else 'no_updates_declared',
            'source_url': technical['url'], 'source_sha256': technical['sha256'],
            'captured_at_utc': technical['captured_at_utc'],
            'source_pages': [10, 11] if team_id == 'audi' else [PAGES[team_id]],
            'usage_per_driver_session': None, 'causal_gain': None}
        drivers = sorted(groups[team_id], key=lambda d: d['number'])
        teams.append({'team_id': team_id, 'name': name, 'drivers': drivers,
            'q1': team_metric(drivers), 'q1_no_flags': team_metric(drivers, True),
            'declaration': declaration, 'full_specification_per_driver_session': None,
            'secu_software': None})
    event = {'season': 2026, 'round': 22, 'event': 'Qatar Grand Prix', 'circuit_id': 'losail',
        'date': '2026-11-29', 'meeting_key': 1301, 'qualifying_session_key': 11424,
        'wet_or_mixed_qualifying': quality['wet_or_mixed_session'],
        'reference': {'number': int(reference['number']), 'name': reference['name'],
                      'q1_seconds': legal_q1(reference)}, 'race_result_status': 'not_observed',
        'source': {'qualifying_url': 'https://www.fia.com/system/files/decision-document/2026_qatar_grand_prix_-_final_qualifying_classification.pdf',
            'qualifying_data_url': capture['url'], 'race_url': None,
            'qualifying_captured_at_utc': reviewed['captured_at_utc'],
            'qualifying_capture_date_utc': reviewed['captured_at_utc'][:10],
            'qualifying_last_verified_at_utc': None, 'qualifying_sha256': reviewed['sha256'],
            'canonical_rank_sha256': capture['sha256']},
        'teams': teams}
    result = {**previous, 'through_round': 22, 'events': prior + [event],
              'built_at_utc': datetime.now(timezone.utc).isoformat()}
    result['source_inputs'] = [s for s in previous['source_inputs']
                              if not s['path'].startswith('reports/catar_carros_20261129/')]
    inputs = {path.name: {'path': str(path.relative_to(ROOT)),
                         'sha256': hashlib.sha256(path.read_bytes()).hexdigest()}
              for path in (REPORT / 'sources').iterdir() if path.is_file()}
    # Publisher HTML bodies are retained in the local audit archive, not
    # redistributed. Their original hashes remain provenance references;
    # the qualifying calculations do not read those bodies.
    for source in read(REPORT / 'sources/car-and-tyre-captures.json'):
        if source['name'].startswith('pirelli_'):
            name = source['name'] + '.html'
            inputs.setdefault(name, {'path': str((REPORT/'sources'/name).relative_to(ROOT)),
                                     'sha256': source['sha256']})
    result['source_inputs'].extend(inputs[name] for name in sorted(inputs))
    result['content_sha256'] = digest(result)
    validate(result)
    return result, laps, quality


def main():
    asset, laps, quality = build(read(ASSET))
    for path, value in [(ASSET, asset), (REPORT / 'filtered-laps.json', laps),
                        (REPORT / 'qualifying-quality.json', quality)]:
        path.write_text(json.dumps(value, ensure_ascii=False, indent=2, allow_nan=False)
                        + ('\n' if path != ASSET else ''))
    print(json.dumps({'round': 22, 'teams': 11, 'drivers': 22,
        'eligible_drivers': sum(d['q1']['eligible'] for t in asset['events'][-1]['teams'] for d in t['drivers']),
        'race_results': 'not_observed', 'forecast_input': False,
        'content_sha256': asset['content_sha256']}))


if __name__ == '__main__':
    main()
