"""Parse a robots.txt, then crawl a small queue with a fake fetcher and a simulated clock."""
from crawler import Crawler, RobotsTxt

ROBOTS = """
User-agent: *
Disallow: /admin
Disallow: /private
Allow: /private/about
Disallow: /*.pdf$
Crawl-delay: 2
"""

robots = RobotsTxt(ROBOTS)
print("robots.txt decisions:")
for path in ["/", "/admin", "/admin/login", "/private", "/private/about", "/files/a.pdf", "/files/a.html"]:
    print(f"  {path:22} allowed: {robots.allowed(path)}")
print(f"  crawl delay: {robots.crawl_delay}s")
print()

class Clock:
    def __init__(self):
        self.now = 0.0

    def __call__(self):
        return self.now

clock = Clock()
sleeps = []

def sleeper(seconds):
    sleeps.append(round(seconds, 2))
    clock.now += seconds

fetched = []

def fetcher(url):
    fetched.append(url)
    return f"<html>{url}</html>"

crawler = Crawler(fetcher, {"docs.example": ROBOTS}, clock=clock, sleep=sleeper)
queue = [
    "https://docs.example/",
    "https://docs.example/admin",
    "https://docs.example/private/about",
    "https://docs.example/guide",
    "https://docs.example/",
    "https://docs.example/files/manual.pdf",
]
results = crawler.crawl(queue)

print("crawl results:")
for url, body in results:
    print(f"  fetched {url}")
print()
print("skipped:")
for url, reason in crawler.skipped:
    print(f"  {url:42} {reason}")
print()
print(f"requests made: {len(fetched)}, waits inserted: {sleeps}")
