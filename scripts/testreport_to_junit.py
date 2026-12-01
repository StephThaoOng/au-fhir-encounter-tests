#!/usr/bin/env python3
"""Convert Frog TestReports to JUnit XML with one test case per TestScript *test*.

Frog's own JUnit export makes one case per *action* (operation or assert), so a script with
21 tests becomes 142 anonymous "<test> / assert" cases. This produces:

  - one <testcase> per TestScript test, named after the test;
  - one "Setup" and one "Teardown" case;
  - the failing action's message as the failure text (all failing actions, in order);
  - a separate <skipped> case for any test whose TestScript description says
    "Profile check SKIPPED ..." (see NOT_LOADED in generate-alex-story-testscript.py).

Usage:
  python3 -I scripts/testreport_to_junit.py <input.json> <output.xml> [--testscript <TestScript.json>]

<input.json> is any of: a TestReport resource, or a Frog run.json (runner API or MCP) whose
results[] carry a "testReportJson" (string or object). Times are not recorded by Frog (all 0).
Exit status is 0 even when tests failed; this only converts.
"""
import json
import sys
import xml.etree.ElementTree as ET


def load_reports(path):
    d = json.load(open(path))
    if d.get("resourceType") == "TestReport":
        return [d]
    reports = []
    for r in d.get("results", []):
        tr = r.get("testReportJson")
        if isinstance(tr, str):
            tr = json.loads(tr)
        if tr:
            reports.append(tr)
        else:  # the script could not run at all: keep the reason visible
            reports.append({"resourceType": "TestReport", "name": r.get("fileName", "unknown"),
                            "_error": r.get("message") or "no TestReport produced"})
    return reports


def action_outcome(action):
    """-> (kind, result, message) for one TestReport action."""
    kind = "operation" if "operation" in action else "assert"
    body = action.get(kind, {})
    return kind, body.get("result", "pass"), (body.get("message") or "").strip()


def classify(actions):
    """Fold actions into (status, [messages], [warnings]); status in pass|fail|error|skip."""
    status, msgs, warns = "pass", [], []
    for a in actions:
        kind, result, message = action_outcome(a)
        if result in ("fail", "error"):
            if status == "pass" or (result == "error" and status == "fail"):
                status = result
            msgs.append(f"[{kind} {result}] {message}")
        elif result == "warning":
            warns.append(f"[{kind}] {message}")
    return status, msgs, warns


def add_case(suite, name, classname, status, msgs, warns, skip_note=None):
    case = ET.SubElement(suite, "testcase", name=name, classname=classname, time="0")
    if status in ("fail", "error"):
        tag = "failure" if status == "fail" else "error"
        text = "\n".join(msgs)
        el = ET.SubElement(case, tag, message=(msgs[0].splitlines()[0] if msgs else status)[:300])
        el.text = text
    elif skip_note is not None:
        ET.SubElement(case, "skipped", message=skip_note)
    if warns:
        ET.SubElement(case, "system-out").text = "\n".join(warns)
    return case


def skipped_checks(testscript_path):
    """{test name: note} for tests whose description announces a skipped profile check."""
    if not testscript_path:
        return {}
    ts = json.load(open(testscript_path))
    out = {}
    for t in ts.get("test", []):
        desc = t.get("description", "")
        if "Profile check SKIPPED" in desc:
            out[t["name"]] = desc[desc.index("Profile check SKIPPED"):].strip()
    return out


def convert(reports, testscript_path=None):
    skips = skipped_checks(testscript_path)
    root = ET.Element("testsuites")
    totals = {"tests": 0, "failures": 0, "errors": 0, "skipped": 0}
    for tr in reports:
        name = tr.get("name", "TestReport")
        suite = ET.SubElement(root, "testsuite", name=name)
        if "_error" in tr:
            add_case(suite, "Execution", name, "error", [tr["_error"]], [])
        else:
            parts = []
            if tr.get("setup"):
                parts.append(("Setup", tr["setup"].get("action", [])))
            for t in tr.get("test", []):
                parts.append((t.get("name", "test"), t.get("action", [])))
            if tr.get("teardown"):
                parts.append(("Teardown", tr["teardown"].get("action", [])))
            for tname, actions in parts:
                status, msgs, warns = classify(actions)
                add_case(suite, tname, name, status, msgs, warns)
                if tname in skips:
                    add_case(suite, f"{tname} (profile check)", name, "skip", [], [], skip_note=skips[tname])
        cases = suite.findall("testcase")
        counts = {
            "tests": len(cases),
            "failures": sum(1 for c in cases if c.find("failure") is not None),
            "errors": sum(1 for c in cases if c.find("error") is not None),
            "skipped": sum(1 for c in cases if c.find("skipped") is not None),
        }
        for k, v in counts.items():
            suite.set(k, str(v))
            totals[k] += v
        suite.set("time", "0")
    for k, v in totals.items():
        root.set(k, str(v))
    ET.indent(root)
    return ET.ElementTree(root), totals


def main():
    args = sys.argv[1:]
    ts = args[args.index("--testscript") + 1] if "--testscript" in args else None
    if ts:
        i = args.index("--testscript")
        args = args[:i] + args[i + 2:]
    if len(args) != 2:
        sys.exit(__doc__)
    tree, totals = convert(load_reports(args[0]), ts)
    tree.write(args[1], encoding="utf-8", xml_declaration=True)
    print(f"wrote {args[1]}: {totals['tests']} cases, {totals['failures']} failures, "
          f"{totals['errors']} errors, {totals['skipped']} skipped")


if __name__ == "__main__":
    main()
