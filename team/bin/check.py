#!/usr/bin/env python3
import json
import os
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
REPO = ROOT.parent

TEMP = []
SUBAGENT = ["scout"]
CONFIGS = ["team-lead", "coder", "reviewer", "qa"]
KIND = {
    "team-lead": "agy",
    "coder": "agy",
    "reviewer": "agy",
    "qa": "agy",
    "scout": "agy",
}
REQUIRED_ASK = [
    "Bash(*herdr agent send-keys*)",
    "Bash(*git push*)",
    "Bash(*gh pr create*)",
    "Bash(*gh pr merge*)",
    "Bash(*psql *)",
    f"Edit(//{str(ROOT / 'AGENTS.md').lstrip('/')})",
    f"Edit(//{str(ROOT / 'CLAUDE.md').lstrip('/')})",
    f"Edit(//{str(ROOT / 'GEMINI.md').lstrip('/')})",
    f"Edit(//{str(REPO / 'README.md').lstrip('/')})",
    f"Edit(//{str(REPO / 'AGENTS.md').lstrip('/')})",
    f"Edit(//{str(REPO / 'CLAUDE.md').lstrip('/')})",
]
REVIEWER_DENY = [
    "Bash(*psql *)",
]

TEMPLATES = [
    "task-card.md",
    "worklog.md",
    "brief.md",
    "evidence.md",
    "review.md",
    "report.md",
]

HANDBOOK_HEADERS = [
    "## 職責",
    "## 可寫範圍",
    "## 禁止",
    "## 交付標準",
    "## 交接對象",
]


def parse_team_env():
    env_path = ROOT / "bin" / "team.env"
    if not env_path.is_file():
        return None, None
    text = env_path.read_text(encoding="utf-8")
    m_prefix = re.search(r'^PREFIX="([^"]*)"', text, re.MULTILINE)
    m_res = re.search(r"^RESIDENT=\(([^)]*)\)", text, re.MULTILINE)
    if not m_prefix or not m_res:
        return None, None
    prefix = m_prefix.group(1)
    resident = [x for x in m_res.group(1).split() if x]
    return prefix, resident


def check_structure(errors):
    prefix, resident = parse_team_env()
    if prefix is None or not resident:
        errors.append("FAIL structure: bin/team.env")
        resident = ["team-lead", "coder", "reviewer", "qa"]

    required_files = [
        ROOT / "AGENTS.md",
        ROOT / "roster.md",
        ROOT / "BOOTSTRAP.md",
        ROOT / "roles" / "AGENTS.md",
        ROOT / "bin" / "team.env",
    ]
    for t in TEMPLATES:
        required_files.append(ROOT / "templates" / t)

    all_roles = resident + TEMP + SUBAGENT
    for r in all_roles:
        required_files.append(ROOT / "roles" / r / "AGENTS.md")
        required_files.append(ROOT / "roles" / r / "worklog" / ".gitkeep")

    for f in required_files:
        if not f.is_file() or (f.stat().st_size == 0 and f.name != ".gitkeep"):
            errors.append(f"FAIL structure: missing or empty {f.relative_to(ROOT)}")

    intake_text = (ROOT / "intake.md").read_text(encoding="utf-8") if (ROOT / "intake.md").is_file() else ""
    if (ROOT / "bin" / "up.sh").exists() or "Phase 5 done" in intake_text:
        for s in ["up.sh", "down.sh", "restart.sh"]:
            sp = ROOT / "bin" / s
            if not sp.is_file() or not os.access(sp, os.X_OK):
                errors.append(f"FAIL structure: missing or not executable bin/{s}")

    allowed_gitkeep = {
        ROOT / "cockpit" / "tasks" / ".gitkeep",
        ROOT / "cockpit" / "questions" / ".gitkeep",
        ROOT / "cockpit" / "proposals" / ".gitkeep",
    }
    for r in all_roles:
        allowed_gitkeep.add(ROOT / "roles" / r / "worklog" / ".gitkeep")

    for dirpath, dirnames, filenames in os.walk(ROOT):
        dp = Path(dirpath)
        dirnames[:] = [d for d in dirnames if d not in (".git", "data", "__pycache__")]
        if ".gitkeep" in filenames:
            gk = dp / ".gitkeep"
            if gk not in allowed_gitkeep:
                errors.append(f"FAIL structure: stray .gitkeep {gk.relative_to(ROOT)}")


def check_sizes(errors):
    _, resident = parse_team_env()
    resident = resident or ["team-lead", "coder", "reviewer", "qa"]
    all_roles = resident + TEMP + SUBAGENT

    agents_md = ROOT / "AGENTS.md"
    if agents_md.is_file() and agents_md.stat().st_size > 9000:
        errors.append(f"FAIL sizes: AGENTS.md {agents_md.stat().st_size} > 9000")

    roles_md = ROOT / "roles" / "AGENTS.md"
    if roles_md.is_file() and roles_md.stat().st_size > 3000:
        errors.append(f"FAIL sizes: roles/AGENTS.md {roles_md.stat().st_size} > 3000")

    for r in all_roles:
        hb = ROOT / "roles" / r / "AGENTS.md"
        if hb.is_file() and hb.stat().st_size > 4000:
            errors.append(f"FAIL sizes: roles/{r}/AGENTS.md {hb.stat().st_size} > 4000")


