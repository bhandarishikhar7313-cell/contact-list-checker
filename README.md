# Contact list checker

Paste a B2B contact list and see which contacts are ready to email, which need fixing and which details are missing. The checks run in Python behind a small FastAPI server.

I built this with Claude Code as part of an application to AeroLeads. It is an independent demo, not an AeroLeads product. `PROMPTS.md` shows how AI was used.

## What it checks

- Repeated emails, ignoring capital letters
- Likely typos such as `gmial.com`, with a suggestion
- Badly written, throwaway, shared (`info@`) and personal emails
- The same person listed twice with different emails
- Missing name, company, title or phone

It does not check whether a mailbox exists. Typo checks cover six common email providers and a few mistyped endings such as `.con`. Suggestions are never applied automatically.

## Privacy

The list is sent to the server, checked in memory and returned. The code does not save or log it. Use the sample or made-up contacts when trying the demo.

## Run it

    pip install -r requirements-dev.txt
    uvicorn main:app --reload
    python -m pytest

Then open http://127.0.0.1:8000. Lists can have up to 20,000 contacts or 2 MB. There is no rate limit yet, so add one before real use.

## Files

- `checker.py`: the checks, with no web code
- `main.py`: the server and its one endpoint, `POST /api/check`
- `static/`: the page
