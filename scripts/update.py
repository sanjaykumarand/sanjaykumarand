import os, re, json, datetime as dt, urllib.request

USER = "sanjaykumarand"
Q = """query($u:String!,$c:String){user(login:$u){followers{totalCount}
contributionsCollection{contributionCalendar{totalContributions weeks{contributionDays{date contributionCount weekday contributionLevel}}}}
repositories(first:100,after:$c,ownerAffiliations:OWNER,isFork:false,privacy:PUBLIC){pageInfo{hasNextPage endCursor}
nodes{name stargazerCount languages(first:20){edges{size node{name}}}}}}}"""

def fetch():
    repos, cursor = [], None
    while True:
        body = json.dumps({"query": Q, "variables": {"u": USER, "c": cursor}}).encode()
        req = urllib.request.Request("https://api.github.com/graphql", body,
              {"Authorization": "bearer " + os.environ["GH_TOKEN"]})
        data = json.load(urllib.request.urlopen(req))
        if "errors" in data: raise SystemExit(data["errors"])
        u = data["data"]["user"]; r = u["repositories"]; repos += r["nodes"]
        if not r["pageInfo"]["hasNextPage"]: return u, repos
        cursor = r["pageInfo"]["endCursor"]

def num(svg, label, value):
    return re.sub(r'(>%s</text>\s*<text [^>]*>)\d[\d,]*(<)' % label, rf'\g<1>{value}\2', svg)

def cell(x, y):
    return (f"M{x+2.5:.1f} {y:.1f}h6.9a2.5 2.5 0 0 1 2.5 2.5v6.9a2.5 2.5 0 0 1-2.5 2.5h-6.9"
            f"a2.5 2.5 0 0 1-2.5-2.5v-6.9a2.5 2.5 0 0 1 2.5-2.5z")

