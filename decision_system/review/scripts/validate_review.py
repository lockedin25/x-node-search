#!/usr/bin/env python3
"""Validate report structure, temporal eligibility and cited support. Not judgment accuracy."""
import json,sys,datetime
DIMS={'ertp','agency','drive','learning','clarity','technical','commerciality','followership'}
BANDS={'priority_review','verify_first','cultivate','lower_priority','insufficient_evidence'}
CONF={'low','medium','high'}
KINDS={'candidate_report','observed_artifact','observed_behavior','reviewer_judgment','outcome_record'}
ROLES={'CEO evidence','CTO evidence','CEO and CTO evidence','role unresolved'}
REPEATED={'ertp','agency','drive','learning','clarity','commerciality','followership'}
def validate(r):
 errors=[]
 def check(ok,msg):
  if not ok:errors.append(msg)
 def iso(value,label,unknown=False):
  if unknown and value=='unknown':return None
  try:
   if not isinstance(value,str):raise ValueError()
   return datetime.date.fromisoformat(value)
  except ValueError:errors.append(f'{label}: ISO date required');return None
 def nonempty(value):return isinstance(value,str) and bool(value.strip())
 if not isinstance(r,dict):return ['Report must be an object']
 required={'candidate_id','name','review_date','information_cutoff','stage','identity_confidence','band','confidence','overall_tier','readiness','role_fit','ef_fit','peer_group','evidence','dimensions','requirements','bull_case','bear_case','alternative_explanation','next_check','limitations'}
 for k in required:check(k in r,f'Missing {k}')
 for k in ['candidate_id','name','peer_group','bull_case','bear_case','alternative_explanation']:check(nonempty(r.get(k)),f'{k}: nonempty text required')
 check(r.get('band') in BANDS,'Invalid band')
 check(r.get('stage') in {'profile','interview','hack','in_program'},'Invalid stage')
 for k in ['confidence','identity_confidence']:check(r.get(k) in CONF,f'Invalid {k}')
 check(r.get('readiness') in {'active','exploring','later','not_interested','unknown'},'Invalid readiness')
 check(r.get('overall_tier') in {'T1','T2','T3','T4','unrated'},'Invalid tier')
 if r.get('overall_tier') not in {None,'unrated'}:check(nonempty(r.get('tier_rationale')),'Tier needs rationale')
 check(r.get('role_fit') in ROLES,'Invalid role_fit')
 check(r.get('stated_role_preference','unknown') in {'CEO','CTO','flexible','unknown'},'Invalid stated_role_preference')
 check(isinstance(r.get('limitations'),list),'limitations must be a list')
 review=iso(r.get('review_date'),'review_date');cutoff=iso(r.get('information_cutoff'),'information_cutoff')
 if review and cutoff:check(cutoff<=review,'information_cutoff follows review_date')
 evidence=r.get('evidence',[])
 if not isinstance(evidence,list):return errors+['evidence must be a list']
 by={};eligible={};direct={}
 for e in evidence:
  if not isinstance(e,dict):errors.append('Invalid evidence item');continue
  for k in ['id','claim','kind','source','locator','event_date','available_date','retrieved_date','verification','achievement_id','limits']:check(k in e,f'Evidence missing {k}')
  ident=e.get('id');check(nonempty(ident),'Evidence ID must be nonempty text')
  if not nonempty(ident):continue
  check(ident not in by,'Duplicate evidence ID: '+ident);by[ident]=e
  for k in ['claim','source','locator','achievement_id']:check(nonempty(e.get(k)),f'{ident}: {k} requires nonempty text')
  check(e.get('kind') in KINDS,f'{ident}: invalid evidence kind')
  check(e.get('verification') in {'reported','directly_observed','corroborated','conflicting'},f'{ident}: invalid verification')
  event=iso(e.get('event_date'),ident+' event_date',True);available=iso(e.get('available_date'),ident+' available_date',True)
  iso(e.get('retrieved_date'),ident+' retrieved_date')
  eligible[ident]=bool(event and available and cutoff and event<=cutoff and available<=cutoff and e.get('kind')!='outcome_record')
  direct[ident]=e.get('verification') in {'directly_observed','corroborated'} and e.get('kind') in {'observed_artifact','observed_behavior','reviewer_judgment'}
 def refs(obj,label):
  vals=obj.get('evidence_ids',[]);check(isinstance(vals,list),f'{label}: evidence_ids must be a list')
  if not isinstance(vals,list):return []
  check(all(isinstance(i,str) and i in by for i in vals),f'{label}: unresolved evidence reference')
  return [i for i in vals if isinstance(i,str) and i in by]
 dims=r.get('dimensions',{})
 if not isinstance(dims,dict):return errors+['dimensions must be an object']
 check(DIMS==set(dims),'Use exactly the defined professional rubric dimensions');strong_supported=False;sole_support={}
 for name,d in dims.items():
  if not isinstance(d,dict):errors.append(f'{name}: invalid dimension');continue
  rate=d.get('rating');check(rate=='unknown' or (type(rate) is int and 0<=rate<=4),f'{name}: invalid rating')
  ids=refs(d,name);check(d.get('confidence') in CONF,f'{name}: invalid confidence');check(nonempty(d.get('rationale')),f'{name}: needs rationale')
  if type(rate) is int:
   check(bool(ids),f'{name}: numeric rating requires evidence')
   check(all(eligible.get(i,False) for i in ids),f'{name}: later, undated or outcome-label evidence cannot support rating')
   if len(ids)==1:sole_support.setdefault(ids[0],[]).append(name)
   if rate>=3:
    primary=d.get('primary_evidence_ids',[])
    check(isinstance(primary,list) and bool(primary),f'{name}: strong rating needs primary_evidence_ids')
    if isinstance(primary,list):
     check(all(isinstance(i,str) and i in ids for i in primary),f'{name}: primary evidence must be cited evidence')
     if d.get('confidence') in {'medium','high'} and any(isinstance(i,str) and direct.get(i) and eligible.get(i) for i in primary):strong_supported=True
    check(nonempty(d.get('primary_support_rationale')),f'{name}: explain what the primary evidence establishes')
   if (rate==4 and name in REPEATED) or (rate==3 and name in {'ertp','followership'}):
    events={by[i].get('achievement_id') for i in ids if nonempty(by[i].get('achievement_id'))}
    check(len(events)>=2,f'{name}: exceptional repeated pattern needs distinct achievements')
 for ident,names in sole_support.items():check(len(names)<=3,f'{ident}: same single observation cannot solely support more than three numeric dimensions; distinguish actual behavioral facets')
 if r.get('band')=='priority_review':
  check(strong_supported,'priority_review needs a medium/high-confidence strong dimension with eligible observed/corroborated primary evidence')
  check(r.get('identity_confidence')!='low','priority_review needs resolved identity')
 if r.get('band')=='cultivate':check(r.get('readiness') in {'exploring','later','not_interested'},'cultivate needs explicit readiness basis')
 fit=r.get('ef_fit')
 if not isinstance(fit,dict):errors.append('ef_fit must be an object')
 else:
  check(fit.get('status') in {'strong','possible','limited','unknown'},'Invalid ef_fit status')
  check(nonempty(fit.get('rationale')),'ef_fit needs rationale');ids=refs(fit,'ef_fit')
  if fit.get('status')!='unknown':check(bool(ids),'Assessed ef_fit needs evidence')
 reqs=r.get('requirements',[])
 if not isinstance(reqs,list):errors.append('requirements must be a list')
 else:
  for q in reqs:
   if not isinstance(q,dict):errors.append('Invalid requirement');continue
   for k in ['name','authority','cohort']:check(nonempty(q.get(k)),f'Requirement needs {k}')
   check(q.get('status') in {'met','not_met','unknown','conflicting'},'Invalid requirement status');ids=refs(q,'requirement')
   if q.get('status') in {'met','not_met'}:check(bool(ids),'Settled requirement needs evidence')
 next_check=r.get('next_check',{})
 check(isinstance(next_check,dict) and all(nonempty(next_check.get(k)) for k in ['question','if_supported','if_refuted']),'Next check needs question and both implications')
 for key in ['fit_score','success_probability','auto_reject','age_score']:check(key not in r,f'Unsupported field {key}')
 return errors

def main():
 try:data=json.load(open(sys.argv[1]))
 except (OSError,ValueError,IndexError) as ex:print(f'Input error: {ex}',file=sys.stderr);sys.exit(2)
 rows=data if isinstance(data,list) else [data];bad={str(i):e for i,r in enumerate(rows) if (e:=validate(r))}
 print(json.dumps({'reports':len(rows),'errors':bad,'scope':'structure, temporal eligibility and evidence links only; human reasoning review still required'},indent=2));sys.exit(bool(bad))
if __name__=='__main__':main()
