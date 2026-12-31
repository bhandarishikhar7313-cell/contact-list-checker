"""Checks a pasted contact list. Pure functions: no web framework, no storage."""
import csv
import io
import re
from functools import lru_cache

PERSONAL = {
    "gmail.com", "yahoo.com", "hotmail.com", "outlook.com", "icloud.com", "rediffmail.com", "live.com",
    "aol.com", "protonmail.com", "proton.me", "ymail.com", "mail.com", "gmx.com", "msn.com", "yahoo.co.in",
    "yahoo.in", "yahoo.co.uk", "hotmail.co.uk", "googlemail.com", "email.com", "me.com",
}
TYPO_TARGETS = ("gmail.com", "yahoo.com", "hotmail.com", "outlook.com", "icloud.com", "rediffmail.com")
THROWAWAY = {
    "mailinator.com", "10minutemail.com", "guerrillamail.com", "yopmail.com", "temp-mail.org",
    "trashmail.com", "sharklasers.com", "getnada.com", "maildrop.cc", "dispostable.com",
}
SHARED = {
    "info", "sales", "support", "admin", "contact", "hello", "hr", "office", "careers", "jobs", "help",
    "billing", "accounts", "marketing", "team", "enquiry", "enquiries", "noreply", "no-reply",
}
BAD_ENDINGS = {"con", "cmo", "ocm", "comm", "vom"}  # all meant to be .com

HEADERS = {
    "email": r"e-?mail|work e-?mail|business e-?mail|e-?mail address|e-?mail id|mail",
    "first": r"first|first name|firstname|given name",
    "last": r"last|last name|lastname|surname|family name",
    "name": r"name|full name|fullname|contact|contact name|person",
    "company": r"company|company name|organi[sz]ation|account|account name|employer|business",
    "title": r"title|job title|role|designation|position",
    "phone": r"phone|phone number|mobile|mobile number|telephone|direct phone|work phone|cell",
}
LETTER = r"[^\W_]"  # any letter or digit, in any language
DOMAIN = re.compile(rf"(?:{LETTER}(?:(?:{LETTER}|-){{0,61}}{LETTER})?\.)+(?:{LETTER}|-){{2,}}")

MAX_ROWS = 20_000


class ListError(ValueError):
    """A problem the person can fix. The message is shown to them."""


def parse(text: str) -> list[list[str]]:
    text = text.lstrip("\ufeff").replace("\0", "")
    first = next((line for line in text.splitlines() if line.strip()), "")
    plain = re.sub(r'"[^"]*"', "", first)
    delimiter = max("\t;,", key=plain.count)
    try:
        rows = [[cell.strip() for cell in row]
                for row in csv.reader(io.StringIO(text, newline=""), delimiter=delimiter, skipinitialspace=True)]
    except csv.Error:
        raise ListError("This list could not be read. Check for a missing closing quote.") from None
    return [row for row in rows if any(row)]


def read_columns(rows):
    columns = {}
    for index, heading in enumerate(rows[0]):
        heading = re.sub(r"[_\s]+", " ", heading).strip().lower()
        for key, pattern in HEADERS.items():
            if key not in columns and re.fullmatch(pattern, heading):
                columns[key] = index
                break
    if columns and not any("@" in cell for cell in rows[0]):
        return columns, rows[0], rows[1:]
    # No headings: only the email column can be recognised safely.
    width = max(map(len, rows))
    counts = [sum(i < len(row) and "@" in row[i] for row in rows) for i in range(width)]
    best = counts.index(max(counts)) if any(counts) else None
    header = ["email" if i == best else f"column {i + 1}" for i in range(width)]
    return ({} if best is None else {"email": best}), header, rows


def distance(a: str, b: str) -> int:
    """Edit distance where swapping two neighbouring letters counts as one step."""
    d = [[i + j if not i * j else 0 for j in range(len(b) + 1)] for i in range(len(a) + 1)]
    for i in range(1, len(a) + 1):
        for j in range(1, len(b) + 1):
            d[i][j] = min(d[i - 1][j] + 1, d[i][j - 1] + 1, d[i - 1][j - 1] + (a[i - 1] != b[j - 1]))
            if i > 1 and j > 1 and a[i - 1] == b[j - 2] and a[i - 2] == b[j - 1]:
                d[i][j] = min(d[i][j], d[i - 2][j - 2] + 1)
    return d[-1][-1]


