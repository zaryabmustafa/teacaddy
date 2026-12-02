"""Write assets/readme/banner-{light,dark}.svg for the README."""
from pathlib import Path

G = ["#f2c94c", "#b9c86e", "#a7bacd", "#bba6e2", "#dcab93"]
FONT = "Archivo, 'Segoe UI', 'Helvetica Neue', Arial, sans-serif"
MONO = "'JetBrains Mono', Consolas, 'SF Mono', Menlo, monospace"


def mark(x, y, size, shell):
    s = size / 64
    stripes = "".join(
        f'<rect x="{13 + i * 7.9:.1f}" y="19" width="6.4" height="21" rx="1" fill="{c}"/>' for i, c in enumerate(G))
    return (f'<g transform="translate({x} {y}) scale({s:.4f})">'
            f'<path d="M12 8h34l10 10v34a4 4 0 0 1-4 4H12a4 4 0 0 1-4-4V12a4 4 0 0 1 4-4z" fill="{shell}"/>'
            f'{stripes}<rect x="13" y="45" width="11" height="5" rx="1" fill="#b08a4a"/></g>')


def rack(x, y, t):
    """Three cartridge rows, newest generation first, like the panel's rack."""
    rows = [("RG001", "games/", "merge-kingdom", 5), ("RG002", "sdk/", "analytics", 3), ("RG003", "web/", "site", 5)]
    out = [f'<g transform="translate({x} {y})">',
           f'<rect width="440" height="192" rx="10" fill="{t["face"]}" stroke="{t["line"]}"/>']
    for r, (vol, owner, name, kept) in enumerate(rows):
        yy = r * 64
        if r:
            out.append(f'<rect x="1" y="{yy}" width="438" height="1" fill="{t["line"]}"/>')
        out.append(f'<rect x="18" y="{yy + 21}" width="62" height="22" rx="4" fill="{t["plate"]}"/>'
                   f'<text x="49" y="{yy + 37}" text-anchor="middle" font-family="{MONO}" font-size="13" font-weight="600" fill="{t["plate_ink"]}">{vol}</text>'
                   f'<text x="96" y="{yy + 37}" font-family="{FONT}" font-size="14" font-weight="500" fill="{t["faint"]}">{owner}<tspan font-weight="600" fill="{t["ink"]}">{name}</tspan></text>')
        for i in range(5):
            bx = 254 + i * 35
            if i < kept:
                out.append(f'<rect x="{bx}" y="{yy + 18}" width="32" height="28" rx="2" fill="{G[i]}"/>')
            else:
                out.append(f'<rect x="{bx + .5}" y="{yy + 18.5}" width="31" height="27" rx="2" fill="none" stroke="{t["line"]}" stroke-dasharray="3 3"/>')
    out.append("</g>")
    return "".join(out)


THEMES = {
    "light": dict(bg="#e9ebec", stroke="#d3d7da", face="#ffffff", line="#d3d7da", ink="#1f2326", muted="#4f565c",
                  faint="#656c72", plate="#f4ecdd", plate_ink="#7a5d2a", shell="#23272b"),
    "dark": dict(bg="#23272b", stroke="#34393e", face="#2b3136", line="#3a4046", ink="#eceef0", muted="#bcc2c7",
                 faint="#9aa1a7", plate="#3a3226", plate_ink="#dcbd85", shell="#474e55"),
}
out = Path("assets/readme")
out.mkdir(parents=True, exist_ok=True)
for name, t in THEMES.items():
    svg = (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1280 320" width="1280" height="320" role="img" '
           f'aria-label="Teacaddy: nightly, tape-style backups for Gitea.">'
           f'<rect x="0.5" y="0.5" width="1279" height="319" rx="24" fill="{t["bg"]}" stroke="{t["stroke"]}"/>'
           f'{mark(64, 64, 120, t["shell"])}'
           f'<text x="208" y="140" font-family="{FONT}" font-size="76" font-weight="700" letter-spacing="-1.5" fill="{t["ink"]}">Teacaddy</text>'
           f'<text x="212" y="188" font-family="{FONT}" font-size="28" font-weight="500" fill="{t["muted"]}">Nightly, tape-style backups for Gitea</text>'
           f'<text x="212" y="246" font-family="{FONT}" font-size="19" font-weight="500" fill="{t["faint"]}">Every repository and its LFS files, archived on a schedule.</text>'
           f'<text x="212" y="274" font-family="{FONT}" font-size="19" font-weight="500" fill="{t["faint"]}">The last five kept. A rack to watch it.</text>'
           f'{rack(780, 64, t)}</svg>\n')
    (out / f"banner-{name}.svg").write_text(svg, encoding="utf-8")
print("ok")
