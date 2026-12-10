#!/usr/bin/env python3
import colorsys
import json
import os
import re
import shutil
import sys
from pathlib import Path

HOME = Path.home()
PALETTES = HOME / ".cache/iris/wallpaper-palettes"
SOURCE = HOME / "Downloads/Wallpapers V2"
THEMES = HOME / ".config/vyeos/themes"
WALLPAPERS = HOME / "Pictures/Wallpapers"

EXTENSIONS = (".png", ".jpg", ".jpeg", ".webp")

NAMES = {
    "1378545": "Indigo Reverie",
    "cute-anime-background-Anime-Wallpapers-evergarden-ghibli-field": "Evergarden Field",
    "cute-anime-background-Anime-Wallpapers-evergarden-konosuba-kamisama-ghibli": "Forest Aurora",
    "cute-anime-background-Anime-Wallpapers-ghibli-ponyo-scenery": "Ponyo Seascape",
    "Gemini_Generated_Image_9szn899szn899szn": "Gemini Earthlight",
    "Gemini_Generated_Image_kovs73kovs73kovs": "Gemini Blue Hour",
    "wallhaven-7jm33o_1920x1080": "Wallhaven Blush",
    "wallhaven-85mk1k_1920x1080": "Wallhaven Verdant",
    "wallhaven-d825k3_1920x1080": "Wallhaven Meadow",
    "wallhaven-n6w396_1920x1080": "Wallhaven Citrine",
    "wallhaven-pomr6m_1920x1080": "Wallhaven Lime",
    "wallhaven-qr5mdl_1920x1080": "Wallhaven Terracotta",
    "wallhaven-qrgdzq_1920x1080": "Wallhaven Lagoon",
    "wallhaven-v9gkgm_1920x1080": "Wallhaven Azure",
    "wallhaven-w5w866_1920x1080": "Wallhaven Forest",
    "wallhaven-xe85j3_1920x1080": "Wallhaven Ember",
    "wallhaven-yqkl97_1920x1080": "Wallhaven Orchid",
    "wallpaper-cat-cute-Anime-Wallpapers-flcl-tokyo-hyouka-scenery": "Tokyo Hyouka",
    "wp16237692-pastel-sky-desktop-wallpapers": "Pastel Horizon",
}

FALLBACKS = {
    "red": "#e67e80",
    "orange": "#e69875",
    "yellow": "#dbbc7f",
    "green": "#a7c080",
    "aqua": "#83c092",
    "blue": "#7fbbb3",
    "purple": "#d699b6",
}


def rgb(color):
    value = color.lstrip("#")
    if not re.fullmatch(r"[0-9a-fA-F]{6}", value):
        raise ValueError(f"Invalid color: {color}")
    return tuple(int(value[i:i+2], 16) / 255 for i in (0, 2, 4))


def hx(values):
    return "#{:02x}{:02x}{:02x}".format(
        *(max(0, min(255, round(v * 255))) for v in values)
    )


def mix(a, b, amount):
    return hx(tuple(x + (y-x)*amount for x, y in zip(rgb(a), rgb(b))))


def hue(color):
    h, lightness, saturation = colorsys.rgb_to_hls(*rgb(color))
    return h * 360, saturation


def distance(a, b):
    d = abs(a-b)
    return min(d, 360-d)


def choose(target, candidates, fallback, used):
    options = []
    for color in candidates:
        h, saturation = hue(color)
        if saturation < 0.18 or color.lower() in used:
            continue
        options.append((distance(h, target), -saturation, color))
    options.sort()
    if options and options[0][0] <= 48:
        used.add(options[0][2].lower())
        return options[0][2]
    return fallback


def folder_color(accent):
    h, saturation = hue(accent)
    if saturation < 0.2:
        return "bluegrey"
    for limit, name in [
        (15, "red"), (40, "orange"), (70, "yellow"),
        (165, "green"), (195, "teal"), (255, "blue"),
        (285, "violet"), (330, "magenta"), (345, "pink")
    ]:
        if h < limit:
            return name
    return "red"


