"""Internal Communication Policy (30-Dec-2026): acknowledged on its own, separate from the Attendance policy and from onboarding. Offline, like test_hrintel.py."""
from test_hrintel import H, WEEK, World, _clock, srv, w  # noqa: F401 — fixtures


def test_communication_policy_is_acknowledged_separately_from_the_attendance_policy(srv):
    hr = srv("hr")
    s0 = hr.get("/api/snap").json()
    assert not s0["ack"] and not s0["ackComm"]
    assert hr.post("/api/do/policy.ack", json={"policy": "comm-v1"}).status_code == 200
    s1 = hr.get("/api/snap").json()
    assert s1["ackComm"] and not s1["ack"]                                     # the other policy is untouched
    assert hr.post("/api/do/policy.ack", json={"policy": "comm-v1"}).status_code == 200      # a second click changes nothing
    assert hr.get("/api/snap").json()["ackComm"] == s1["ackComm"]
    assert hr.post("/api/do/policy.ack", json={"policy": "nonsense"}).status_code in (400, 409, 422)
    assert hr.post("/api/do/policy.ack", json={}).status_code == 200
    s2 = hr.get("/api/snap").json()
    assert s2["ack"] and s2["ackComm"] == s1["ackComm"]
