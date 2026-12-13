"""Add the Noctis-style animations to the profile SVGs (CSS + SMIL only: GitHub strips JS).

Usage: python scripts/add_fx.py assets            (in place)
       python scripts/add_fx.py <src_dir> <out_dir>
Background effects go right after the card panel so they stay behind the text; the rest goes
on top. Each block sits between <!--fx*--> markers and is replaced on every run, so the
script can be re-run in place (update_stars.py only touches its own <!--stars--> markers).
"""
import math
import random
import re
import sys
from pathlib import Path

BLUE, GOLD, PURPLE = "#8fb8ff", "#e3b341", "#c58fff"
PAL = {
    "blue": ["#3b6cff", "#8a5cff", "#2fd0ff"],
    "gold": ["#e3b341", "#ff8a3d", "#ffe08a"],
    "purple": ["#8a5cff", "#ff5cc8", "#3b6cff"],
}
TXT = {
    "blue": (BLUE, "#b9a2ff", "#7fe3ff"),
    "gold": (GOLD, "#ffb36b", "#fff0b0"),
    "purple": (PURPLE, "#ff8fd8", "#9fb4ff"),
}
BLOCK = re.compile(r"<!--(fx[bf])-->.*?<!--/\1-->", re.S)

BASE_CSS = """<style>
.fxtw{transform-box:fill-box;transform-origin:center;animation:fxtw 2.2s ease-in-out infinite}
@keyframes fxtw{0%,100%{opacity:0;transform:scale(.3)}50%{opacity:1;transform:scale(1)}}
.fxpulse{animation:fxpulse 2.4s ease-in-out infinite}
@keyframes fxpulse{50%{opacity:.25}}
.fxband{animation:fxband 7s linear infinite}
@keyframes fxband{from{transform:translateY(-60px)}to{transform:translateY(var(--h))}}
@keyframes fxdmg{0%,14%,100%{transform:scale(1)}3%{transform:scale(1.5) translateY(-3px);fill:#fff}7%{transform:scale(.92)}10%{transform:scale(1.06)}}
@media (prefers-reduced-motion:reduce){*{animation:none!important}}
</style>"""


def size(svg):
    w, h = re.search(r'viewBox="0 0 (\d+) (\d+)"', svg).groups()
    return int(w), int(h)


def cyc(colors):
    return ";".join(colors + colors[:1])


def text_fade(fam):
    a, b, c = TXT[fam]
    sel = f'text[fill="{a}"],text[style*="{a}"],tspan[fill="{a}"],text.t'
    return (f"<style>{sel}{{animation:fxtxt{fam} 9s ease-in-out infinite}}"
            f"@keyframes fxtxt{fam}{{0%,100%{{fill:{a}}}33%{{fill:{b}}}66%{{fill:{c}}}}}</style>")


def aurora(w, h, fam, rng):
    """Big soft colour blobs drifting and cross-fading behind the card content."""
    cols = PAL[fam]
    out = [f'<defs><clipPath id="fxpc"><rect x="14" y="16" width="{w-28}" height="{h-30}" rx="8"/></clipPath>']
    for i in range(3):
        rot = cols[i:] + cols[:i]
        out.append(f'<radialGradient id="fxa{i}"><stop offset="0" stop-color="{rot[0]}">'
                   f'<animate attributeName="stop-color" values="{cyc(rot)}" dur="{10+i*3}s" repeatCount="indefinite"/></stop>'
                   f'<stop offset="1" stop-color="{rot[0]}" stop-opacity="0"/></radialGradient>')
    out.append('</defs><g clip-path="url(#fxpc)" opacity=".28">')
    for i in range(3):
        cx, cy = rng.uniform(.1, .9) * w, rng.uniform(.2, .8) * h
        dx, dy = rng.uniform(.15, .3) * w, rng.uniform(.1, .25) * h
        out.append(f'<ellipse cx="{cx:.0f}" cy="{cy:.0f}" rx="{max(w*.35,160):.0f}" ry="{h*.7:.0f}" fill="url(#fxa{i})">'
                   f'<animate attributeName="cx" values="{cx:.0f};{cx+dx:.0f};{cx-dx:.0f};{cx:.0f}" dur="{14+i*4}s" repeatCount="indefinite"/>'
                   f'<animate attributeName="cy" values="{cy:.0f};{cy-dy:.0f};{cy+dy:.0f};{cy:.0f}" dur="{17+i*3}s" repeatCount="indefinite"/></ellipse>')
    out.append("</g>")
    return "".join(out)


