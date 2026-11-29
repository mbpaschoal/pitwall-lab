"""Independent read-only artifact checks after the native producer finishes.

No collection, fitting, inference, registration, projection or publication.
The resulting receipt proves local artifacts only; served acceptance is separate.
"""
from datetime import datetime, timedelta, timezone
from pathlib import Path
import csv
import hashlib
import json

ROOT=Path(__file__).resolve().parents[2]
REPORT=Path(__file__).resolve().parent


def read(path):
    return json.loads(path.read_text())


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def utc(text):
    value=datetime.fromisoformat(text.replace('Z','+00:00'))
    assert value.tzinfo is not None
    return value


def main():
    checked=datetime.now(timezone.utc)
    baseline=read(REPORT/'frozen-baseline.json')
    assert all(sha(ROOT/name)==digest for name,digest in baseline['files'].items())
    previous=read(REPORT/'previous-registry.json')
    registry=read(ROOT/'operacao2026/eventos/emissoes_registradas.json')
    assert registry[:len(previous)]==previous and len(registry)==len(previous)+1
    matching=[r for r in registry if (r['temporada'],r['rodada'],r['circuito_id'])==(2026,22,'losail')]
    assert len(matching)==1
    declaration=matching[0]
    assert declaration['modo']=='PROSPECTIVO'
    directory=ROOT/declaration['diretorio']
    manifest=read(directory/'manifesto.json')
    assert manifest['evento']==dict(temporada='2026',rodada='22',circuito_id='losail')
    assert manifest['modo']=='PROSPECTIVO'
    assert manifest['modelos']['modelo']==baseline['files']['models/modelo_v1/modelo.joblib']
    assert manifest['git']['componentes_limpos'] and manifest['git']['componentes_rastreados']
    for name,digest in manifest['hashes_saidas'].items():
        assert sha(directory/name)==digest,name
    with (directory/'probabilidades.csv').open() as source:
        rows=list(csv.DictReader(source))
    assert len(rows)==len({r['piloto_id'] for r in rows})==22
    assert 'rafael_camara' in {r['piloto_id'] for r in rows}
    assert 'ocon' not in {r['piloto_id'] for r in rows}
    assert all(0<=float(r['probabilidade_modelo'])<=1 for r in rows)
    assert {int(r['ranking_modelo']) for r in rows}==set(range(1,23))
    start=utc(manifest['sessao_qualifying_inicio_utc'])
    end=utc(manifest['sessao_qualifying_encerrada_utc'])
    obtained=utc(manifest['obtido_classificacao_utc'])
    cutoff=utc(manifest['corte_utc']);emitted=utc(manifest['emitido_em_utc'])
    race=utc('2026-11-29T16:00:00Z');publication_deadline=race-timedelta(hours=1)
    assert start<end<=obtained<=cutoff<=emitted<=checked<publication_deadline
    assert manifest['corte_temporal']['resultado_alvo_incluido'] is False
    assert utc(manifest['corte_temporal']['corrida_programada_em_utc'])==race
    for source in manifest['fontes']:
        assert utc(source['obtido_em_utc'])<=cutoff
    history=read(directory/'historicos.json')['resultados_lidos']
    assert all(not (int(r['evento'][0])==2026 and int(r['evento'][1])>=22) for r in history)
    base=ROOT/'data/operacao_2026/fins_de_semana/forecasts/2026-losail'
    attempts=read(base/'attempts.json')
    assert len(attempts)==2 and attempts[0]['status']=='blocked' and attempts[1]['status']=='prepared'
    assert utc(attempts[1]['utc'])>=utc(attempts[0]['utc'])+timedelta(hours=2)
    prepared=read(base/'prepared.json')
    assert prepared['declaration']==declaration
    assert all(sha(ROOT/name)==digest for name,digest in prepared['files'].items())
    asset=read(ROOT/'frontend_assets/race_weekend.json')
    event=next(r for r in asset['dados_2026']['corridas'] if r['rodada']==22)
    assert event['circuito_id']=='losail' and event['estado_previsao']=='previsao_registrada'
    assert event['emissao_sha256']==sha(directory/'manifesto.json')
    projected=[r for r in asset['dados_2026']['previsoes'] if r['rodada']==22]
    assert len(projected)==22 and all(r.get('resultado_observado') is None for r in projected)
    source_rows={r['piloto_id']:r for r in rows}
    assert all(r['probabilidade_modelo']==float(source_rows[r['piloto_id']]['probabilidade_modelo']) for r in projected)
    receipt=dict(schema='pitwall-qatar-emission-audit-v1',status='passed',scope='local immutable emission and projection; not public-host acceptance',
        checked_at_utc=checked.isoformat(),identity=[2026,22,'losail'],declaration=declaration,
        frozen_files_unchanged=len(baseline['files']),previous_registry_entries_preserved=len(previous),
        drivers=22,probability_sha256=sha(directory/'probabilidades.csv'),manifest_sha256=sha(directory/'manifesto.json'),
        emitted_at_utc=manifest['emitido_em_utc'],cutoff_utc=manifest['corte_utc'],publication_deadline_utc=publication_deadline.isoformat(),
        attempts=attempts,artwork_coverage=prepared['artwork_coverage'],target_or_future_results_used=False)
    with (REPORT/'emission-audit.json').open('x') as output:
        json.dump(receipt,output,ensure_ascii=False,indent=2);output.write('\n')
    print(json.dumps(receipt,ensure_ascii=False))


if __name__=='__main__':
    main()
