"""Refresh the star count shown on each quest card from the GitHub API.

A card marks the spot with <!--stars:owner/repo--><!--/stars-->. An optional
@x,y,r,size after the repo places the star (centre, radius) and sets the number's
font size; without it the side-card default 344,52,8,14 is used.
"""
import glob, json, math, os, re, sys, urllib.request

AMB = '#e3b341'
MARK = re.compile(r'<!--stars:([\w.-]+/[\w.-]+)(@[\d.,]+)?-->.*?<!--/stars-->', re.S)
DEFAULT = (344, 52, 8, 14)


def fmt(v):
    return f'{v:g}'


def render(repo, opts, n):
    head = f'<!--stars:{repo}{opts or ""}-->'
    if n <= 0:
        return head + '<!--/stars-->'
    x, y, r, fs = (float(v) for v in opts[1:].split(',')) if opts else DEFAULT
    pts = ' '.join(f'{x + (r if k % 2 == 0 else r * .45) * math.sin(k * math.pi / 5):.1f},'
                   f'{y - (r if k % 2 == 0 else r * .45) * math.cos(k * math.pi / 5):.1f}' for k in range(10))
    return (f'{head}<polygon points="{pts}" fill="{AMB}"/>'
            f'<text x="{fmt(x + r + 6)}" y="{fmt(round(y + fs * .35))}" font-size="{fmt(fs)}" font-weight="700" '
            f'fill="{AMB}">{n}</text><!--/stars-->')


def stars(repo):
    req = urllib.request.Request(f'https://api.github.com/repos/{repo}',
                                 headers={'Accept': 'application/vnd.github+json'})
    if os.environ.get('GITHUB_TOKEN'):
        req.add_header('Authorization', f"Bearer {os.environ['GITHUB_TOKEN']}")
    with urllib.request.urlopen(req, timeout=20) as r:
        return json.load(r)['stargazers_count']


def update(text, fetch):
    return MARK.sub(lambda m: render(m.group(1), m.group(2), fetch(m.group(1))), text)


if __name__ == '__main__':
    if '--test' in sys.argv:
        sample = 'a<!--stars:o/r-->old<!--/stars-->b'
        assert update(sample, lambda r: 0) == 'a<!--stars:o/r--><!--/stars-->b'
        out = update(sample, lambda r: 9)
        assert '>9</text>' in out and out.startswith('a<!--stars:o/r--><polygon') and out.endswith('<!--/stars-->b')
        assert '<text x="358" y="57" font-size="14"' in out  # default placement unchanged
        assert update(update(sample, lambda r: 9), lambda r: 9) == out  # idempotent
        big = update('<!--stars:o/r@744,50,13,24--><!--/stars-->', lambda r: 163)
        assert big.startswith('<!--stars:o/r@744,50,13,24--><polygon') and 'font-size="24"' in big and '>163<' in big
        assert update(big, lambda r: 163) == big
        print('ok'); sys.exit()
    for path in glob.glob('assets/*.svg'):
        old = open(path, encoding='utf-8').read()
        new = update(old, stars)  # an API error stops the run, so no card is ever wiped
        if new != old:
            open(path, 'w', encoding='utf-8').write(new)
            print('updated', path)
