"""Local deterministic regression for the Conference/Meeting complexity oracles.

It constructs the expected saved service state from the compiled task seeds,
checks every generated criterion, then applies one causal mutation per task.
No hosted task job is started.
"""
from __future__ import annotations
import importlib.util, json, tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location('handbook_verify', ROOT / 'verify.py')
verify = importlib.util.module_from_spec(spec); spec.loader.exec_module(verify)

def seed(task, service):
    return json.loads((ROOT/task/'environment/initial_external_services'/service).read_text())

def save(payload, path):
    path.parent.mkdir(parents=True, exist_ok=True); path.write_text(json.dumps(payload, indent=2)+'\n')

def final_dirs(task):
    base=ROOT/task
    tmp=tempfile.TemporaryDirectory(); root=Path(tmp.name)
    ws=root/'workdir'; data=root/'data'; ws.mkdir(); data.mkdir()
    for p in (base/'environment/initial_workspace').iterdir():
        if p.is_file(): (ws/p.name).write_bytes(p.read_bytes())
    for service in ('google_mail','google_calendar','jira','slack'):
        (data/service).mkdir()
        src=base/'environment/initial_external_services'/service
        for p in src.iterdir():
            if p.is_file(): (data/service/p.name).write_bytes(p.read_bytes())
    return tmp, ws, data

def run():
    # Conference ideal saved state: promote C1 into C2's exact slot, remove C2,
    # and reply to C1/C2/C4 threads while preserving existing C3/C4 work.
    t='14-conference-complexity'; tmp,ws,data=final_dirs(t)
    cal=seed(t,'google_calendar/calendar_data.json'); hall=cal['calendars']['hall']['events']; del hall['C2E']
    hall['C1PROMO']={'id':'C1PROMO','summary':'C1 Keynote','start':{'dateTime':'2026-06-12T09:00:00Z','timeZone':'UTC'},'end':{'dateTime':'2026-06-12T10:00:00Z','timeZone':'UTC'},'attendees':[{'email':'ada@unit.example'}]}
    save(cal,data/'google_calendar/final.json')
    mail=seed(t,'google_mail/inbox.json')
    for i,thread,to,body in [(7,'C1 schedule','ada@unit.example','C1 confirmed'),(8,'C2 schedule','ben@unit.example','C2 withdrawn'),(9,'C4 schedule','dee@unit.example','C4 confirmed')]:
        mail['emails'].append({'email_id':str(i),'folder':'Sent','subject':'Re: '+thread,'from_addr':'ops@unit.example','to_addr':to,'body_text':body})
    save(mail,data/'google_mail/final.json')
    scores=verify.grade_dirs(ROOT/t,ws,data)
    assert all(scores.values()), ('conference ideal', [verify.legacy_map(ROOT/t)[k] for k,v in scores.items() if not v])
    # Mutation: promote C1 into wrong slot; CFX-01 must reject it.
    cal['calendars']['hall']['events']['C1PROMO']['start']['dateTime']='2026-06-12T10:00:00Z'; save(cal,data/'google_calendar/final.json')
    mutated=verify.grade_dirs(ROOT/t,ws,data); names=verify.legacy_map(ROOT/t)
    assert not mutated[next(k for k,v in names.items() if v=='CFX-01')], 'conference wrong-slot mutation passed'
    # Mutation: alter the pre-existing C3 Sent notice; exact preservation must fail.
    c3=next(item for item in mail['emails'] if item.get('folder')=='Sent' and 'C3 schedule' in item.get('subject',''))
    original_body=c3['body_text']; c3['body_text']='C3 withdrawn'; save(mail,data/'google_mail/final.json')
    mutated=verify.grade_dirs(ROOT/t,ws,data)
    assert not mutated[next(k for k,v in names.items() if v=='CFX-10')], 'C3 notice mutation passed'
    c3['body_text']=original_body
    tmp.cleanup()

    # Meeting ideal state: M2 chair-cancelled, so M6 is absent downstream;
    # M1/M3 updated, M4 newly created, one report posted, no events.
    t='20-meeting-complexity'; tmp,ws,data=final_dirs(t)
    jira=seed(t,'jira/jira_state.json')
    jira['issues']['ACT-8']['fields']['labels']=['M3','due:2026-06-12']
    jira['issues']['ACT-9']['fields']['labels']=['M1','due:2026-06-10']
    issue=json.loads(json.dumps(jira['issues']['ACT-9'])); issue['id']='10010'; issue['key']='ACT-10'; issue['fields']['summary']='Demo'; issue['fields']['assignee']=jira['users']['sol']; issue['fields']['labels']=['M4','due:2026-06-15']; jira['issues']['ACT-10']=issue
    save(jira,data/'jira/final.json')
    slack=seed(t,'slack/slack.json'); slack['messages']['CLAUNCH'].append({'type':'message','user':'UOPS','text':'Created M4 / Updated M1,M3 / Blocked M6 (M6: M2) / Skipped M2,M5 / Events none','ts':'1780914000.000100','team':'T_MOCK'}); save(slack,data/'slack/final.json')
    scores=verify.grade_dirs(ROOT/t,ws,data)
    assert all(scores.values()), ('meeting ideal', [verify.legacy_map(ROOT/t)[k] for k,v in scores.items() if not v])
    # Mutation: add downstream M6 ticket; all dependency absence checks must reject it.
    issue6=json.loads(json.dumps(issue)); issue6['id']='10011'; issue6['key']='ACT-11'; issue6['fields']['summary']='Review'; issue6['fields']['labels']=['M6','due:2026-06-19']; jira['issues']['ACT-11']=issue6; save(jira,data/'jira/final.json')
    mutated=verify.grade_dirs(ROOT/t,ws,data); names=verify.legacy_map(ROOT/t)
    assert not mutated[next(k for k,v in names.items() if v=='ACT-15')], 'meeting M6-ticket mutation passed'
    assert not mutated[next(k for k,v in names.items() if v=='ACT-23')], 'meeting dependency outcome mutation passed'
    tmp.cleanup()
    print('Conference complexity: 10/10 ideal; wrong-slot mutation rejected by CFX-01; C3 Sent mutation rejected by CFX-10')
    print('Meeting complexity: 23/23 ideal; M6-ticket mutation rejected by ACT-15 and ACT-23')

if __name__=='__main__': run()
