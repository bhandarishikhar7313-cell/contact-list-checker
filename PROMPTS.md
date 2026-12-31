# How AI was used

Claude Code wrote the code, tests and first drafts of the growth ideas. I chose the idea, changed the design and decided what to publish. My messages were short, so this lists them as they were, with what each one led to.

1. **Choosing the idea.** Claude Code read the task and AeroLeads' public pages, then offered three ideas: a contact list checker, a cost calculator and a report on AI answers. I picked the contact list checker.
   *Result:* a page that did every check in the browser, with 15 tests.

2. **"Make it in python backend"**
   *Result:* the checks were rewritten in Python with FastAPI, and the page now calls `POST /api/check`. Because lists now go to a server, the page had to stop saying that nothing is uploaded.

## Mistakes found by trying it

- One contact gave the heading "All 1 contact look ready".
- On a phone, long emails were broken over three lines.
