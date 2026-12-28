"""Semi-cartoon SVG of the panel, sky and sun for one minute."""
import numpy as np


def _cardinal(azimuth):
    dirs = ["N", "NE", "E", "SE", "S", "SW", "W", "NW"]
    return dirs[int((azimuth % 360 + 22.5) // 45) % 8]


def scene(row, t, site=None):
    site = site or {}
    tilt = float(np.clip(site.get("tilt", 10), 0, 90))
    azimuth = float(site.get("azimuth", 180)) % 360
    hour = t.hour + t.minute / 60
    up = np.sin(np.pi * (hour - 6) / 12)          # sun arc, 06:00 to 18:00
    night = up <= 0
    cloud, rain = row.cloud / 100, row.rain > 0.1
    sky = "#14213d" if night else "#f4a261" if up < 0.3 else "#9aaab8" if cloud > 0.7 else "#7ec8f2"
    s = [f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 800 420" width="800" height="420">',
         f'<rect width="800" height="420" fill="{sky}"/>']
    if night:
        s += [f'<circle cx="{(i*137)%790}" cy="{(i*71)%220}" r="2" fill="#fff"/>' for i in range(1, 30)]
        s.append('<circle cx="660" cy="80" r="32" fill="#f1f0dc"/>')
    else:
        x, y = 60 + 680 * (hour - 6) / 12, 280 - 220 * up
        s.append(f'<circle cx="{x}" cy="{y}" r="38" fill="#ffd23f" stroke="#f79d00" stroke-width="7"/>')
    for i in range(int(round(cloud * 5))):
        x, y = (i * 173 + t.minute * 2) % 760, 55 + (i % 3) * 35
        s.append(f'<g fill="{"#6c7785" if rain else "#fff"}" opacity=".92"><circle cx="{x}" cy="{y}" r="26"/>'
                 f'<circle cx="{x+30}" cy="{y-14}" r="34"/><circle cx="{x+64}" cy="{y}" r="25"/>'
                 f'<rect x="{x}" y="{y}" width="64" height="26"/></g>')
    s.append('<path d="M0 310Q200 260 420 310T800 300V420H0Z" fill="#6ab04c"/>')
    s.append('<g stroke="#3d2b1f" stroke-width="5"><path d="M60 325v-55h90v55" fill="#e9c46a"/>'
             '<path d="M45 272l60-45 60 45Z" fill="#c0503a"/></g>')

    # Panel drawn in 3D: tilt rotates the panel, azimuth rotates it about vertical.
    # Camera is to the south looking north, so screen-right is east and screen-up is north.
    scale, elev = 150.0, np.radians(25)
    ox, oy = 430.0, 365.0

    def project(p):
        x, y, z = p
        persp = 1.0 - 0.12 * y
        return (ox + x * scale * persp,
                oy - z * scale * persp * np.cos(elev) - y * scale * persp * np.sin(elev))

    A, T = np.radians(azimuth), np.radians(tilt)
    hw, hl, zc = 0.95, 0.60, 0.85
    u = np.array([-np.cos(A), np.sin(A), 0.0])                       # across panel
    v = np.array([-np.sin(A) * np.cos(T), -np.cos(A) * np.cos(T), np.sin(T)])  # up the slope
    c = np.array([0.0, 0.0, zc])
    pos = lambda a, b: project(c + v * (a * hl) + u * (b * hw))
    tl, tr, br, bl = pos(1, -1), pos(1, 1), pos(-1, 1), pos(-1, -1)

    # Support posts under the lower edge
    for side in (-0.55, 0.55):
        top = c - v * hl + u * (side * hw)
        post = project(top), project([top[0], top[1], 0.0])
        s.append(f'<path d="M{post[0][0]:.1f} {post[0][1]:.1f}L{post[1][0]:.1f} {post[1][1]:.1f}" '
                 f'stroke="#555" stroke-width="11" stroke-linecap="round"/>')

    # Shade by facing and available light
    facing = -np.cos(A) * np.cos(T)
    light = float(np.clip(getattr(row, "poa", 300.0) / 350.0, 0.0, 1.0))
    shade = (0.62 + 0.38 * (0.5 + 0.5 * facing)) * (0.55 + 0.45 * light)
    fill = "#%02x%02x%02x" % tuple((np.array([42, 111, 181]) * shade).clip(0, 255).astype(int))
    pts = " ".join(f"{p[0]:.1f},{p[1]:.1f}" for p in (tl, tr, br, bl))
    s.append(f'<polygon points="{pts}" fill="{fill}" stroke="#dfe6ee" stroke-width="9" stroke-linejoin="round"/>')

    # Cell grid (bilinear interpolation inside the tilted quad)
    lerp = lambda a, b, f: (a[0] + (b[0] - a[0]) * f, a[1] + (b[1] - a[1]) * f)
    for k in range(1, 5):
        p1, p2 = lerp(tl, tr, k / 5), lerp(bl, br, k / 5)
        s.append(f'<path d="M{p1[0]:.1f} {p1[1]:.1f}L{p2[0]:.1f} {p2[1]:.1f}" stroke="#9fb8d9" stroke-width="3"/>')
    for k in range(1, 4):
        p1, p2 = lerp(tl, bl, k / 4), lerp(tr, br, k / 4)
        s.append(f'<path d="M{p1[0]:.1f} {p1[1]:.1f}L{p2[0]:.1f} {p2[1]:.1f}" stroke="#9fb8d9" stroke-width="3"/>')

    if rain:
        s += [f'<path d="M{(i*97)%800} {(i*53)%330+40}l-8 22" stroke="#d7efff" stroke-width="3"/>' for i in range(50)]

    # Compass: fixed North marker plus arrow showing the panel facing
    cx, cy, r = 712.0, 76.0, 44.0
    s.append(f'<circle cx="{cx}" cy="{cy}" r="{r}" fill="#fff" fill-opacity=".82" stroke="#14213d" stroke-width="2"/>')
    for ang in (90, 180, 270):
        ra = np.radians(ang)
        x1, y1 = cx + np.sin(ra) * (r - 7), cy - np.cos(ra) * (r - 7)
        x2, y2 = cx + np.sin(ra) * r, cy - np.cos(ra) * r
        s.append(f'<path d="M{x1:.1f} {y1:.1f}L{x2:.1f} {y2:.1f}" stroke="#14213d" stroke-width="3"/>')
    s.append(f'<text x="{cx}" y="{cy-r-5:.0f}" text-anchor="middle" font-family="sans-serif" '
             f'font-size="18" font-weight="bold" fill="#c0392b">N</text>')
    s.append(f'<g transform="rotate({azimuth:.1f} {cx} {cy})">'
             f'<path d="M{cx} {cy}V{cy-24:.0f}" stroke="#e76f51" stroke-width="5" stroke-linecap="round"/>'
             f'<path d="M{cx} {cy-37:.0f}l-8 15h16Z" fill="#e76f51"/></g>')
    label = f"Tilt {tilt:.0f}° · Facing {azimuth:.0f}° {_cardinal(azimuth)}"
    s.append(f'<rect x="{cx-84:.0f}" y="{cy+r+8:.0f}" width="168" height="24" rx="12" '
             f'fill="#fff" fill-opacity=".82"/>'
             f'<text x="{cx}" y="{cy+r+24:.0f}" text-anchor="middle" font-family="sans-serif" '
             f'font-size="13" font-weight="bold" fill="#14213d">{label}</text>')

    s.append(f'<rect x="12" y="12" width="250" height="62" rx="14" fill="#fff"/>'
             f'<g font-family="sans-serif" fill="#14213d"><text x="28" y="42" font-size="26" font-weight="bold">{t:%H:%M}</text>'
             f'<text x="28" y="63" font-size="15">{t:%d %b %Y}</text>'
             f'<text x="130" y="52" font-size="24" font-weight="bold">{row.pmp:.2f} W</text></g></svg>')
    return "".join(s)