def check_links(errors):
    _, resident = parse_team_env()
    resident = resident or ["team-lead", "coder", "reviewer", "qa"]
    all_roles = resident + TEMP + SUBAGENT

    expected_links = [
        ROOT / "CLAUDE.md",
        ROOT / "GEMINI.md",
    ]
    for r in all_roles:
        expected_links.append(ROOT / "roles" / r / "CLAUDE.md")

    for lk in expected_links:
        if not lk.is_symlink():
            errors.append(f"FAIL links: not a symlink {lk.relative_to(ROOT)}")
        else:
            target = os.readlink(lk)
            if target != "AGENTS.md":
                errors.append(f"FAIL links: {lk.relative_to(ROOT)} -> {target} (expected AGENTS.md)")
            if not lk.resolve().exists():
                errors.append(f"FAIL links: broken symlink {lk.relative_to(ROOT)}")

    for dirpath, dirnames, filenames in os.walk(ROOT):
        dp = Path(dirpath)
        dirnames[:] = [d for d in dirnames if d not in (".git", "data")]
        for fn in filenames:
            fp = dp / fn
            if fp.is_symlink() and not fp.resolve().exists():
                errors.append(f"FAIL links: broken symlink {fp.relative_to(ROOT)}")


def check_handbooks(errors):
    prefix, resident = parse_team_env()
    prefix = prefix or ""
    resident = resident or ["team-lead", "coder", "reviewer", "qa"]
    all_roles = resident + TEMP + SUBAGENT

    for r in all_roles:
        hb = ROOT / "roles" / r / "AGENTS.md"
        if not hb.is_file():
            errors.append(f"FAIL handbooks: missing roles/{r}/AGENTS.md")
            continue
        lines = [line.strip() for line in hb.read_text(encoding="utf-8").splitlines()]
        for h in HANDBOOK_HEADERS:
            if h not in lines:
                errors.append(f"FAIL handbooks: roles/{r}/AGENTS.md missing {h}")

    intake_text = (ROOT / "intake.md").read_text(encoding="utf-8") if (ROOT / "intake.md").is_file() else ""
    if "Phase 3 done" in intake_text:
        bootstrap_path = ROOT / "BOOTSTRAP.md"
        agents_path = ROOT / "AGENTS.md"
        if bootstrap_path.is_file() and agents_path.is_file():
            b_text = bootstrap_path.read_text(encoding="utf-8")
            a_lines = {line.strip() for line in agents_path.read_text(encoding="utf-8").splitlines()}
            m = re.search(r"^## Phase 4[^\n]*\n(.*?)^### 閘門與一題的路徑", b_text, re.MULTILINE | re.DOTALL)
            if m:
                sec = m.group(1)
                for raw in sec.splitlines():
                    is_rule = bool(re.match(r"^(\d+\.\s+|\s+-\s+)", raw))
                    is_table = raw.strip().startswith("|") and not re.match(r"^\|\s*---", raw.strip())
                    if is_rule or is_table:
                        expected = raw.replace("<PREFIX>", prefix).strip()
                        if expected not in a_lines:
                            errors.append(f"FAIL handbooks: AGENTS.md 協作規矩不符 {expected[:30]}")


def check_config(errors):
    readme_text = (ROOT / "README.md").read_text(encoding="utf-8") if (ROOT / "README.md").is_file() else ""
    for role in CONFIGS:
        kind = KIND.get(role)
        if kind == "claude":
            cfg = ROOT / "config" / f"claude-{role}.json"
            if not cfg.is_file():
                errors.append(f"FAIL config: missing config/claude-{role}.json")
                continue
            try:
                data = json.loads(cfg.read_text(encoding="utf-8"))
            except Exception as e:
                errors.append(f"FAIL config: invalid JSON in config/claude-{role}.json: {e}")
                continue
            perms = data.get("permissions", {})
            if perms.get("defaultMode") != "default":
                errors.append(f"FAIL config: config/claude-{role}.json defaultMode != default")
            asks = perms.get("ask", [])
            for req in REQUIRED_ASK:
                if req not in asks:
                    errors.append(f"FAIL config: config/claude-{role}.json missing ask {req}")
            for lst_name in ("allow", "ask", "deny"):
                for item in perms.get(lst_name, []):
                    if item.startswith(("Edit(", "Read(", "Write(")) and not item.split("(", 1)[1].startswith("//"):
                        errors.append(f"FAIL config: config/claude-{role}.json path not starting with //: {item}")
            socks = data.get("sandbox", {}).get("network", {}).get("allowUnixSockets", [])
            if not any(s.startswith("/") and s.endswith("herdr.sock") for s in socks):
                errors.append(f"FAIL config: config/claude-{role}.json missing herdr.sock in allowUnixSockets")
            if role == "reviewer":
                denies = perms.get("deny", [])
                for d in REVIEWER_DENY:
                    if d not in denies:
                        errors.append(f"FAIL config: config/claude-reviewer.json missing deny {d}")
        elif kind == "agy":
            if "## 安全欄杆" not in readme_text:
                errors.append(f"FAIL config: README.md missing ## 安全欄杆 for agy role {role}")
            else:
                sec = readme_text.split("## 安全欄杆", 1)[1]
                has_row = any(line.strip().startswith("|") and re.search(rf"\b{re.escape(role)}\b", line) for line in sec.splitlines())
                if not has_row:
                    errors.append(f"FAIL config: README.md 安全欄杆 table missing row for {role}")


def main():
    all_sections = ["structure", "sizes", "links", "handbooks", "config"]
    args = sys.argv[1:]
    if args and args[0] == "--only":
        sections = [s for s in args[1:] if s in all_sections]
    else:
        sections = all_sections

    errors = []
    for s in sections:
        if s == "structure":
            check_structure(errors)
        elif s == "sizes":
            check_sizes(errors)
        elif s == "links":
            check_links(errors)
        elif s == "handbooks":
            check_handbooks(errors)
        elif s == "config":
            check_config(errors)

    if errors:
        for e in errors:
            print(e)
        sys.exit(1)
    print("OK")


if __name__ == "__main__":
    main()
