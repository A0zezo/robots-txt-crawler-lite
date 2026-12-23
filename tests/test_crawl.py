import pytest

from crawler import Crawler, PolitenessScheduler, RobotsTxt

ROBOTS = """
User-agent: *
Disallow: /private
Allow: /private/public
Disallow: /*.pdf$
Crawl-delay: 2

User-agent: badbot
Disallow: /
"""


class Clock:
    def __init__(self):
        self.now = 0.0

    def __call__(self):
        return self.now


def test_robots_rules_and_precedence():
    robots = RobotsTxt(ROBOTS)
    assert robots.allowed("/")
    assert not robots.allowed("/private")
    assert robots.allowed("/private/public")        # longer Allow wins
    assert not robots.allowed("/files/report.pdf")  # wildcard with end anchor
    assert robots.crawl_delay == 2.0


def test_user_agent_specific_group():
    robots = RobotsTxt(ROBOTS, user_agent="badbot")
    assert not robots.allowed("/anything")


def test_scheduler_waits_per_host():
    clock = Clock()
    scheduler = PolitenessScheduler(default_delay=5, clock=clock)
    assert scheduler.wait_time("a.example") == 0
    scheduler.record("a.example")
    assert scheduler.wait_time("a.example") == 5
    assert scheduler.wait_time("b.example") == 0
    clock.now = 3
    assert scheduler.wait_time("a.example") == 2


def test_crawler_respects_robots_and_dedupes():
    fetched_urls = []

    def fetcher(url):
        fetched_urls.append(url)
        return f"body of {url}"

    crawler = Crawler(fetcher, {"site.example": ROBOTS})
    urls = ["https://site.example/", "https://site.example/private",
            "https://site.example/", "https://site.example/docs"]
    fetched = crawler.crawl(urls)
    assert [url for url, _ in fetched] == ["https://site.example/", "https://site.example/docs"]
    assert fetched_urls == ["https://site.example/", "https://site.example/docs"]
    reasons = dict(crawler.skipped)
    assert reasons["https://site.example/private"] == "disallowed by robots.txt"
    assert reasons["https://site.example/"] == "already fetched"


def test_crawler_waits_between_requests():
    sleeps = []

    class Clock:
        def __init__(self):
            self.now = 0.0

        def __call__(self):
            return self.now

    clock = Clock()

    def sleeper(seconds):
        sleeps.append(round(seconds, 3))
        clock.now += seconds

    crawler = Crawler(lambda url: "ok", {"site.example": ROBOTS}, clock=clock, sleep=sleeper)
    crawler.crawl(["https://site.example/a", "https://site.example/b", "https://site.example/c"])
    assert sleeps == [2.0, 2.0]


def test_validation():
    with pytest.raises(TypeError):
        RobotsTxt(None)
    with pytest.raises(ValueError):
        RobotsTxt(ROBOTS).allowed("/", user_agent="other")
    with pytest.raises(ValueError):
        PolitenessScheduler(default_delay=-1)
