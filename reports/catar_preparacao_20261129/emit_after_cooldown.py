"""Wait on the real clock, then invoke the ordinary guarded Qatar producer once.

No clock injection, retry reset, inference bypass, or external publication.
Original attempt history and the producer's own guards remain authoritative.
"""
from datetime import datetime, timedelta, timezone
from pathlib import Path
import json
import time

from operacao2026 import cloud, post_qualifying, weekend

ROOT = Path(__file__).resolve().parents[2]
EVENT = ROOT / 'operacao2026/eventos/catar2026.json'
REPORT = Path(__file__).resolve().parent


def utc_now():
    return datetime.now(timezone.utc)


def main():
    event = weekend.load_event(EVENT)
    assert cloud.identity(event) == (2026, 22, 'losail')
    base = ROOT / cloud.STATE / 'forecasts/2026-losail'
    attempts = json.loads((base / 'attempts.json').read_text())
    due = cloud.instant(attempts[-1]['utc']) + timedelta(
        hours=post_qualifying.policy(ROOT)['retry_hours'], seconds=1)
    print(json.dumps({'status': 'waiting_for_native_retry_window',
        'observed_utc': utc_now().isoformat(), 'not_before_utc': due.isoformat(),
        'attempt_history_entries': len(attempts)}), flush=True)
    while utc_now() < due:
        time.sleep(min(30, max(0, (due - utc_now()).total_seconds())))
    state = json.loads((ROOT / cloud.STATE / 'losail-2026/estado.json').read_text())
    started = utc_now().isoformat()
    # prepare reads a fresh real clock itself and rechecks the persisted guard.
    result = post_qualifying.prepare(ROOT, EVENT, state)
    receipt = {'started_at_utc': started, 'completed_at_utc': utc_now().isoformat(),
               'identity': [2026, 22, 'losail'], 'forecast': result}
    with (REPORT / 'emission-result.json').open('x') as output:
        json.dump(receipt, output, ensure_ascii=False, indent=2)
        output.write('\n')
    print(json.dumps({'status': result['status'], 'identity': receipt['identity'],
                      'completed_at_utc': receipt['completed_at_utc']}), flush=True)


if __name__ == '__main__':
    main()
