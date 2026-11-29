"""Exact filtering functions from the reviewed 2026-11-23 observational study.

Only prepare_session(event, 'qualifying') is used in this Qatar receipt.
checked_rows is supplied by build.py and verifies captured hashes and event identity.
Original artifact SHA-256: f7fb2b7023ccaa82bdee09f1cbf20882cc253b57391f55bd422f8dfdc0fed7a1
"""
from bisect import bisect_right
from collections import Counter, defaultdict
from datetime import datetime
import math
import statistics as stats
import numpy as np
DRY={'SOFT','MEDIUM','HARD'}


def timestamp(value):
    if not value:return None
    try:
        dt=datetime.fromisoformat(value.replace('Z','+00:00'))
        return dt.timestamp() if dt.tzinfo is not None else None
    except (ValueError,AttributeError):return None

def numeric(x):return isinstance(x,(int,float)) and not isinstance(x,bool) and math.isfinite(x)

def med(xs):return float(stats.median(xs)) if xs else None

def stint_for(lap,stints):
    found=[s for s in stints if s['driver_number']==lap['driver_number'] and s.get('lap_start') is not None
           and s.get('lap_end') is not None and s['lap_start']<=lap['lap_number']<=s['lap_end']]
    return found[0] if len(found)==1 else None

def control_windows(control,end):
    """Intervalos conservadores de SC/VSC, bandeira vermelha e amarelas locais."""
    opened={};windows=[];unparsed=[]
    for row in sorted(control,key=lambda r:r['date']):
        t=timestamp(row.get('date'))
        if t is None:continue
        message=(row.get('message') or '').upper();flag=(row.get('flag') or '').upper()
        cat=row.get('category');scope=row.get('scope');sector=row.get('sector')
        if cat=='SafetyCar':
            if 'DEPLOYED' in message:opened.setdefault('sc',t)
            elif 'ENDING' in message or 'IN THIS LAP' in message:
                if 'sc' in opened:windows.append((opened.pop('sc'),t,'sc_vsc'))
            elif not any(x in message for x in ('ENABLED','DISABLED','PIT','LAPPED','OVERTAKE','POSITION')):unparsed.append(row)
        if flag=='RED' or message=='SESSION ABORTED':opened.setdefault('red',t)
        if message in ('SESSION STARTED','SESSION RESUMED') or flag=='GREEN':
            if 'red' in opened:windows.append((opened.pop('red'),t,'red'))
        if flag in ('YELLOW','DOUBLE YELLOW'):
            key=('yellow',scope,sector);opened.setdefault(key,t)
        if flag=='CLEAR':
            keys=[k for k in opened if isinstance(k,tuple) and (scope=='Track' or k==('yellow',scope,sector))]
            for key in keys:windows.append((opened.pop(key),t,'yellow'))
    for k,t in opened.items():windows.append((t,end,'unclosed_'+str(k)))
    return windows,unparsed

def overlaps(start,end,windows):
    return any(start<b and end>a for a,b,_ in windows)

def weather_at(start,end,weather):
    """Requer medicoes proximas nos dois extremos; nao converte ausencia em seco."""
    rows=weather['rows'];times=weather['times']
    first=bisect_right(times,start)-1;last=bisect_right(times,end)-1
    if first<0 or last<0:return None
    if start-times[first]>120 or end-times[last]>120:return None
    selected=rows[first:last+1]
    if not selected or any(not numeric(x.get('rainfall')) for x in selected):return None
    return {'dry':all(x['rainfall']==0 for x in selected),
            'track_temperature':med([x['track_temperature'] for x in selected if numeric(x.get('track_temperature'))]),
            'air_temperature':med([x['air_temperature'] for x in selected if numeric(x.get('air_temperature'))])}

def traffic_for(start,end,series,threshold=3.):
    """Proxy de intervalo na classificacao, sem detectar retardatarios fisicos."""
    times,rows=series
    gaps=[];unknown=0;leaders=0;lapped=0
    for t in np.linspace(start+(end-start)*.05,end-(end-start)*.05,10):
        i=bisect_right(times,t)-1
        if i<0:unknown+=1;continue
        row=rows[i];age=t-times[i]
        gap=row.get('interval');to_leader=row.get('gap_to_leader')
        if numeric(to_leader) and to_leader==0 and age<=120:
            gaps.append(1e9);leaders+=1
        elif isinstance(gap,str) or isinstance(to_leader,str):lapped+=1
        elif age<=12 and numeric(gap) and gap>=0:gaps.append(float(gap))
        else:unknown+=1
    known=len(gaps)
    eligible=known>=8 and not lapped and min(gaps,default=-1)>=threshold
    return {'eligible':eligible,'samples_known':known,'samples_unknown':unknown,'samples_lapped':lapped,
            'leader_samples':leaders,'min_gap_seconds':min(gaps) if gaps and min(gaps)<1e8 else None,
            'all_leader':known>0 and leaders==known}

