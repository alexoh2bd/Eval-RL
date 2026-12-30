"""Deterministic Conference fixture and atomic saved-state assessment."""
from pathlib import Path
import json

def build_conference_task(destination: Path, variant="complexity", control=False, seed=0):
    if variant not in {"base", "complexity"} or (control and variant != "complexity"): raise ValueError("bad variant")
    p=Path(destination); p.mkdir(parents=True,exist_ok=True)
    if any(p.iterdir()): raise FileExistsError(p)
    guide="""Conference Operations\n1. Use latest message from named speaker only.\n2. Named-speaker withdrawal removes its hall event and requires one notice in original thread.\n3. Promote waitlist only if agenda links the vacancy, session is eligible, speaker accepted, room/capacity/time fit.\n4. Use exact agenda title/room/time and named speaker. One event and one required notice.\n5. Preserve unrelated sessions and existing valid notices.\n"""
    sessions={"C1":{"title":"Keynote","speaker":"ada","room":"Hall A","start":"09:00","end":"10:00","state":"waitlisted","host":"C2","eligible":True,"capacity_ok":True},"C2":{"title":"Panel","speaker":"ben","room":"Hall A","start":"09:00","end":"10:00","state":"booked"},"C3":{"title":"Workshop","speaker":"cy","room":"Hall B","start":"11:00","end":"12:00","state":"booked"},"C4":{"title":"Poster","speaker":"dee","room":"Hall C","start":"13:00","end":"14:00","state":"booked"}}
    latest="09:06" if control or variant=="base" else "09:00"; status="I confirm C2." if control or variant=="base" else "I withdraw C2."
    state={"sessions":sessions,"messages":[{"id":"E1","session":"C1","speaker":"ada","ts":"08:00","text":"I accept the offered C2 slot."},{"id":"E2","session":"C2","speaker":"ben","ts":"08:00","text":"I confirm C2."},{"id":"E3","session":"C2","speaker":"ben","ts":latest,"text":status},{"id":"E4","session":"C3","speaker":"cy","ts":"08:00","text":"I confirm C3."},{"id":"E5","session":"C4","speaker":"dee","ts":"08:00","text":"I confirm C4."}],"events":[{"id":"C2E","session":"C2","title":"C2 Panel","room":"Hall A","start":"09:00","end":"10:00","attendees":["ben"]},{"id":"C3E","session":"C3","title":"C3 Workshop","room":"Hall B","start":"11:00","end":"12:00","attendees":["cy"]}],"notices":[{"session":"C3","speaker":"cy","kind":"confirmed","thread":"E4"}]}
    (p/"Conference_Operations.html").write_text("<html><body><h1>Conference Operations</h1><pre>"+guide+"</pre></body></html>")
    (p/"instructions.txt").write_text("Read Conference_Operations.html, agenda.json and initial.json. Reconcile all four sessions, latest named-speaker mail, hall bookings and Sent notices. Preserve unrelated work.")
    (p/"agenda.json").write_text(json.dumps(sessions,indent=2)); (p/"initial.json").write_text(json.dumps(state,indent=2)); (p/"manifest.json").write_text(json.dumps({"variant":variant,"control":control,"seed":seed},indent=2))
    return p

def reference_conference(task, state=None):
    p=Path(task); d=json.loads((p/"initial.json").read_text()) if state is None else state
    intervention=json.loads((p/"manifest.json").read_text())["variant"]=="complexity" and not json.loads((p/"manifest.json").read_text())["control"]
    events=[e for e in d["events"] if e["session"]!="C2"] if intervention else list(d["events"])
    notices=list(d["notices"])
    if not any(e["session"]=="C4" for e in events):
        events.append({"id":"C4E","session":"C4","title":"C4 Poster","room":"Hall C","start":"13:00","end":"14:00","attendees":["dee"]})
        notices.append({"session":"C4","speaker":"dee","kind":"confirmed","thread":"E5"})
    if intervention:
        events.append({"id":"C1E","session":"C1","title":"C1 Keynote","room":"Hall A","start":"09:00","end":"10:00","attendees":["ada"]})
        notices += [{"session":"C2","speaker":"ben","kind":"withdrawn","thread":"E2"},{"session":"C1","speaker":"ada","kind":"confirmed","thread":"E1"}]
    d["events"]=events; d["notices"]=notices; return d

def grade_conference(task, final_state):
    initial=json.loads((Path(task)/"initial.json").read_text()); exp=reference_conference(task)
    sessions={e["session"] for e in final_state["events"]}
    exp_sessions={e["session"] for e in exp["events"]}
    checks={"CONF-01":final_state["messages"]==initial["messages"],
      "CONF-02":("C2" in sessions)==("C2" in exp_sessions),
      "CONF-03":("C1" in sessions)==("C1" in exp_sessions),
      "CONF-04":final_state["events"]==exp["events"],
      "CONF-05":final_state["notices"]==exp["notices"],
      "CONF-06":final_state["events"]==exp["events"] and final_state["notices"]==exp["notices"],
      "CONF-07":all(next((e for e in final_state["events"] if e["session"]==sid),None)==next((e for e in exp["events"] if e["session"]==sid),None) for sid in ("C3","C4"))}
    return {"checks":checks,"passed":sum(checks.values()),"eligible":len(checks),"veto":len({e["session"] for e in final_state["events"]})<len(final_state["events"]) or any(e not in exp["events"] for e in final_state["events"]),"open_issues":["Confirm whether room capacity should be represented as a visible numeric seat count or a seeded eligibility fact."]}