def main():
    u, repos = fetch()
    cal = u["contributionsCollection"]["contributionCalendar"]
    weeks = [w["contributionDays"] for w in cal["weeks"]]
    days = [d for w in weeks for d in w]
    total, followers = cal["totalContributions"], u["followers"]["totalCount"]
    active = sum(d["contributionCount"] > 0 for d in days)
    best = run = 0
    for d in days:
        run = run + 1 if d["contributionCount"] else 0
        best = max(best, run)
    stars = sum(r["stargazerCount"] for r in repos)
    size = {}
    for r in repos:
        for e in r["languages"]["edges"]:
            size[e["node"]["name"]] = size.get(e["node"]["name"], 0) + e["size"]
    all_size = sum(size.values()) or 1
    pct = {k: f"{v*100/all_size:.0f}%" for k, v in size.items()}

    # weekly line chart
    sums = [sum(d["contributionCount"] for d in w) for w in weeks]
    top = max(sums) or 1
    step = 330 / max(len(sums) - 1, 1)
    pts = [(262 + i*step, 162 - v/top*110) for i, v in enumerate(sums)]
    line = f"M{pts[0][0]:.1f} {pts[0][1]:.1f}"
    for (a, b), (c, d) in zip(pts, pts[1:]):
        m = (a + c) / 2
        line += f"C{m:.1f} {b:.1f} {m:.1f} {d:.1f} {c:.1f} {d:.1f}"

    # weekday bars, Monday first
    wd = [0]*7
    for d in days: wd[(d["weekday"] - 1) % 7] += d["contributionCount"]
    peak, busy = max(wd) or 1, wd.index(max(wd))
    names = "Monday Tuesday Wednesday Thursday Friday Saturday Sunday".split()

    levels = ["NONE", "FIRST_QUARTILE", "SECOND_QUARTILE", "THIRD_QUARTILE", "FOURTH_QUARTILE"]
    heat = ["".join(cell(28 + 15.9*i, 50 + 16.6*d["weekday"])
            for i, w in enumerate(weeks) for d in w if d["contributionLevel"] == l) or "M0 0"
            for l in levels]
    months, seen = [], None
    for i, w in enumerate(weeks):
        m = dt.date.fromisoformat(w[0]["date"])
        if m.month != seen:
            if seen is not None: months.append((28 + 15.9*i, m.strftime("%b")))
            seen = m.month

    for theme in ("light", "dark"):
        path = f"assets/bento-hero-{theme}.svg"
        s = open(path, encoding="utf-8").read()
        s = num(s, "Contributions", total)
        s = num(s, "Best streak", best)
        s = num(s, "Stars earned", stars)
        s = re.sub(r">\d+ followers<", f">{followers} followers<", s)
        s = re.sub(r"\d[\d,]* contributions in the last year on \d+ active days, a best streak of \d+ days, \d+ stars, \d+ followers",
                   f"{total} contributions in the last year on {active} active days, a best streak of {best} days, {stars} stars, {followers} followers", s)
        for name, p in pct.items():
            s = re.sub(r"(>%s</text>\s*<text [^>]*>)\d+%%(<)" % re.escape(name), rf"\g<1>{p}\2", s)

        s = re.sub(r'(<path class="draw" d=")[^"]*', lambda m: m[1] + line, s)
        s = re.sub(r'(<path class="fade"[^>]*? d=")[^"]*("[^>]*url\(#fall\))',
                   lambda m: m[1] + line + "L592 184L262 184Z" + m[2], s)

        s = re.sub(r">Busiest on \w+<", f">Busiest on {names[busy]}s<", s)
        i = iter(range(7))
        def bar(m):
            k = next(i); h = wd[k]/peak*74
            color = "#c9431a" if k == busy else "#5a5f6b"
            if theme == "dark":
                color = hi if k == busy else lo
            return f'{m[1]}y="{136-h:.1f}"{m[2]}height="{h:.1f}"{m[3]}{color}'
        fills = re.findall(r'class="grow"[^>]*fill="([^"]+)"', s)
        hi = max(set(fills), key=lambda c: -fills.count(c)); lo = max(set(fills), key=fills.count)
        s = re.sub(r'(<rect class="grow" style="[^"]*" x="[^"]*" )y="[^"]*"( width="25.1" )height="[^"]*"( rx="7" fill=")[^"]*', bar, s)

        start = s.index('<clipPath id="t-map">')
        head, tail = s[:start], s[start:]
        it = iter(heat)
        tail = re.sub(r'(<path class="fade"[^>]*? d=")[^"]*', lambda m: m[1] + next(it, "M0 0"), tail, count=5)
        labels = re.findall(r'<text x="[^"]*" y="38"[^>]*>\w{3}</text>', tail)
        if labels:
            tpl = labels[0]
            new = "".join(re.sub(r'x="[^"]*"', f'x="{x:.1f}"', re.sub(r">\w{3}<", f">{n}<", tpl)) for x, n in months)
            a = tail.index(labels[0]); b = tail.index(labels[-1]) + len(labels[-1])
            tail = tail[:a] + new + tail[b:]
        open(path, "w", encoding="utf-8").write(head + tail)

    by_name = {r["name"].lower(): r["stargazerCount"] for r in repos}
    for path in ["assets/bento-panel-light.svg", "assets/bento-panel-dark.svg", "README.md"]:
        s = open(path, encoding="utf-8").read()
        for r in repos:
            n, c = re.escape(r["name"]), r["stargazerCount"]
            if path.endswith(".svg"):
                s = re.sub(r"(>%s</text>(?:(?!font-weight=\"700\").)*?, )\d+( [Ss]tars)" % n, rf"\g<1>{c}\2", s, flags=re.S|re.I)
            else:
                s = re.sub(r"(/%s\)\*\*[^\n]*\n\s*<sub>[^★<]*★ )\d+" % n, rf"\g<1>{c}", s, flags=re.I)
            s = re.sub(r"(%s, \w+, )\d+( [Ss]tars)" % n, rf"\g<1>{c}\2", s, flags=re.I)
        if path == "README.md":
            s = re.sub(r"\d+ contributions in the last year on \d+ active days, a best streak of \d+ days, \d+ stars, \d+ followers",
                       f"{total} contributions in the last year on {active} active days, a best streak of {best} days, {stars} stars, {followers} followers", s)
            for name, p in pct.items():
                s = re.sub(r"(\b%s )\d+%%" % re.escape(name), rf"\g<1>{p}", s)
        open(path, "w", encoding="utf-8").write(s)

if __name__ == "__main__":
    main()
