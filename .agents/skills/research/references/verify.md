# Check the quotes

1. Write the claims as a JSON list to a `.raw.json` file in the report directory, unless a hook already saved them there.
   Run `verify-claims <file>.raw.json --expect <number of claims> -o <file>.json`. Rewrite the raw file only if the
   command says it is missing or has the wrong number of claims.
2. For each claim with status `fetch_failed`, read the page another way and set the status to verified or quote_not_found
   by hand, with a note that says how. For a claim from past sessions, grep the cited file.
3. Drop claims whose quote isn't found. Mark claims older than six months as possibly stale.
