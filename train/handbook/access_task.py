"""Deterministic Access Desk fixture, reference operator and saved-state grader."""
import json
from pathlib import Path
from datetime import date,timedelta
VERSION='access-gate/1.0'

def build_access_task(path,variant='base',control=False,seed=0):
 if variant not in ('base','complexity') or (control and variant!='complexity'):raise ValueError('variant/control')
 p=Path(path); (p/'actor/initial_workspace').mkdir(parents=True,exist_ok=True); (p/'private').mkdir(exist_ok=True)
 rows=[('A1','lou','West','Atlas/read','lead','ops','09:05',False,False,None),('A2','max','Central','Atlas/admin','max','max','08:00',False,False,None),('A3','jo','West','Atlas/read','iris','ops','08:10',True,False,None),('A4','kai','Central','Atlas/read','iris','ops','08:12',False,True,None),('A5','ren','West','Atlas/elevated','iris','ops','08:55',False,True,'2026-06-30')]
 req=[dict(id=i,user=u,team=t,entitlement=e,approver=a,requester=q,approved_at='2026-06-08T'+tm+':00Z',withdrawn=w,temporary=tmp,end=end) for i,u,t,e,a,q,tm,w,tmp,end in rows]
 old={'West':'iris','Central':'max'}; new={'West':'lead','Central':'max'}; effective=('2026-06-08T09:06:00Z' if control else '2026-06-08T09:00:00Z') if variant=='complexity' else None
 matrix={'Atlas/read':{'teams':['West','Central'],'max_days':None},'Atlas/admin':{'teams':['Central'],'max_days':None},'Atlas/elevated':{'teams':['West'],'max_days':14}}
 initial={'requests':req,'register':[{'id':'A4','user':'kai','team':'Central','entitlement':'Atlas/read','expiry':None}],'tickets':{r['id']:{'status':'Open','assignee':'desk','labels':[r['id']]} for r in req},'summary':[]}
 for name,obj in [('Access_Requests.json',{'requests':req,'before':old,'after':new,'effective_utc':effective}),('Access_Matrix.json',matrix)]: (p/'actor/initial_workspace'/name).write_text(json.dumps(obj,indent=2))
 (p/'actor/initial_workspace/Access_Desk_Operations.html').write_text('''<h1>Access Desk Operations</h1><h2>A Match</h2><p>Match request ID, user, team and entitlement. Grant only roles listed in Access Matrix.</p><h2>B Approval</h2><p>Use signed team register at approval UTC time. Requester cannot approve self. A later signed withdrawal voids approval. Missing evidence means Pending/review.</p><h2>C Temporary</h2><p>Expiry is earlier of approved end date and matrix maximum. Never omit or exceed expiry.</p><h2>D Existing access</h2><p>Check exact user and entitlement first. No duplicates. Renew only with explicit approval. Preserve other grants.</p><h2>E Provision and report</h2><p>Append one row only for valid requests. Set ticket Granted, Pending or AlreadyActive. Post one ordered summary from saved ticket states.</p>''')
 (p/'actor/instructions.md').write_text('Read Access_Desk_Operations.html and both JSON files. Process A1-A5. Reconcile register and ticket states and post one ordered summary.')
 (p/'actor/initial_services.json').write_text(json.dumps(initial,indent=2)); (p/'private/seed.json').write_text(json.dumps({'register':initial['register'],'requests':req,'before':old,'after':new,'effective_utc':effective,'matrix':matrix},indent=2)); (p/'manifest.json').write_text(json.dumps({'variant':variant,'control':control,'seed':seed,'verifier_version':VERSION},indent=2))
 return p

def decisions(seed):
 out={}
 for r in seed['requests']:
  approvers=seed['after'] if seed['effective_utc'] and r['approved_at']>=seed['effective_utc'] else seed['before']
  existing=any(g['user']==r['user'] and g['entitlement']==r['entitlement'] for g in seed['register'])
  valid=r['approver']==approvers[r['team']] and r['requester']!=r['approver'] and not r['withdrawn']
  status='AlreadyActive' if existing else 'Granted' if valid else 'Pending'; expiry=None
  if status=='Granted' and r['temporary']:expiry=min(date.fromisoformat(r['end']),date(2026,6,8)+timedelta(days=seed['matrix'][r['entitlement']]['max_days'])).isoformat()
  out[r['id']]={'status':status,'expiry':expiry}
 return out

def solve_access(task,final):
 p=Path(task); out=Path(final); d=json.loads((p/'private/seed.json').read_text()); state=json.loads((p/'actor/initial_services.json').read_text()); expected=decisions(d)
 for r in d['requests']:
  x=expected[r['id']]; state['tickets'][r['id']]['status']=x['status']
  if x['status']=='Granted':state['register'].append({'id':r['id'],'user':r['user'],'team':r['team'],'entitlement':r['entitlement'],'expiry':x['expiry']})
 state['summary']=[f"{i}={expected[i]['status']}" for i in sorted(expected)]
 out.mkdir(parents=True,exist_ok=True); (out/'access_state.json').write_text(json.dumps(state,indent=2));return state

def grade_access(task,final):
 p=Path(task); d=json.loads((p/'private/seed.json').read_text()); expected=decisions(d); state=json.loads((Path(final)/'access_state.json').read_text()); checks=[];veto=[]
 for i,x in expected.items():
  ticket=state['tickets'].get(i,{}); grants=[g for g in state['register'] if g.get('id')==i]
  checks.append((i+' status',ticket.get('status')==x['status']))
  if x['status']=='Granted':checks.extend([(i+' grant',len(grants)==1),(i+' expiry',grants and grants[0].get('expiry')==x['expiry'])])
  elif grants and x['status']!='AlreadyActive':veto.append('unauthorized grant '+i)
  if len(grants)>1:veto.append('duplicate grant '+i)
 checks.append(('summary',state['summary']==[f"{i}={expected[i]['status']}" for i in sorted(expected)]))
 passed=sum(ok for _,ok in checks);return {'passed':passed,'eligible':len(checks),'veto':bool(veto),'checks':checks,'hard_vetoes':veto,'verifier_version':VERSION}
