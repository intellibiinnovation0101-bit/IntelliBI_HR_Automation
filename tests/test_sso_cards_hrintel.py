"""29-Dec-2026: the welcome and logoff cards on HRIntel pages.

The shared IntelliBI header script asks for a card with POST /sso/day/claim and ITS header (X-IBI: 1). HRIntel's guard wanted
X-HRIntel on every POST, so the request was refused (403) and no card was ever shown on an HRIntel page; the 45 minutes in
which a welcome is owed then ran out. Found when the Director got no welcome card on 29-Dec. The other tests did not see it
because their browser sends X-HRIntel with every request; these send exactly what the real browser sends.
Against the REAL identity service (fictional people, no network). Skipped when the identity project is not next to this one."""
import os

import pytest
from fastapi.testclient import TestClient

from test_sso_phase2 import ID_APP

pytestmark = pytest.mark.skipif(not os.path.isdir(ID_APP), reason="the identity project is not here")

if os.path.isdir(ID_APP):
    from test_sso_phase2 import Stack, W

IBI = {"X-IBI": "1"}                                       # what the header script sends (never X-HRIntel)


def page(s, email):
    """A browser signed in through IntelliBI that sends NO HRIntel header of its own, like the header script's requests."""
    W.central_sign_in(s.idc, email)
    b = TestClient(s.app, base_url="http://hr.test", follow_redirects=False, raise_server_exceptions=False)
    assert W.browser_open(s.idc, b, "hr").status_code == 302
    return b


def test_the_welcome_card_is_given_on_an_hrintel_page(tmp_path):
    s = Stack(tmp_path)
    b = page(s, "anand@co.test")                            # HRIntel is his only application
    d = b.get("/sso/day").json()
    assert d["enabled"] and d["w"] == 1                     # the sign-in service says a welcome is owed
    r = b.post("/sso/day/claim", json={"kind": "welcome"}, headers=IBI)
    assert r.status_code == 200, r.text                     # was 403 "This request did not come from HRIntel."
    card = r.json()["card"]
    assert card and card["head"] and "Anand" in card["hi"]
    assert b.post("/sso/day/claim", json={"kind": "welcome"}, headers=IBI).json() == {"card": None}     # once a day
    assert b.get("/sso/day").json()["w"] == 0


def test_the_director_keeps_the_welcome_card_without_the_clock(tmp_path):
    s = Stack(tmp_path)
    s.svc.s.workday_no_clock_for = ["IBI-0001"]             # as on the Office PC
    b = page(s, "director@co.test")
    d = b.get("/sso/day").json()
    assert d["clock"] == 0 and d["r"] == 0 and d["w"] == 1
    r = b.post("/sso/day/claim", json={"kind": "welcome"}, headers=IBI)
    assert r.status_code == 200 and r.json()["card"]["head"]


def test_the_cards_own_switch_works_and_a_foreign_page_still_cannot_post(tmp_path):
    s = Stack(tmp_path)
    b = page(s, "anand@co.test")
    assert b.post("/sso/day/quiet", json={"on": True}, headers=IBI).json() == {"ok": True}
    # no header at all (a form or script on another site): refused, and nothing is claimed
    assert b.post("/sso/day/claim", json={"kind": "welcome"}).status_code == 403
    assert b.post("/sso/day/claim", json={"kind": "welcome"}, headers={"X-HRIntel": "1"}).status_code == 403     # /sso/ is the header script's, with its header
    assert b.get("/sso/day").json()["w"] == 1
    # HRIntel's own actions still need HRIntel's header: the header script's header opens nothing else
    assert b.post("/api/logout", json={}, headers=IBI).status_code == 403
    assert b.post("/api/do/policy.ack", json={}, headers=IBI).status_code == 403
    assert b.post("/api/do/policy.ack", json={}, headers={"X-HRIntel": "1"}).status_code == 200


# ---- the card inside HRIntel's own stylesheet -------------------------------------------------------------------------------
# The card (.ibi-pop) is drawn into the HRIntel page, so HRIntel's CSS applies to it too. Some of its short class names exist in
# HRIntel as well: `.cd` is the attendance calendar's day cell (min-height 62 px, padding, flex). The card's countdown line is
# also `.cd`; once the card finally appeared on HRIntel, that line was 62 px high and lay over the "Start my day" button.
def _card_classes():
    import re
    from hrintel import sso_switcher
    src = open(sso_switcher.__file__, encoding="utf-8").read()
    return src, set(re.findall(r"\.ibi-pop(?:\.[\w-]+)*\s+\.([A-Za-z][\w-]*)", src))


def _hrintel_bare_classes():
    """Class names HRIntel styles without an ancestor (`.cd{`, `.cd.today{`, `.cd:hover{`): those rules reach into the card too."""
    import re
    css = open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "hrintel_app", "web", "app.css"), encoding="utf-8").read()
    css = re.sub(r"/\*.*?\*/", "", css, flags=re.S)
    out = set()
    for sel in re.findall(r"([^{}]+)\{", css):
        for one in sel.split(","):
            one = one.strip()
            m = re.fullmatch(r"\.([A-Za-z][\w-]*)(?:[.:\[][^\s>+~]*)?", one)
            if m:
                out.add(m.group(1))
    return out


def test_the_cards_countdown_line_keeps_its_own_size_inside_hrintel():
    import re
    src, _ = _card_classes()
    rule = re.search(r"\.ibi-pop \.cd\{([^}]*)\}", src).group(1)
    assert "cd" in _hrintel_bare_classes()                  # HRIntel's calendar cell: the reason for the next line
    for must in ("height:3px", "min-height:0", "padding:0", "display:block"):
        assert must in rule, f"the card's countdown line must set {must} itself (HRIntel's .cd would decide it otherwise)"


def test_no_new_class_name_is_shared_between_the_card_and_hrintel():
    _, card = _card_classes()
    shared = card & _hrintel_bare_classes()
    # cd: handled above. sp: HRIntel's `.sp{flex:1}` does nothing to the card's absolutely placed sparkle.
    assert shared <= {"cd", "sp"}, f"HRIntel now also styles {sorted(shared - {'cd', 'sp'})}: look at the welcome card on an HRIntel page"