def prepare_session(event,session):
    rnd=event['round'];endpoints=('laps','stints','weather','race_control')
    raw={ep:checked_rows(rnd,session,ep,event) for ep in endpoints}
    if any(v is None or not v for v in raw.values()):return None,{'round':rnd,'session':session,'status':'incomplete_core_sources'}
    laps=raw['laps'];stints=raw['stints'];weather=raw['weather'];control=raw['race_control']
    seen=Counter((x['driver_number'],x['lap_number']) for x in laps)
    ends=[timestamp(x.get('date_start'))+x['lap_duration'] for x in laps if timestamp(x.get('date_start')) is not None and numeric(x.get('lap_duration'))]
    if not ends:return None,{'round':rnd,'session':session,'status':'no_lap_times'}
    finish=max(ends);start=timestamp(event[session]['date_start'])
    weather=sorted(weather,key=lambda x:x['date']);windex={'rows':weather,'times':[timestamp(x['date']) for x in weather]}
    wet_weather=any(x.get('rainfall') and start<=timestamp(x['date'])<=finish for x in weather)
    wet_tyres=any(s.get('compound') in ('INTERMEDIATE','WET') for s in stints)
    windows,unparsed=control_windows(control,finish)
    affected=defaultdict(set)
    for lap in laps:
        t=timestamp(lap.get('date_start'));duration=lap.get('lap_duration')
        if t is not None and numeric(duration) and overlaps(t,t+duration,windows):affected[lap['driver_number']].update((lap['lap_number'],lap['lap_number']+1))
    pit=checked_rows(rnd,session,'pit',event) if session=='race' else []
    intervals=checked_rows(rnd,session,'intervals',event) if session=='race' else []
    pitted=defaultdict(set)
    for row in pit or []:
        n=row.get('lap_number')
        if n is not None:pitted[row['driver_number']].update((n-1,n,n+1))
    tracks=defaultdict(list)
    for row in intervals or []:
        if timestamp(row.get('date')) is not None:tracks[row['driver_number']].append(row)
    tracks={d:([timestamp(r['date']) for r in sorted(rs,key=lambda r:r['date'])],sorted(rs,key=lambda r:r['date'])) for d,rs in tracks.items()}
    result=[]
    for lap in laps:
        d=lap['driver_number'];n=lap['lap_number'];duration=lap.get('lap_duration');t=timestamp(lap.get('date_start'))
        reasons=[];stint=stint_for(lap,stints)
        if seen[(d,n)]!=1:reasons.append('duplicate_lap')
        if t is None or not numeric(duration) or duration<=0:reasons.append('invalid_time')
        sectors=[lap.get(f'duration_sector_{i}') for i in (1,2,3)]
        if not all(numeric(v) and v>0 for v in sectors):reasons.append('missing_sector')
        elif numeric(duration) and abs(sum(sectors)-duration)>.05:reasons.append('sector_sum_mismatch')
        if stint is None:reasons.append('missing_or_ambiguous_stint')
        compound=stint.get('compound') if stint else None
        age=stint.get('tyre_age_at_start')+n-stint['lap_start'] if stint and numeric(stint.get('tyre_age_at_start')) else None
        if compound not in DRY:reasons.append('non_dry_compound')
        if age is None:reasons.append('missing_tyre_age')
        if lap.get('is_pit_out_lap') or (session=='race' and n in pitted[d]):reasons.append('pit_adjacent')
        if session=='race' and (n==1 or (age is not None and age<2)):reasons.append('start_or_tyre_warmup')
        flag_caution=n in affected[d]
        if session=='race' and flag_caution:reasons.append('flag_or_recovery_lap')
        w=weather_at(t,t+duration,windex) if t is not None and numeric(duration) and duration>0 else None
        if w is None:reasons.append('unknown_weather')
        elif not w['dry']:reasons.append('rainfall')
        if session=='race' and pit is None:reasons.append('missing_pit_source')
        traffic=traffic_for(t,t+duration,tracks.get(d,([],[]))) if session=='race' and t is not None and numeric(duration) and duration>0 else None
        result.append({'round':rnd,'session':session,'driver_number':d,'lap_number':n,'start_utc':lap.get('date_start'),
           'lap_seconds':duration if numeric(duration) else None,'compound':compound,'tyre_age_at_lap_start':age,
           'sector_seconds':sectors,'track_temperature':w['track_temperature'] if w else None,
           'potential_flag_or_recovery_lap':flag_caution,
           'reasons':reasons,'eligible_base':not reasons,'traffic':traffic,
           'eligible_primary':not reasons and (session!='race' or (traffic is not None and traffic['eligible']))})
    return result,{'round':rnd,'session':session,'status':'prepared','raw_laps':len(laps),
                  'wet_or_mixed_session':bool(wet_weather or wet_tyres),'wet_weather':bool(wet_weather),'wet_tyres':bool(wet_tyres),
                  'laps_base':sum(x['eligible_base'] for x in result),'laps_primary':sum(x['eligible_primary'] for x in result),
                  'exclusion_reasons':dict(Counter(reason for row in result for reason in row['reasons'])),
                  'control_unparsed_messages':unparsed,'traffic_proxy_limit':'Intervals do not detect physical traffic from lapped cars.'}