def border_fade(w, h, fam):
    return (f'<rect x="14" y="16" width="{w-28}" height="{h-30}" rx="8" fill="none" stroke-width="2" stroke="{PAL[fam][0]}" filter="url(#glow)">'
            f'<animate attributeName="stroke" values="{cyc(PAL[fam])}" dur="9s" repeatCount="indefinite"/>'
            f'<animate attributeName="stroke-opacity" values=".25;.9;.25" dur="4s" repeatCount="indefinite"/></rect>')


def stars(rng, n, w, h):
    return "".join(
        f'<circle cx="{rng.uniform(20, w-20):.0f}" cy="{rng.uniform(22, h-20):.0f}" r="{rng.uniform(.6, 1.4):.1f}" fill="#fff" opacity="0">'
        f'<animate attributeName="opacity" values="0;.9;0" dur="{rng.uniform(2, 5):.1f}s" begin="{rng.uniform(0, 4):.1f}s" repeatCount="indefinite"/></circle>'
        for _ in range(n))


def band(w, h):
    return (f'<defs><linearGradient id="fxbg" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#fff" stop-opacity="0"/>'
            f'<stop offset=".5" stop-color="{BLUE}" stop-opacity=".08"/><stop offset="1" stop-color="#fff" stop-opacity="0"/></linearGradient></defs>'
            f'<rect x="14" y="0" width="{w-28}" height="60" fill="url(#fxbg)" class="fxband" style="--h:{h}px"/>')


def sparkle(x, y, r, color, delay):
    return (f'<path d="M{x} {y-r} L{x+r*.25} {y-r*.25} L{x+r} {y} L{x+r*.25} {y+r*.25} L{x} {y+r} '
            f'L{x-r*.25} {y+r*.25} L{x-r} {y} L{x-r*.25} {y-r*.25}Z" fill="{color}" class="fxtw" style="animation-delay:{delay}s"/>')


def motes(rng, n, x0, x1, ybase, colors):
    out = []
    for _ in range(n):
        x, s = rng.uniform(x0, x1), rng.uniform(1.5, 3.2)
        y = ybase - rng.uniform(0, 30)
        d, b = rng.uniform(3, 6), rng.uniform(0, 5)
        out.append(f'<rect x="{x:.0f}" y="{y:.0f}" width="{s:.1f}" height="{s:.1f}" fill="{colors[0]}" '
                   f'transform="rotate(45 {x:.0f} {y:.0f})" opacity="0">'
                   f'<animate attributeName="opacity" values="0;.9;0" dur="{d:.1f}s" begin="{b:.1f}s" repeatCount="indefinite"/>'
                   f'<animate attributeName="fill" values="{cyc(colors)}" dur="{d:.1f}s" begin="{b:.1f}s" repeatCount="indefinite"/>'
                   f'<animateTransform attributeName="transform" type="translate" additive="sum" values="0 0;{rng.uniform(-10,10):.0f} -{rng.uniform(70,150):.0f}" '
                   f'dur="{d:.1f}s" begin="{b:.1f}s" repeatCount="indefinite"/></rect>')
    return "".join(out)


def shine(x, y, w, h, clip_id, color="#fff", dur=4):
    """A diagonal shine sweeping over an area. skewX(-20) shifts it left by .37*y, hence the longer run."""
    end = x + w + 80 + int(.37 * (y + h))
    return (f'<defs><clipPath id="{clip_id}"><rect x="{x}" y="{y}" width="{w}" height="{h}" rx="6"/></clipPath>'
            f'<linearGradient id="{clip_id}g" x1="0" x2="1"><stop offset="0" stop-color="{color}" stop-opacity="0"/>'
            f'<stop offset=".5" stop-color="{color}" stop-opacity=".22"/><stop offset="1" stop-color="{color}" stop-opacity="0"/></linearGradient></defs>'
            f'<g clip-path="url(#{clip_id})"><rect x="{x-80}" y="{y-20}" width="60" height="{h+40}" fill="url(#{clip_id}g)" transform="skewX(-20)">'
            f'<animate attributeName="x" values="{x-80};{end};{end}" keyTimes="0;.45;1" dur="{dur}s" repeatCount="indefinite"/></rect></g>')


