import time

import pytest

from checker import MAX_ROWS, ListError, check, parse, suggest_domain, to_csv, valid_email


def one(email):
    return check(f"Email\n{email}")["contacts"][0]


def test_reads_quotes_commas_and_line_breaks():
    assert parse('a,b\n"x, y","line1\nline2 ""q"""') == [["a", "b"], ["x, y", 'line1\nline2 "q"']]


@pytest.mark.parametrize("text", ["\ufeffName\tEmail\r\nA B\ta@acme.io\r\n", "Name;Email\nA B;a@acme.io"])
def test_reads_other_separators(text):
    assert check(text)["ready"] == 1


def test_works_without_headings():
    result = check("Asha,asha@acme.io\nRavi,ravi@acme.io")
    assert (result["total"], result["ready"]) == (2, 2)
    assert check("a@acme.io\nb@acme.io")["total"] == 2


@pytest.mark.parametrize("text, message", [
    ("  \n ", "Paste"), ("Name,Company\nA,B", "email column"), ("Name,Email", "heading"),
    ("Email\n" + "a@acme.io\n" * (MAX_ROWS + 1), "limit"), ('Email\n"' + "x" * 200_000, "could not be read"),
])
def test_explains_what_is_wrong(text, message):
    with pytest.raises(ListError, match=message):
        check(text)


@pytest.mark.parametrize("domain, better", [
    ("gmial.com", "gmail.com"), ("gmai.com", "gmail.com"), ("gmail.con", "gmail.com"),
    ("gmail.co", "gmail.com"), ("acme.con", "acme.com"),
])
def test_finds_typos(domain, better):
    assert suggest_domain(domain) == better


@pytest.mark.parametrize("domain", ["mail.com", "email.com", "ymail.com", "gmail.com", "acme.co", "acme.io", "yahoo.co.in"])
def test_real_domains_are_not_typos(domain):
    assert suggest_domain(domain) is None


@pytest.mark.parametrize("email", ["a.b+c@acme.co.in", "o'neil@acme.com", "x@müller.de"])
def test_good_emails(email):
    assert valid_email(email)


@pytest.mark.parametrize("email", ["a@b", "a b@acme.com", "a@@acme.com", ".a@acme.com", "a..b@acme.com", "a@-acme.com", "a@acme..com"])
def test_broken_emails(email):
    assert not valid_email(email)


def test_repeats_ignore_capitals_and_the_first_stays():
    result = check("Email\nA@acme.io\na@ACME.io")
    assert result["duplicates"] == 1
    assert result["contacts"][0]["status"] == "ready"


def test_same_person_with_another_email_is_only_for_review():
    result = check("Name,Company,Email\nAsha Rao,Acme,asha@acme.io\nasha  rao,ACME,a.rao@acme.io")
    assert result["duplicates"] == 0
    assert result["contacts"][1]["status"] == "look"


@pytest.mark.parametrize("email, status", [("info@acme.io", "look"), ("asha@gmail.com", "look"), ("x@mailinator.com", "fix")])
def test_kinds_of_email(email, status):
    assert one(email)["status"] == status


def test_missing_details_only_for_columns_the_list_has():
    result = check("Name,Email,Phone\nAsha,asha@acme.io,")
    assert result["contacts"][0]["missing"] == ["phone"]
    assert result["absent"] == ["company", "title"]


def test_counts_add_up():
    result = check("Email,Phone\na@acme.io,1\na@acme.io,1\nbad,\n,2\ninfo@acme.io,3")
    assert result["ready"] + result["look"] + result["fix"] == result["total"] == 5


def test_download_drops_repeats_keeps_phones_and_blocks_formulas():
    out = to_csv(check("Name,Email,Phone\n=1+1,a@acme.io,+91 98765 43210\nB,a@acme.io,1"))
    assert len(out.splitlines()) == 2
    assert "'=1+1" in out and ",+91 98765 43210," in out


def test_full_size_list_is_quick():
    start = time.perf_counter()
    text = "Email\n" + "\n".join(f"p{i}@company{i % 5000}.com" for i in range(MAX_ROWS))
    assert check(text)["ready"] == MAX_ROWS
    assert time.perf_counter() - start < 5
