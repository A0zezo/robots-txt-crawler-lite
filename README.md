# robots-txt-crawler-lite

A polite crawler: parse robots.txt, match rules the way the standard says (longest pattern wins, Allow breaks ties), wait between requests to the same host, and never fetch the same URL twice. No sockets are opened; the fetcher is passed in, which is what makes the politeness testable.

## Layout

```
crawler/crawl.py       RobotsTxt, PolitenessScheduler, Crawler
tests/test_crawl.py   6 tests
demo.py               the run below
```

## Run it

```
pip install -r requirements.txt
python demo.py
python -m pytest -q
```

## Real output

`python demo.py`:

```
robots.txt decisions:
  /                      allowed: True
  /admin                 allowed: False
  /admin/login           allowed: False
  /private               allowed: False
  /private/about         allowed: True
  /files/a.pdf           allowed: False
  /files/a.html          allowed: True
  crawl delay: 2.0s

crawl results:
  fetched https://docs.example/
  fetched https://docs.example/private/about
  fetched https://docs.example/guide

skipped:
  https://docs.example/admin                 disallowed by robots.txt
  https://docs.example/                      already fetched
  https://docs.example/files/manual.pdf      disallowed by robots.txt

requests made: 3, waits inserted: [2.0, 2.0]
```

`python -m pytest -q`:

```
......                                                                   [100%]
6 passed in 0.01s
```

## What the numbers say

- Rule matching behaves: `/admin` and `/private` are disallowed, `/private/about` is allowed because the longer Allow wins, `/files/a.pdf` is blocked by the wildcard-plus-anchor rule, and `/files/a.html` is not.
- A six-URL queue over that robots.txt fetched three pages, skipped two as disallowed and one as already fetched, and inserted two waits of 2.0 seconds from the Crawl-delay line.
- A per-host scheduler keeps its own next-allowed time: after a fetch to a.example, a request to b.example still goes immediately.
- A user-agent-specific group (`badbot: Disallow: /`) is picked over the `*` group when it matches.

## Limits

- No networking. The crawler takes a fetcher function, so it is a scheduler and a policy engine, not a downloader.
- User-agent matching is exact or `*`. Real robots.txt matching is a prefix rule on the token, so a group for `Googlebot` would not match `Googlebot-News` here.
- Only `*` and a trailing `$` are supported in patterns, which is what the major crawlers implement, but the spec is looser.
- No sitemap parsing, no retry or backoff on errors, no robots.txt caching with an expiry, and no crawl depth or domain limits.
- The crawler does not extract links; the caller supplies the queue, so politeness is only as good as that queue.