# ---------- header: the Wall ----------

def wall(w, h):
    apex_y, base = 38, h - 14
    cy = (8 * apex_y - 2 * base) / 6  # cubic controls that put the apex at apex_y; steep sides keep the arc off the text
    dome = f"M14 {base} C40 {cy:.0f} {w-40} {cy:.0f} {w-14} {base}"
    return (f'<defs><pattern id="fxhex" width="26" height="45" patternUnits="userSpaceOnUse">'
            f'<path d="M13 0 L26 7.5 L26 22.5 L13 30 L0 22.5 L0 7.5Z M13 30 V45" fill="none" stroke="#7fe3ff" stroke-width="1"/></pattern>'
            f'<radialGradient id="fxwg"><stop offset="0" stop-color="#fff"/><stop offset="1" stop-color="#fff" stop-opacity="0"/></radialGradient>'
            f'<clipPath id="fxdome"><path d="{dome}Z"/></clipPath>'
            f'<mask id="fxwm"><ellipse cx="{w/2:.0f}" cy="{base}" rx="{w*.6:.0f}" ry="{h*.9:.0f}" fill="url(#fxwg)" opacity=".35"/>'
            f'<circle r="120" fill="url(#fxwg)"><animate attributeName="cx" values="60;{w-60};60" dur="9s" repeatCount="indefinite"/>'
            f'<animate attributeName="cy" values="{base};{apex_y+60};{base}" dur="6s" repeatCount="indefinite"/></circle></mask></defs>'
            f'<path d="{dome}Z" fill="#2fd0ff" opacity=".05"/>'
            f'<g clip-path="url(#fxdome)"><rect x="0" y="0" width="{w}" height="{h}" fill="url(#fxhex)" mask="url(#fxwm)" filter="url(#glow)">'
            f'<animate attributeName="opacity" values=".55;1;.55" dur="3.5s" repeatCount="indefinite"/></rect></g>'
            f'<path d="{dome}" fill="none" stroke="#7fe3ff" stroke-width="2" filter="url(#glow)" opacity=".85">'
            f'<animate attributeName="stroke" values="#7fe3ff;#b9a2ff;#3b6cff;#7fe3ff" dur="8s" repeatCount="indefinite"/></path>')


# ---------- damage numbers, level up, coffee HUD ----------

def star_pop(svg, rng):
    """The star counter pops like a damage number; little stars fly out of it."""
    m = re.search(r"<!--stars:[\w./-]+@([\d.]+),([\d.]+),([\d.]+),([\d.]+)-->", svg)
    if not m:
        return "", ""
    x, y, r, fs = (float(v) for v in m.groups())
    css = (f'<style>text[font-size="{fs:g}"][fill="#e3b341"]{{transform-box:fill-box;transform-origin:center;'
           f'paint-order:stroke;stroke:#2b1800;stroke-width:3px;animation:fxdmg 6s 1s ease-out infinite}}</style>')
    out = []
    for i in range(5):
        a = rng.uniform(-2.6, -.5)
        dx, dy = 40 * math.cos(a), 34 * math.sin(a)
        out.append(f'<path d="M0 -5 L1.5 -1.5 L5 -1 L2.3 1.3 L3 5 L0 3 L-3 5 L-2.3 1.3 L-5 -1 L-1.5 -1.5Z" fill="#ffe08a" opacity="0">'
                   f'<animateMotion dur="6s" begin="1s" repeatCount="indefinite" keyPoints="0;0;1;1" keyTimes="0;.02;.2;1" calcMode="linear" path="M{x+r+20:.0f} {y:.0f} l{dx:.0f} {dy:.0f}"/>'
                   f'<animate attributeName="opacity" values="0;1;0;0" keyTimes="0;.03;.2;1" dur="6s" begin="1s" repeatCount="indefinite"/></path>')
    return css, "".join(out)


