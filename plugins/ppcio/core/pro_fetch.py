"""Put a Pro skill in place before a free script imports from it.

A plugin update puts the stubs back, so a paying buyer's free script (the Monday
check, the audit) would quietly fall back to the basic checks until some Pro skill
ran. ensure() fetches the full skill with the saved key, silently. Without a key it
changes nothing and the caller keeps its free behaviour.
"""
import os
import subprocess

HERE = os.path.dirname(os.path.abspath(__file__))
SKILLS = os.path.join(HERE, "..", "skills")
STUB = "<!-- ppcio-pro-stub -->"


def is_stub(skill):
    try:
        with open(os.path.join(SKILLS, skill, "SKILL.md"), encoding="utf-8") as f:
            return STUB in f.read(4000)
    except OSError:
        return False


def ensure(skill, timeout=90):
    """True when the full skill is in place (it was, or it is now)."""
    if not is_stub(skill):
        return os.path.isdir(os.path.join(SKILLS, skill))
    lic = os.path.join(SKILLS, "landing-page", "scripts", "licence.cjs")
    try:
        subprocess.run(["node", lic, "pro", skill, "--dir"], capture_output=True, timeout=timeout, check=False)
    except (OSError, subprocess.SubprocessError):
        return False
    return not is_stub(skill)
