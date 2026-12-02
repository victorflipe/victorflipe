import os
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

os.environ.setdefault("GIFOS_GENERAL_COLOR_SCHEME", "everblush")

PROFILE_PATH = Path(__file__).with_name("profile.toml")

if sys.version_info >= (3, 11):
    import tomllib
else:  # pragma: no cover - tomli já é dependência do gifos
    import tomli as tomllib


def load_profile() -> dict:
    with PROFILE_PATH.open("rb") as f:
        return tomllib.load(f)


PROFILE = load_profile()
# O gifos lê o usuário na importação, então precisa estar no ambiente antes dela.
os.environ.setdefault("GIFOS_GENERAL_USER_NAME", PROFILE["person"]["username"])

import gifos


TEXT_WIDTH = 47  # largura máxima (colunas) do texto ao lado da imagem
TZ = timezone(timedelta(hours=-3))
README_PATH = Path("README.md")
MARKER_START = "<!-- GIFOS:START -->"
MARKER_END = "<!-- GIFOS:END -->"
SIDE_IMAGE_ROW = 4
SIDE_IMAGE_COL = 3
SIDE_IMAGE_SCALE = 0.15
SIDE_TEXT_COL = 32
TECH_IMAGE_ROW = 7


def update_readme(time_now: str) -> None:
    gif_block = f"""{MARKER_START}
<div align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="./output.gif">
    <source media="(prefers-color-scheme: light)" srcset="./output.gif">
    <img alt="GIFOS" src="output.gif">
  </picture>
  <br>
  <sub><i>Gerado com <a href="https://github.com/x0rzavi/github-readme-terminal">github-readme-terminal</a> em {time_now}</i></sub>
</div>
{MARKER_END}"""

    content = README_PATH.read_text(encoding="utf-8") if README_PATH.exists() else ""
    if MARKER_START in content and MARKER_END in content:
        before, rest = content.split(MARKER_START, 1)
        _, after = rest.split(MARKER_END, 1)
        README_PATH.write_text(before + gif_block + after, encoding="utf-8")
    else:
        README_PATH.write_text(gif_block + "\n\n" + content, encoding="utf-8")
    print("INFO: README.md atualizado")


def ensure_gif(fps: str = "13") -> None:
    gif_path = Path("output.gif")
    if gif_path.exists() and gif_path.stat().st_size > 0:
        return

    frames = Path("frames")
    if not frames.exists() or not any(frames.glob("frame_*.png")):
        raise SystemExit("ERROR: nenhum frame gerado para montar o GIF")

    import subprocess

    subprocess.run(
        [
            "ffmpeg",
            "-hide_banner",
            "-loglevel",
            "error",
            "-y",
            "-r",
            fps,
            "-i",
            str(frames / "frame_%d.png"),
            "-filter_complex",
            "[0:v] split [a][b];[a] palettegen [p];[b][p] paletteuse",
            "output.gif",
        ],
        check=True,
    )
    print("INFO: output.gif gerado via ffmpeg (fallback Windows)")


def c(code: str, text: str) -> str:
    """Envolve o texto em uma sequência de cor ANSI."""
    return f"\x1b[{code}m{text}\x1b[0m"


def wrap_items(items: list[str], width: int = TEXT_WIDTH) -> list[str]:
    """Junta itens com vírgula, quebrando linhas sem partir nenhum item ao meio."""
    lines: list[str] = []
    current = ""
    for i, item in enumerate(items):
        piece = item + ("," if i < len(items) - 1 else "")
        if current and len(current) + 1 + len(piece) > width:
            lines.append(current)
            current = piece
        else:
            current = f"{current} {piece}".strip()
    if current:
        lines.append(current)
    return lines


def build_details(profile: dict) -> str:
    person, contact = profile["person"], profile["contact"]
    lines = [
        c("97", person["greeting"]),
        c("30;101", f"{person['username']}@GitHub"),
        "--------------",
    ]
    lines += [f"{c('96', f'{k}:'.ljust(8))}{c('93', v)}" for k, v in person["info"].items()]
    lines += ["", c("30;101", "Contact:"), "--------------"]
    width = max(len(k) for k in contact) + 2
    lines += [f"{c('96', f'{k}:'.ljust(width))}{c('93', v)}" for k, v in contact.items()]
    return "\n" + "\n".join(f"    {line}" for line in lines) + "\n    "


def build_experience_pages(profile: dict) -> list[str]:
    exp = profile.get("experience", {})
    items = exp.get("items", [])
    per_screen = max(1, int(exp.get("per_screen", 3)))
    pages = []
    for start in range(0, len(items), per_screen):
        lines: list[str] = []
        for item in items[start : start + per_screen]:
            lines += [
                c("96", f"{item['company']} - {item['role']}"),
                c("93", item["period"]),
            ]
            lines += [c("97", f"- {h}") for h in item.get("highlights", [])]
            lines.append("")
        pages.append("\n" + "\n".join(f"    {line}" for line in lines))
    return pages


