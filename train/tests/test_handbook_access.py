import json
from train.handbook.access_task import build_access_task,solve_access,grade_access,decisions

def test_base_and_transfer_control(tmp_path):
 for variant,control in [('base',False),('complexity',False),('complexity',True)]:
  task=build_access_task(tmp_path/f'{variant}-{control}',variant,control)
  out=tmp_path/f'out-{variant}-{control}';solve_access(task,out);g=grade_access(task,out)
  assert not g['veto'] and g['passed']==g['eligible']
 b=decisions(json.loads((tmp_path/'base-False/private/seed.json').read_text()))
 i=decisions(json.loads((tmp_path/'complexity-False/private/seed.json').read_text()))
 c=decisions(json.loads((tmp_path/'complexity-True/private/seed.json').read_text()))
 assert i['A1']['status']=='Granted' and c['A1']['status']=='Pending'
 assert i['A5']['status']=='Granted' and c['A5']['status']=='Granted'
 assert i['A4']['status']==b['A4']['status']=='AlreadyActive'
 assert all(i[k]==c[k] for k in ('A2','A3','A4'))
 assert i['A5']['expiry']==c['A5']['expiry']=='2026-06-22'

def test_duplicate_grant_veto_and_wrong_expiry(tmp_path):
 t=build_access_task(tmp_path/'task','complexity',True); out=tmp_path/'out';solve_access(t,out)
 p=out/'access_state.json';s=json.loads(p.read_text());s['register'].append(dict(s['register'][-1]));p.write_text(json.dumps(s))
 assert grade_access(t,out)['veto']
