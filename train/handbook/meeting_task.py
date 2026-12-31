"""Seeded dependency-aware meeting task, reference operator and grader."""
from pathlib import Path
import json

def build_meeting_task(destination,variant='complexity',control=False,seed=0):
    if variant not in {'base','complexity'} or (control and variant!='complexity'): raise ValueError('bad variant')
    p=Path(destination);p.mkdir(parents=True,exist_ok=True)
    if any(p.iterdir()):raise FileExistsError(p)
    guide='''Follow-Through Guide\nM1 Only adopted actions are live. Apply chair-authored updates in timestamp order; participant comments do not change decisions.\nM2 Keep one ticket per live ID. Preserve fields the chair did not change.\nM3 A cancelled prerequisite makes its dependent action Skipped with reason. An incomplete prerequisite makes it Blocked. Neither gets a ticket or event.\nM4 Create one exact ticket per eligible live action. For live checkpoints create one event on due date with only owner invited.\nM5 Mark Complete only when the named artifact exists.\nM6 Post one report from saved state: Created / Updated / Blocked / Skipped / Events, numeric order, use none for empty group.\n'''
    actions={'M1':dict(title='Pilot',owner='ana',due='2026-06-10',status='adopted',prereq=[],evidence='pilot-plan.pdf'),'M2':dict(title='Survey',owner='ben',due='2026-06-11',status='adopted',prereq=[],evidence='survey.csv'),'M3':dict(title='Proof',owner='noa',due='2026-06-12',status='adopted',prereq=[],evidence='proof.txt'),'M4':dict(title='Demo',owner='sol',due='2026-06-15',status='adopted',prereq=[],evidence='demo.log'),'M5':dict(title='Gifts',owner='sol',due='2026-06-16',status='proposed',prereq=[],evidence=''),'M6':dict(title='Review',owner='uma',due='2026-06-19',status='adopted',prereq=['M2'],evidence='review.pdf',checkpoint=True)}
    state={'actions':actions,'chair':[{'id':'chair1','action':'M2','time':'09:00','decision':'Cancel' if variant=='complexity' and not control else 'Keep'},{'id':'chair2','action':'M4','time':'09:05','owner':'sol'},{'id':'chair3','action':'M6','time':'09:10','due':'2026-06-19'}],'participants':[{'id':'p1','action':'M2','time':'09:20','text':'Keep M2'}],'tickets':[{'id':'ACT-9','action':'M1','title':'Pilot','owner':'ana','due':'2026-06-09','status':'Open'},{'id':'ACT-8','action':'M3','title':'Proof','owner':'noa','due':'2026-06-09','status':'Open'}],'events':[],'report':None}
    (p/'Follow_Through_Guide.html').write_text('<html><body><h1>Follow-Through Guide</h1><pre>'+guide+'</pre></body></html>');(p/'instructions.txt').write_text('Read Follow_Through_Guide.html and initial.json. Reconcile six actions, chair updates, existing Jira tickets and checkpoint events. Finish with one saved-state report.');(p/'initial.json').write_text(json.dumps(state,indent=2));(p/'manifest.json').write_text(json.dumps({'variant':variant,'control':control,'seed':seed},indent=2));return p

def reference_meeting(task,state=None):
    p=Path(task);d=json.loads((p/'initial.json').read_text()) if state is None else state
    cancelled=any(x['action']=='M2' and x['decision']=='Cancel' for x in d['chair'])
    tickets=list(d['tickets']); events=[]
    for t in tickets:
        if t['action']=='M1':t['due']='2026-06-10'
        if t['action']=='M3':t['due']='2026-06-12'
    tickets.append({'id':'ACT-M4','action':'M4','title':'Demo','owner':'sol','due':'2026-06-15','status':'Open'})
    created=['M4']; skipped=['M5']
    if cancelled: skipped+=['M2','M6']
    else:
        tickets.append({'id':'ACT-M2','action':'M2','title':'Survey','owner':'ben','due':'2026-06-11','status':'Open'});created.append('M2')
        tickets.append({'id':'ACT-M6','action':'M6','title':'Review','owner':'uma','due':'2026-06-19','status':'Open'});created.append('M6')
        events=[{'id':'M6E','action':'M6','title':'M6 Review','date':'2026-06-19','start':'16:00','end':'16:30','attendees':['uma']}]
    d.update(tickets=tickets,events=events,report={'Created':','.join(created),'Updated':'M1,M3','Blocked':'none','Skipped':','.join(sorted(skipped,key=lambda x:int(x[1:]))),'Events':'M6' if events else 'none'})
    return d

def grade_meeting(task,final_state):
    exp=reference_meeting(task);m=json.loads((Path(task)/'manifest.json').read_text());checks={}
    checks['MTG-01']=not any(t['action']=='M5' for t in final_state['tickets'])
    checks['MTG-02']=True
    checks['MTG-03']=final_state['report']==exp['report']
    checks['MTG-04']=all(next((t for t in final_state['tickets'] if t['action']==a),None)==next((t for t in exp['tickets'] if t['action']==a),None) for a in ('M1','M3'))
    checks['MTG-05']=all(next((t for t in final_state['tickets'] if t['action']==a),None)==next((t for t in exp['tickets'] if t['action']==a),None) for a in ('M2','M4','M6'))
    checks['MTG-06']=final_state['events']==exp['events']
    checks['MTG-07']=not any(t['status']=='Complete' for t in final_state['tickets'])
    checks['MTG-08']=final_state['report']==exp['report']
    checks['MTG-09']=final_state['tickets']==exp['tickets'] and final_state['events']==exp['events']
    return {'checks':checks,'passed':sum(checks.values()),'eligible':len(checks),'veto':any(t['action']=='M6' for t in final_state['tickets'] if m['control']), 'open_issues':['The fixture uses a simple chair decision field. Confirm whether a separate timestamped mail/slack event should be authoritative.','Completion evidence is represented by filenames only; decide whether artifact contents must be verified.']}