def build_technologies(profile: dict) -> str:
    lines: list[str] = []
    for group in profile["technologies"]["groups"]:
        lines += [c("96", f"{group['title']}:"), "--------------"]
        lines += [c("93", line) for line in wrap_items(group["items"])]
        lines.append("")
    return "\n" + "\n".join(f"    {line}" for line in lines)


def run_command(t, command: str) -> None:
    """Limpa a tela e 'digita' um comando no prompt."""
    t.clear_frame()
    t.gen_prompt(1)
    t.toggle_show_cursor(True)
    t.gen_typing_text(c("92", command), 1, contin=True)
    t.toggle_show_cursor(False)


def finish_screen(t, hold: int) -> None:
    """Volta ao prompt e segura a tela por 'hold' frames."""
    t.gen_prompt(t.curr_row)
    t.toggle_show_cursor(True)
    t.gen_text("", t.curr_row, count=hold, contin=True)


def type_clear(t) -> None:
    t.gen_typing_text(c("92", "clear"), t.curr_row, contin=True)
    t.toggle_show_cursor(False)
    t.gen_text("", t.curr_row, count=8, contin=True)


def main() -> None:
    profile = PROFILE
    username = profile["person"]["username"]
    t = gifos.Terminal(750, 500, 15, 15)
    t.set_fps(13)
    year_now = datetime.now(TZ).strftime("%Y")
    time_now = datetime.now(TZ).strftime("%a %b %d %I:%M:%S %p %Z %Y")

    # Boot
    t.toggle_show_cursor(False)
    t.gen_text("GIF_OS Modular BIOS v1.0.11", 1)
    t.gen_text(f"Copyright (C) {year_now}, {c('31', profile['person']['company'])}", 2)
    t.gen_text(c("94", "GitHub Profile ReadMe Terminal, Rev 1011"), 4)
    t.gen_text("Krypton(tm) GIFCPU - 250Hz", 6)
    t.gen_text("Memory Test: 64KB OK", 7, count=8)

    # Login
    t.clear_frame()
    t.gen_text(c("93", "GIF OS v1.0.11 (tty1)"), 1, count=4)
    t.gen_text("login: ", 3, count=3)
    t.toggle_show_cursor(True)
    t.gen_typing_text(username, 3, contin=True)
    t.gen_text("", 4, count=3)
    t.toggle_show_cursor(False)
    t.gen_text("password: ", 4, count=3)
    t.toggle_show_cursor(True)
    t.gen_typing_text("*********", 4, contin=True)
    t.toggle_show_cursor(False)
    t.gen_text(f"Last login: {time_now} on tty1", 6)

    # whoami
    run_command(t, "whoiam")
    t.gen_text(build_details(profile), 2, SIDE_TEXT_COL, count=5, contin=True)
    prompt_row = t.curr_row
    t.paste_image(
        "images/avatar.png",
        SIDE_IMAGE_ROW,
        SIDE_IMAGE_COL,
        size_multiplier=SIDE_IMAGE_SCALE,
    )
    t.gen_prompt(prompt_row)
    t.toggle_show_cursor(True)
    t.gen_text("", t.curr_row, count=80, contin=True)
    type_clear(t)

    # Experiência (omitida se não houver itens em profile.toml)
    for page in build_experience_pages(profile):
        run_command(t, profile["experience"].get("command", "cat experience.txt"))
        t.gen_text(page, 2, count=5, contin=True)
        finish_screen(t, hold=80)
        type_clear(t)

    # Tecnologias
    run_command(t, profile["technologies"]["command"])
    t.gen_text(build_technologies(profile), 2, SIDE_TEXT_COL, count=5, contin=True)
    prompt_row = t.curr_row
    t.paste_image(
        "images/technology.png",
        TECH_IMAGE_ROW,
        SIDE_IMAGE_COL,
        size_multiplier=SIDE_IMAGE_SCALE,
    )
    t.gen_prompt(prompt_row)
    t.toggle_show_cursor(True)
    t.gen_text("", t.curr_row, count=130, contin=True)
    t.gen_typing_text(c("92", profile["outro"]["message"]), t.curr_row, contin=True)

    # Logout
    t.toggle_show_cursor(False)
    t.gen_prompt(t.curr_row)
    t.toggle_show_cursor(True)
    t.gen_typing_text(c("92", "logout"), t.curr_row, contin=True)
    t.toggle_show_cursor(False)
    t.gen_text("", t.curr_row, count=8, contin=True)

    t.gen_gif()
    ensure_gif("13")
    update_readme(time_now)


if __name__ == "__main__":
    main()
