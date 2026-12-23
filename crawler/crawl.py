"""A polite crawler: parse robots.txt, wait between requests to the same host, never fetch a URL twice.

Robots rules are matched the way the standard says: the longest matching pattern wins, and on a tie
Allow beats Disallow. The scheduler keeps one next-allowed time per host, so a fast host does not make
the crawler hammer a slow one. Nothing here opens a socket; the fetcher is passed in, which is what
makes the politeness testable.
"""
from __future__ import annotations

import re
import time
from urllib.parse import urlparse


class RobotsTxt:
    def __init__(self, text: str = "", user_agent: str = "*"):
        if not isinstance(text, str):
            raise TypeError("robots.txt is text")
        self.user_agent = user_agent.lower()
        self.rules: list[tuple[bool, str]] = []
        self.crawl_delay: float | None = None
        self._parse(text)

    def _parse(self, text: str) -> None:
        groups: list[tuple[list[str], list[tuple[bool, str]], float | None]] = []
        agents: list[str] = []
        rules: list[tuple[bool, str]] = []
        delay: float | None = None
        for raw_line in text.splitlines():
            line = raw_line.split("#", 1)[0].strip()
            if not line or ":" not in line:
                continue
            field, value = line.split(":", 1)
            field = field.strip().lower()
            value = value.strip()
            if field == "user-agent":
                if rules or delay is not None:
                    groups.append((agents, rules, delay))
                    agents, rules, delay = [], [], None
                agents.append(value.lower())
            elif field in ("allow", "disallow"):
                if not agents:
                    continue
                rules.append((field == "allow", value))
            elif field == "crawl-delay":
                try:
                    delay = float(value)
                except ValueError:
                    continue
        if agents:
            groups.append((agents, rules, delay))

        chosen = None
        for group_agents, group_rules, group_delay in groups:
            if self.user_agent in group_agents:
                chosen = (group_rules, group_delay)
                break
        if chosen is None:
            for group_agents, group_rules, group_delay in groups:
                if "*" in group_agents:
                    chosen = (group_rules, group_delay)
                    break
        if chosen:
            self.rules, self.crawl_delay = chosen[0], chosen[1]

    @staticmethod
    def _matches(pattern: str, path: str) -> bool:
        if pattern == "":
            return False
        expression = "^" + re.escape(pattern).replace(r"\*", ".*")
        if pattern.endswith("$"):
            expression = expression[:-len(r"\$")] + "$"
        return re.match(expression, path) is not None

    def allowed(self, path: str, user_agent: str | None = None) -> bool:
        if user_agent is not None and user_agent.lower() != self.user_agent:
            raise ValueError("this RobotsTxt was parsed for a different user agent")
        target = path or "/"
        best: tuple[int, bool] | None = None
        for is_allow, pattern in self.rules:
            if self._matches(pattern, target):
                score = (len(pattern), is_allow)
                if best is None or score > (best[0], best[1]):
                    best = (len(pattern), is_allow)
        return True if best is None else best[1]


class PolitenessScheduler:
    def __init__(self, default_delay: float = 1.0, clock=None):
        if default_delay < 0:
            raise ValueError("delay must not be negative")
        self.default_delay = default_delay
        self._clock = clock or time.monotonic
        self._next_allowed: dict[str, float] = {}

    def wait_time(self, host: str, delay: float | None = None) -> float:
        ready_at = self._next_allowed.get(host, 0.0)
        return max(0.0, ready_at - self._clock())

    def record(self, host: str, delay: float | None = None) -> None:
        interval = self.default_delay if delay is None else delay
        self._next_allowed[host] = self._clock() + interval


class Crawler:
    def __init__(self, fetcher, robots_by_host: dict | None = None, delay: float = 0.0,
                 clock=None, sleep=None):
        self.fetcher = fetcher
        self.robots = {host: RobotsTxt(text) for host, text in (robots_by_host or {}).items()}
        self.scheduler = PolitenessScheduler(delay, clock=clock)
        self.seen: set[str] = set()
        self.skipped: list[tuple[str, str]] = []
        self._sleep = sleep or (lambda seconds: None)

    def crawl(self, urls):
        fetched = []
        for url in urls:
            if url in self.seen:
                self.skipped.append((url, "already fetched"))
                continue
            parsed = urlparse(url)
            host = parsed.netloc
            path = parsed.path or "/"
            robots = self.robots.get(host)
            if robots is not None and not robots.allowed(path):
                self.skipped.append((url, "disallowed by robots.txt"))
                continue
            wait = self.scheduler.wait_time(host)
            if wait > 0:
                self._sleep(wait)
            self.seen.add(url)
            fetched.append((url, self.fetcher(url)))
            delay = robots.crawl_delay if robots and robots.crawl_delay is not None else None
            self.scheduler.record(host, delay)
        return fetched