def convert(data, stem):
    dark = bool(data.get("dark", True))
    bg, surface = data["bg"], data["surface"]
    fg, dim, accent = data["fg"], data["dim"], data["accent"]

    candidates = [
        v for k, v in data.items()
        if k not in ("bg", "surface", "fg", "dim")
        and isinstance(v, str)
        and re.fullmatch(r"#[0-9a-fA-F]{6}", v)
    ]

    used = set()
    semantic = {}
    for key, target in [
        ("red", 0), ("orange", 25), ("yellow", 50),
        ("green", 120), ("aqua", 165), ("blue", 210),
        ("purple", 275)
    ]:
        semantic[key] = choose(target, candidates, FALLBACKS[key], used)

    colors = {
        "bg_dim": mix(bg, "#000000" if dark else "#ffffff",
                      0.25 if dark else 0.06),
        "bg0": bg,
        "bg1": surface,
        "bg2": mix(surface, dim, 0.35),
        "bg3": mix(surface, dim, 0.70),
        "bg4": dim,
        "primary_container": mix(bg, accent, 0.22),
        "secondary_container": mix(bg, semantic["yellow"], 0.22),
        "foreground": fg,
        "muted": mix(fg, bg, 0.35),
        "muted_dark": mix(fg, bg, 0.55),
        **semantic,
        "primary": accent,
    }

    slug = "iris-" + re.sub(r"[^a-z0-9]+", "-", stem.lower()).strip("-")

    return {
        "name": NAMES.get(stem, stem.replace("-", " ").title()),
        "slug": slug,
        "appearance": "dark" if dark else "light",
        "colors": colors,
        "applications": {
            "neovim": "everforest",
            "alacritty": "wallpaper",
            "folder_color": folder_color(accent),
        },
        "generated": True,
    }


def main():
    install = "--install" in sys.argv[1:]

    if not PALETTES.is_dir() or not SOURCE.is_dir() or not THEMES.is_dir():
        sys.exit("ERROR: A required source or existing theme directory is missing.")

    jobs = []
    errors = []

    for directory in sorted(p for p in PALETTES.iterdir() if p.is_dir()):
        stem = directory.name
        palette_file = directory / "colors.json"

        if not palette_file.is_file():
            errors.append(f"{stem}: missing colors.json")
            continue

        wallpaper = next(
            (SOURCE / (stem + ext) for ext in EXTENSIONS
             if (SOURCE / (stem + ext)).is_file()),
            None
        )
        if wallpaper is None:
            errors.append(f"{stem}: matching wallpaper missing")
            continue

        try:
            data = json.loads(palette_file.read_text())
            for key in ("bg", "surface", "fg", "dim", "accent"):
                rgb(data[key])
            jobs.append((convert(data, stem), wallpaper))
        except Exception as error:
            errors.append(f"{stem}: {error}")

    if errors:
        print("Nothing installed. Problems found:")
        print("\n".join(errors))
        sys.exit(1)

    if not jobs:
        sys.exit("No palettes found.")

    slugs = [theme["slug"] for theme, _ in jobs]
    if len(slugs) != len(set(slugs)):
        sys.exit("Duplicate generated slugs. Nothing installed.")

    collisions = []
    for theme, _ in jobs:
        slug = theme["slug"]
        if (THEMES / f"{slug}.json").exists():
            collisions.append(f"{slug}.json")
        if (WALLPAPERS / slug).exists():
            collisions.append(f"wallpaper folder {slug}")

    if collisions:
        sys.exit("Existing paths would be overwritten:\n" + "\n".join(collisions))

    print(f"Found {len(jobs)} matching palettes and wallpapers.\n")
    for theme, _ in jobs:
        print(f'{theme["name"]:<25} {theme["slug"]:<60} {theme["colors"]["primary"]}')

    if not install:
        print("\nDRY RUN ONLY — no files changed.")
        print("Run with --install after reviewing this list.")
        return

    created = []
    try:
        for theme, wallpaper in jobs:
            slug = theme["slug"]
            folder = WALLPAPERS / slug
            theme_file = THEMES / f"{slug}.json"

            folder.mkdir(parents=True)
            created.append((theme_file, folder))
            temp_file = theme_file.with_suffix(".json.tmp")

            try:
                try:
                    os.link(wallpaper, folder / wallpaper.name)
                except OSError:
                    shutil.copy2(wallpaper, folder / wallpaper.name)

                temp_file.write_text(json.dumps(theme, indent=2) + "\n")
                temp_file.replace(theme_file)
            finally:
                temp_file.unlink(missing_ok=True)

    except Exception as error:
        print(f"Installation failed: {error}")
        for theme_file, folder in reversed(created):
            theme_file.unlink(missing_ok=True)
            shutil.rmtree(folder, ignore_errors=True)
        sys.exit(1)

    print(f"\nSuccessfully installed {len(created)} Iris themes.")
    print("Your current theme and theme state were not changed.")


if __name__ == "__main__":
    main()