def stat_pops():
    """Stat values pop one after another; CRITICAL! flies off the Claude Code row."""
    css = "<style>"
    for i, y in enumerate(range(77, 302, 32)):
        css += (f'text[x="450"][y="{y}"]{{transform-box:fill-box;transform-origin:left center;paint-order:stroke;stroke:#0a0d14;stroke-width:3px;'
                f'animation:fxdmg 6s {i*.35:.2f}s ease-out infinite}}')
    css += "</style>"
    crit = ('<text x="452" y="58" font-size="12" font-weight="900" font-style="italic" letter-spacing="1" fill="#ffd23f" '
            'stroke="#3a2400" stroke-width="3" paint-order="stroke" opacity="0">CRITICAL!'
            '<animate attributeName="opacity" values="0;1;1;0;0" keyTimes="0;.02;.15;.22;1" dur="6s" repeatCount="indefinite"/>'
            '<animate attributeName="y" values="64;56;52;44;44" keyTimes="0;.02;.15;.22;1" dur="6s" repeatCount="indefinite"/></text>')
    return css, crit


def coffee_hud():
    """Coffee row only: an FFXV-style slanted HP bar that takes a hit, drains, then regenerates."""
    x, y, w, h, full = 160, 289, 277, 13, 277 * 2 / 20

    def bar(fill, values, kt):
        return (f'<rect width="{full:.1f}" height="{h}" fill="{fill}">'
                f'<animate attributeName="width" values="{values}" keyTimes="{kt}" dur="6s" repeatCount="indefinite"/></rect>')
    return (f'<g transform="translate({x} {y}) skewX(-25)">'
            f'<rect width="{w}" height="{h}" fill="#1b2231" stroke="#2a3345"/>'
            + bar("#fff", f"{full:.1f};{full:.1f};0;0;{full:.1f}", "0;.12;.4;.7;1")
            + bar("#f85149", f"{full:.1f};0;0;0;{full:.1f}", "0;.04;.4;.7;1")
            + f'<rect width="{w}" height="{h}" fill="#f85149" opacity="0"><animate attributeName="opacity" values="0;.35;0;0" keyTimes="0;.04;.12;1" dur="6s" repeatCount="indefinite"/></rect>'
            + '</g>')


