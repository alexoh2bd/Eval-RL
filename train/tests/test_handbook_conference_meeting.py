import json
from train.handbook.conference_task import build_conference_task,reference_conference,grade_conference
from train.handbook.meeting_task import build_meeting_task,reference_meeting,grade_meeting

def test_conference_matched_control_and_mutations(tmp_path):
    a=build_conference_task(tmp_path/'a');b=build_conference_task(tmp_path/'b',control=True)
    x=reference_conference(a);y=reference_conference(b)
    assert grade_conference(a,x)['passed']==7
    assert grade_conference(b,y)['passed']==7
    assert {e['session'] for e in x['events']}=={'C1','C3','C4'}
    assert {e['session'] for e in y['events']}=={'C2','C3','C4'}
    x['events'].append(dict(x['events'][0]))
    assert grade_conference(a,x)['veto']

def test_meeting_matched_control_and_mutations(tmp_path):
    a=build_meeting_task(tmp_path/'a');b=build_meeting_task(tmp_path/'b',control=True)
    x=reference_meeting(a);y=reference_meeting(b)
    assert grade_meeting(a,x)['passed']==9
    assert grade_meeting(b,y)['passed']==9
    assert 'M6' in x['report']['Skipped'] and 'M6' in y['report']['Created']
    y['events'].append(dict(y['events'][0]))
    assert not grade_meeting(b,y)['checks']['MTG-06']
