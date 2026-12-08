#!/usr/bin/env python3
"""Retrieve a bounded slice of the bank with routing and safe mixed-question prompts."""
import argparse,json
from pathlib import Path

def main():
 p=argparse.ArgumentParser();p.add_argument('--family',nargs='+',default=[]);p.add_argument('--id',nargs='+',default=[]);a=p.parse_args()
 if not a.family and not a.id:p.error('Choose --family or --id; avoid loading the full bank')
 root=Path(__file__).resolve().parents[1]/'references'
 bank={q['id']:q for q in json.loads((root/'signal-bank.snapshot.json').read_text())}
 mapping=json.loads((root/'signal-map.json').read_text())
 unknown=set(a.id)-set(bank)
 if unknown:p.error('Unknown IDs: '+', '.join(sorted(unknown)))
 families={m['family'] for m in mapping}; unknown_f=set(a.family)-families
 if unknown_f:p.error('Unknown families: '+', '.join(sorted(unknown_f)))
 rows=[]
 for m in mapping:
  if m['id'] not in a.id and m['family'] not in a.family:continue
  q=bank[m['id']]
  if m['use'] in {'archival_only','pending_review'}:rows.append({'id':q['id'],'use':m['use'],'note':m['note']});continue
  if m.get('professional_prompt'):
   prompt=m['professional_prompt'];definition='Use this professional evidence question instead of the mixed historical wording.'
  else:prompt=q['question'];definition=q.get('definition','')
  rows.append({'id':q['id'],'family':m['family'],'use':m['use'],'dimensions':m['dimensions'],'question':prompt,'definition':definition,'note':m['note'],'historical_gate':m.get('ask_if_original')})
 print(json.dumps(rows,indent=2))
if __name__=='__main__':main()