def level_up():
    """Avatar box: the XP bar fills, a LEVEL UP! banner covers LV., the level really goes up
    (01 -> 05, then back to 01), and the new number pops when the banner leaves."""
    d, n = 8, 5                    # one level per 8 s cycle, 5 levels per loop
    change, total = .75, d * n     # the number changes at 75% of a cycle, under the banner
    lv = ""
    for k in range(1, n + 1):
        # number k shows from the change in cycle k-1 to the change in cycle k; 01 also covers the wrap
        off = ((k - 1) + change) / n
        if k == 1:
            vals, kt = "1;0;1;1", f"0;{off:.4f};{((n - 1) + change) / n:.4f};1"
        else:
            vals, kt = "0;1;0;0", f"0;{((k - 2) + change) / n:.4f};{off:.4f};1"
        lv += (f'<text x="134" y="208" font-size="12" font-weight="700" fill="{BLUE}" opacity="{1 if k == 1 else 0}">{k:02d}'
               f'<animate attributeName="opacity" values="{vals}" keyTimes="{kt}" calcMode="discrete" dur="{total}s" repeatCount="indefinite"/></text>')

    def slide(kt):
        return f'<animate attributeName="x" values="-120;-120;46;46;212;212" keyTimes="{kt};1" dur="{d}s" repeatCount="indefinite"/>'
    return (
        # XP bar: fills, then empties as the level goes up
        f'<rect x="70" y="170" width="0" height="6" rx="3" fill="#7fe3ff" filter="url(#glow)">'
        f'<animate attributeName="width" values="0;108;108;0;0" keyTimes="0;.55;{change};{change+.01};1" dur="{d}s" repeatCount="indefinite"/></rect>'
        # our own "LV. NN" (the original text is hidden by CSS)
        f'<text x="102" y="208" class="k" font-size="12">LV.</text>'
        f'<g transform="translate(138 204)"><g><animateTransform attributeName="transform" type="scale" values="1;1;1.7;1;1" keyTimes="0;.9;.94;.98;1" dur="{d}s" repeatCount="indefinite"/>'
        f'<g transform="translate(-138 -204)">{lv}</g></g></g>'
        f'<circle cx="138" cy="204" r="4" fill="none" stroke="#7fe3ff" stroke-width="2" opacity="0">'
        f'<animate attributeName="r" values="4;4;26;26" keyTimes="0;.9;.98;1" dur="{d}s" repeatCount="indefinite"/>'
        f'<animate attributeName="opacity" values="0;0;1;0;0" keyTimes="0;.9;.91;.98;1" dur="{d}s" repeatCount="indefinite"/></circle>'
        # straight banner exactly as wide as the box, so it enters and leaves cleanly
        f'<defs><clipPath id="fxlv"><rect x="46" y="184" width="156" height="44" rx="4"/></clipPath>'
        f'<linearGradient id="fxlvg" x1="0" x2="1"><stop offset="0" stop-color="#fff"/><stop offset=".45" stop-color="#7fe3ff"/><stop offset=".5" stop-color="#fff"/><stop offset=".55" stop-color="#7fe3ff"/><stop offset="1" stop-color="#fff"/>'
        f'<animate attributeName="x1" values="-1;1" dur="1.2s" repeatCount="indefinite"/><animate attributeName="x2" values="0;2" dur="1.2s" repeatCount="indefinite"/></linearGradient></defs>'
        f'<g clip-path="url(#fxlv)">'
        f'<rect x="-120" y="190" width="156" height="30" fill="#1e3a66">{slide("0;.56;.62;.88;.96")}</rect>'
        f'<rect x="-120" y="190" width="156" height="2" fill="#7fe3ff">{slide("0;.57;.63;.88;.95")}</rect>'
        f'<rect x="-120" y="218" width="156" height="2" fill="#7fe3ff">{slide("0;.58;.64;.88;.97")}</rect>'
        f'<text x="124" y="211" text-anchor="middle" font-size="15" font-weight="900" font-style="italic" letter-spacing="2" fill="url(#fxlvg)" filter="url(#glow)" opacity="0">LEVEL UP!'
        f'<animate attributeName="opacity" values="0;0;1;1;0;0" keyTimes="0;.62;.64;.86;.88;1" dur="{d}s" repeatCount="indefinite"/></text></g>'
        + sparkle(58, 192, 5, "#fff", 5.1) + sparkle(190, 222, 4, "#7fe3ff", 5.4))


# ---------- per file ----------