@lru_cache(maxsize=4096)
def suggest_domain(domain: str) -> str | None:
    if domain in PERSONAL:
        return None
    for target in TYPO_TARGETS:
        if abs(len(domain) - len(target)) <= 1 and distance(domain, target) == 1:
            return target
    name, _, ending = domain.rpartition(".")
    return f"{name}.com" if name and ending in BAD_ENDINGS else None


def valid_email(email: str) -> bool:
    if len(email) > 254 or not re.fullmatch(r'[^\s@,;<>()"]+@[^\s@]+', email):
        return False
    local, domain = email.split("@")
    if len(local) > 64 or local.startswith(".") or local.endswith(".") or ".." in local:
        return False
    return DOMAIN.fullmatch(domain) is not None


def check(text: str) -> dict:
    rows = parse(text)
    if not rows:
        raise ListError("Paste a list or choose a CSV file first.")
    columns, header, body = read_columns(rows)
    if "email" not in columns:
        raise ListError('No email column found. Name one column "Email" and try again.')
    if not body:
        raise ListError("Only a heading row was found. Add at least one contact.")
    if len(body) > MAX_ROWS:
        raise ListError(f"This list has {len(body):,} contacts. The limit is {MAX_ROWS:,}, so split it first.")

    seen_email, seen_person, contacts = {}, {}, []
    has_name = bool(columns.keys() & {"name", "first", "last"})
    for line, row in enumerate(body, 1):
        def get(key):
            index = columns.get(key)
            return row[index] if index is not None and index < len(row) else ""

        email = re.sub(r"^mailto:", "", get("email"), flags=re.I).lower()
        name = get("name") or " ".join(filter(None, (get("first"), get("last"))))
        company = get("company")
        fix, look, suggestion, duplicate = [], [], "", False

        if not email:
            fix.append("No email")
        elif not valid_email(email):
            fix.append("Email is not written correctly")
        else:
            local, domain = email.split("@")
            better = suggest_domain(domain)
            if better:
                suggestion = f"{local}@{better}"
                fix.append(f"Possible typo, did you mean {suggestion}?")
            elif domain in THROWAWAY:
                fix.append("Throwaway email service")
            elif local in SHARED:
                look.append("Shared inbox, not a person")
            elif domain in PERSONAL:
                look.append("Personal email, not a work one")
            if email in seen_email:
                duplicate = True
                fix.append(f"Same email as contact {seen_email[email]}")
            else:
                seen_email[email] = line

        if name and company:
            person = " ".join(f"{name}|{company}".lower().split())
            if person not in seen_person:
                seen_person[person] = line
            elif not duplicate:
                look.append(f"Same name and company as contact {seen_person[person]}")

        missing = ["name"] if has_name and not name else []
        missing += [key for key in ("company", "title", "phone") if key in columns and not get(key)]
        contacts.append({
            "line": line, "name": name, "email": email, "fix": fix, "look": look, "missing": missing,
            "suggestion": suggestion, "duplicate": duplicate, "cells": row,
            "status": "fix" if fix else "look" if look else "ready",
        })

    def count(test):
        return sum(1 for contact in contacts if test(contact))

    return {
        "header": header, "contacts": contacts, "total": len(contacts),
        "ready": count(lambda c: c["status"] == "ready"),
        "look": count(lambda c: c["status"] == "look"),
        "fix": count(lambda c: c["status"] == "fix"),
        "duplicates": count(lambda c: c["duplicate"]),
        "typos": count(lambda c: c["suggestion"]),
        "no_email": count(lambda c: not c["email"]),
        "gaps": count(lambda c: not c["email"] or c["missing"]),
        "absent": [key for key in ("company", "title", "phone") if key not in columns],
    }


def safe_cell(value: str) -> str:
    """Stop spreadsheets running a cell as a formula, but leave phones like +91 98... alone."""
    if value[:1] in ("=", "+", "-", "@", "\t") and not re.fullmatch(r"\+[\d\s().-]+", value):
        return "'" + value
    return value


def to_csv(result: dict) -> str:
    """Every contact except repeated emails, with the findings in extra columns."""
    out = io.StringIO()
    writer = csv.writer(out)
    width = len(result["header"])
    label = {"ready": "ready", "look": "review", "fix": "fix"}
    writer.writerow([*map(safe_cell, result["header"]), "check status", "check notes", "suggested email", "missing details"])
    for c in result["contacts"]:
        if not c["duplicate"]:
            cells = (c["cells"] + [""] * width)[:width]
            writer.writerow([safe_cell(v) for v in (
                *cells, label[c["status"]], "; ".join(c["fix"] + c["look"]), c["suggestion"], ", ".join(c["missing"]))])
    return out.getvalue()
