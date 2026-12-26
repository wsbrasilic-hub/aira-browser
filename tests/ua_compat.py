"""Verify the standard Firefox/Gecko protocol token uses the actual engine."""
import re

def validate_engine_ua(agent, header, engine_version):
    if not isinstance(agent, str) or agent != header:
        return {"passed": False, "reason": "HTTP and navigator user agents differ"}
    match = re.search(r"\brv:(\d+(?:\.\d+)*)\) Gecko/\d+ Firefox/(\d+(?:\.\d+)*)$", agent)
    if not match or not agent.startswith("Mozilla/5.0 ("):
        return {"passed": False, "reason": "not standard Gecko Firefox format"}
    rv, product_version = match.groups()
    if rv != product_version:
        return {"passed": False, "reason": "rv and Firefox token versions differ"}
    installed = re.match(r"^(\d+)(?:\.|$)", str(engine_version))
    if not installed or installed.group(1) != product_version.split(".")[0]:
        return {"passed": False, "reason": "product token does not match compiled engine major version"}
    return {"passed": True, "reason": "standard Firefox/Gecko format with actual engine version",
            "engine_version": str(engine_version), "product_version": product_version}
