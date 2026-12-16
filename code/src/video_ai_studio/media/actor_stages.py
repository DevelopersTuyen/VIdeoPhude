"""Trusted SVG scenery for the application's 2D actors."""

from pathlib import Path

ASSETS = Path(__file__).resolve().parents[1] / "assets"


def actor_scenery(stage):
    if stage == "classroom":
        return """<rect width="720" height="1280" fill="#e2eff7"/>
<rect y="790" width="720" height="490" fill="#d8b68a"/>
<path d="M0 790H720M0 950H720M0 1110H720M180 790V1280M540 790V1280" stroke="#b88b61" stroke-width="3"/>
<rect x="65" y="285" width="590" height="420" rx="18" fill="#aa8058"/>
<rect x="82" y="302" width="556" height="380" rx="7" fill="#28514d"/>
<path d="M145 380H555M145 430H390M145 480H480" stroke="#edf4de" stroke-width="7" stroke-linecap="round"/>
<circle cx="180" cy="565" r="40" fill="none" stroke="#e9d388" stroke-width="6"/>
<path d="M310 605L350 525L390 605ZM465 535H545V610H465Z" fill="none" stroke="#e9d388" stroke-width="6"/>
<rect x="520" y="666" width="65" height="12" rx="4" fill="#fff8e2"/>
<rect x="32" y="213" width="18" height="550" fill="#c1d5e2"/>
<rect x="670" y="213" width="18" height="550" fill="#c1d5e2"/>"""
    if stage == "space":
        stars = "".join(
            f'<circle cx="{40 + (i * 101) % 660}" cy="{225 + (i * 97) % 480}" r="{2 + i % 3}" fill="#fff5c1"/>'
            for i in range(26)
        )
        return (
            """<rect width="720" height="1280" fill="#171b45"/>
<circle cx="540" cy="420" r="95" fill="#8686c5"/>
<ellipse cx="540" cy="420" rx="150" ry="25" fill="none" stroke="#d5b2f4" stroke-width="12" transform="rotate(-22 540 420)"/>
<path d="M0 815Q360 700 720 815V1280H0" fill="#a3a3be"/>
<ellipse cx="120" cy="1070" rx="95" ry="25" fill="#7f819f"/>
<ellipse cx="580" cy="1140" rx="90" ry="23" fill="#7f819f"/>
<ellipse cx="360" cy="810" rx="58" ry="14" fill="#7f819f"/>"""
            + stars
        )
    return (ASSETS / "actor-stage-garden.svg").read_text(encoding="utf8")
