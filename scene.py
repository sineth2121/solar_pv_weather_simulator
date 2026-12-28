"""Semi-cartoon SVG of the panel, sky and sun for one minute."""
import numpy as np

def scene(row, t):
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
    s.append('<path d="M330 290v100M520 290v100" stroke="#555" stroke-width="12"/>'
             '<path d="M290 200H560L610 330H240Z" fill="#1d4e89" stroke="#dfe6ee" stroke-width="9"/>')
    for k in range(1, 5):
        s.append(f'<path d="M{290+54*k} 200L{240+74*k} 330" stroke="#9fb8d9" stroke-width="3"/>')
    for k in range(1, 4):
        s.append(f'<path d="M{290-12.5*k} {200+32.5*k}H{560+12.5*k}" stroke="#9fb8d9" stroke-width="3"/>')
    if rain:
        s += [f'<path d="M{(i*97)%800} {(i*53)%330+40}l-8 22" stroke="#d7efff" stroke-width="3"/>' for i in range(50)]
    s.append(f'<rect x="12" y="12" width="250" height="62" rx="14" fill="#fff"/>'
             f'<g font-family="sans-serif" fill="#14213d"><text x="28" y="42" font-size="26" font-weight="bold">{t:%H:%M}</text>'
             f'<text x="28" y="63" font-size="15">{t:%d %b %Y}</text>'
             f'<text x="130" y="52" font-size="24" font-weight="bold">{row.pmp:.2f} W</text></g></svg>')
    return "".join(s)
