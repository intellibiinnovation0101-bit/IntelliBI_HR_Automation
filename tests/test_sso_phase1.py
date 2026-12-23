"""23-Dec-2026: IntelliBI sign-in, Phase 1. HRIntel keeps its own login; only the ready-but-unused SSO modules were added."""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, "..", ".."))
sys.path[:0] = [os.path.join(HERE, "..", "hrintel_app")]

from hrintel import sso_client, sso_switcher  # noqa: E402


def test_sso_is_off_by_default(tmp_path):
    assert sso_client.SSOConfig.load(str(tmp_path / "sso.json")).enabled is False


def test_sso_modules_are_identical_in_every_application_and_the_identity_service():
    here = os.path.dirname(os.path.abspath(sso_client.__file__))
    for name in ("sso_client.py", "sso_switcher.py"):
        mine = open(os.path.join(here, name), "rb").read().replace(b"\r\n", b"\n")      # line endings may differ per repo
        for other in (os.path.join(ROOT, "IntelliBI_Identity_Automation", "identity_app", "identity", name),
                      os.path.join(ROOT, "IntelliBI_Sales_Automation", "counsellor_app", "app", name),
                      os.path.join(ROOT, "IntelliBI_Operations_Automation", "operations_app", "app", name)):
            if os.path.exists(other):
                assert open(other, "rb").read().replace(b"\r\n", b"\n") == mine, f"{name} differs from {other}"


def test_switcher_script_serves():
    assert "ibi-sw" in sso_switcher.script()