def fx_for(name, svg, rng):
    """Return (css, back, front): back sits behind all content, front on top of it."""
    w, h = size(svg)
    if name.startswith("btn-"):  # buttons have no card panel
        return BASE_CSS, "", shine(2, 2, 296, 54, "fxbt", "#fff", 3.2)
    fam = "gold" if name.startswith("legendary") else "purple" if name == "epic" else "blue"
    css = BASE_CSS + text_fade(fam)
    back = [aurora(w, h, fam, rng), stars(rng, max(8, w // 30), w, h), band(w, h), border_fade(w, h, fam)]
    front = []
    if name == "header":
        back += [wall(w, h), motes(rng, 24, 40, 800, h - 14, PAL["blue"])]
    elif name == "profile":
        back += [motes(rng, 12, 56, 192, 168, PAL["blue"])]
        css += '<style>text[x="124"][y="208"]{display:none}</style>'  # replaced by level_up()'s own LV. NN
        front += [level_up(), sparkle(60, 60, 5, BLUE, 0), sparkle(196, 70, 4, "#b9a2ff", 1.1)]
    elif name == "stats":
        css += ('<style>.on{animation:pop .15s ease-out both,fxwave 2.6s ease-in-out infinite}'
                '@keyframes fxwave{50%{filter:brightness(1.35) saturate(1.2)}}rect[y="288"]{display:none}</style>')
        c, crit = stat_pops()
        css += c
        front += [shine(160, 56, 280, 226, "fxsc", "#fff", 3.5), coffee_hud(), crit]
    elif name == "inventory":
        css += "<style>" + "".join(f"svg>g.on:nth-of-type({i})>g{{transform-box:fill-box;animation:fxbob 2.6s {i*.13:.2f}s ease-in-out infinite}}" for i in range(1, 41))
        css += ('@keyframes fxbob{50%{transform:translateY(-4px)}}'
                'svg>rect[rx="6"]{animation:fxglow 3s ease-in-out infinite}@keyframes fxglow{50%{filter:brightness(1.9)}}</style>')
        back += [motes(rng, 16, 40, 800, h - 18, PAL["blue"])]
    elif name == "quests":
        css += ('<style>path[stroke-width="3"][stroke-linecap]{stroke-dasharray:24;animation:fxdraw 5s ease-out infinite}'
                '@keyframes fxdraw{0%{stroke-dashoffset:24}20%,100%{stroke-dashoffset:0}}'
                'rect[fill="#1e3a66"]{animation:fxbox 4s ease-in-out infinite}@keyframes fxbox{50%{fill:#3a2f7a}}</style>')
        front += [sparkle(52, 339, 16, GOLD, 0)]
    elif name.startswith("legendary") or name == "epic":
        if name != "epic":
            css += ('<style>polygon[points^="214,54"]{transform-box:fill-box;transform-origin:center;animation:fxspin 3s linear infinite}'
                    '@keyframes fxspin{to{transform:rotate(360deg)}}'
                    '#gold stop:first-child{animation:fxg1 6s ease-in-out infinite}#gold stop:last-child{animation:fxg2 6s ease-in-out infinite}'
                    '@keyframes fxg1{50%{stop-color:#ff8a3d}}@keyframes fxg2{50%{stop-color:#fff6d0}}</style>')
            back += [motes(rng, 14, 220, 800, h - 18, PAL["gold"])]
            front += [shine(34, 32, 150, 150, "fxic", "#fff", 4.5), sparkle(44, 40, 6, GOLD, 0), sparkle(176, 176, 5, "#ffe08a", 1.1)]
        else:
            back += [motes(rng, 10, 40, 800, h - 12, PAL["purple"])]
        c, pops = star_pop(svg, rng)
        css += c
        front += [pops]
    elif name == "continue":
        css += ('<style>.blink{animation:fxnudge .8s ease-in-out infinite}@keyframes fxnudge{50%{transform:translateX(6px)}}'
                'text[filter]{animation:fxyes 2s ease-in-out infinite}@keyframes fxyes{0%,100%{fill:#8fb8ff}50%{fill:#b9a2ff}}</style>')
        back += [motes(rng, 18, 40, 800, h - 16, PAL["blue"])]
    return css, "".join(back), "".join(front)


def apply(svg, name):
    svg = BLOCK.sub("", svg)
    rng = random.Random(name)  # stable output: same file, same particles
    css, back, front = fx_for(name, svg, rng)
    if back:  # right after the card panel, before any text
        m = re.search(r'<rect x="14" y="16"[^>]*/>', svg)
        svg = svg[:m.end()] + f"<!--fxb-->{back}<!--/fxb-->" + svg[m.end():]
    i = svg.rindex("</svg>")
    return svg[:i] + f"<!--fxf-->{css}{front}<!--/fxf-->" + svg[i:]


def main(src, out):
    out.mkdir(parents=True, exist_ok=True)
    for f in sorted(src.glob("*.svg")):
        (out / f.name).write_text(apply(f.read_text(encoding="utf-8"), f.stem), encoding="utf-8")


if __name__ == "__main__":
    if "--test" in sys.argv:
        demo = ('<svg viewBox="0 0 400 160"><rect x="14" y="16" width="372" height="130"/><text>x</text>'
                '<!--stars:o/r@344,52,8,14--><!--/stars--></svg>')
        once = apply(demo, "side1")
        assert apply(once, "side1") == once, "re-running must not stack effects"
        assert once.index("<!--fxb-->") < once.index("<text>"), "background must stay behind text"
        print("ok")
        sys.exit()
    src = Path(sys.argv[1])
    main(src, Path(sys.argv[2]) if len(sys.argv) > 2 else src)
