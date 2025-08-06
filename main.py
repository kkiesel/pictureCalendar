import argparse
import configparser
import logging
import re
import math
from pathlib import Path
from string import Template
import subprocess
from typing import List, Tuple
import requests
import datetime

argparser = argparse.ArgumentParser()
argparser.add_argument('config_file_name')
args = argparser.parse_args()


def get_public_holidays(year: str, state: str) -> List[Tuple[str, str]]:
    holiday_abbr = {
        "heilige drei könige": r"H.\,drei\,Könige",
        "christi himmelfahrt": r"C.\,Himmelfahrt",
        "tag der deutschen einheit": r"Tag\,der\,d.\,Einheit"
    }
    response = requests.get(f'https://feiertage-api.de/api/?jahr={year}&nur_land={state}')
    assert response.status_code == 200
    holiday_list = [(info['datum'], name) for name, info in response.json().items() if name not in {"Augsburger Friedensfest"}]
    holiday_list = [(d, holiday_abbr.get(n.lower(), n)) for d, n in holiday_list]
    holiday_list = [(d, n.replace(" ", r"\,")) for d, n in holiday_list]
    return holiday_list


def daterange(date1: datetime.date, date2: datetime.date) -> List[datetime.date]:
    for n in range(int((date2 - date1).days)+1):
        yield date1 + datetime.timedelta(n)


def get_school_holidays(year: str, state: str) -> List[datetime.date]:
    try:
        response = requests.get(f'https://ferien-api.de/api/v1/holidays/{state.upper()}')
    except requests.exceptions.ConnectionError:
        print("ERROR: Could not fetch school holidays")
        return []
    assert response.status_code == 200
    out = []
    for holiday in response.json():
        start = datetime.date.fromisoformat(holiday['start'][:10])
        end = datetime.date.fromisoformat(holiday['end'][:10])
        if start.year != int(year) and end.year != int(year):
            continue
        out.extend(daterange(start, end))
        out.append(end)
    out = sorted(list(set(out)))
    out = [o for o in out if o.year == int(year)]
    return out


def modify_pic(file_name: Path, settings_list: List[Tuple[str, str]]) -> Path:
    settings = dict(settings_list)
    settings_str = f'_b{settings["brightness"]}_c{settings["contrast"].replace("-", "")}'
    out_file_name = file_name.with_stem(f'{file_name.stem}_{settings_str}')
    if not out_file_name.is_file():
        subprocess.run(['convert', '-brightness-contrast', '{brightness}x{contrast}'.format(**settings), file_name, out_file_name])

    # try to check aspect ratio
    try:
        pixel = subprocess.check_output(['identify', file_name]).decode('utf-8').split()[2]
        pixel_x, pixel_y = re.match(r"(\d+)x(\d+)", pixel).groups()
        aspect_ratio = int(pixel_x) / int(pixel_y) if int(pixel_x) > int(pixel_y) else int(pixel_y) / int(pixel_x)
        a_series_aspect_ratio = math.sqrt(2)
        if abs(aspect_ratio - a_series_aspect_ratio) > 0.01:
            print(f"{file_name}'s aspect ratio of {aspect_ratio:.2f} too far off. Expected: {a_series_aspect_ratio:.2f}")
    except BaseException as e:
        print(f"Could not determine aspect ration for {file_name}: {e}")

    return out_file_name


def get_absolute_picture_file_names(year: str, pic_setting_names: List[str]) -> List[Path]:
    config = configparser.ConfigParser()
    cfg_file_name = Path(__file__).resolve().parent / str(year) / 'pics' / 'pics.ini'
    if not cfg_file_name.is_file():
        logging.error(f'{cfg_file_name} not a valid file, recreating dummy')
        picture_config_string = (
            "[DEFAULT]\n"
            "brightness: 40\n"
            "contrast: -40\n\n"
        )
        for pp in cfg_file_name.parent.glob("*"):
            picture_config_string += f"[{pp.stem}]\nfile_name: {pp.name}\n\n"
        with cfg_file_name.open("w") as f:
            f.write(picture_config_string)

    config.read(cfg_file_name)
    out = []
    for pic_setting in pic_setting_names:
        if config.has_section(pic_setting):
            base_file_name = cfg_file_name.parent / config.get(pic_setting, 'file_name')
            settings = config.items(pic_setting)
        else:
            base_file_name = cfg_file_name.parent / pic_setting
            settings = config.items("DEFAULT")
        if not base_file_name.is_file():
            logging.error(f'Could not find {base_file_name}')
        file_name = modify_pic(base_file_name, settings)
        out.append(file_name)
    return out


def get_latex_birthdays(birthday_list: List[Tuple[str, str]]) -> str:
    lines = []
    for (daymonth, entry) in birthday_list:
        m = re.match(r'^(\d+)\.(\d+)$', daymonth)
        if not m:
            logging.error(f'"{daymonth}" in birthday settings must be in the format "13.6"')
        day, month = m.groups()
        if int(day) > 31 or int(month) > 12:
            logging.error(f'"{daymonth}" must be a valid date. Are you sure {day} is the day and {month} the month?')
        lines.append(f"\\birthday{{\\year-{month:0>2}-{day:0>2}}}{{{entry}}}")
    return '\n'.join(lines)


def get_latex_holiday_names(public_holidays: List[Tuple]) -> str:
    return '\n'.join([f"\\termin{{{isodate}}}{{{entry}}}" for isodate, entry in public_holidays])


def get_latex_free_days(public_holidays: List[Tuple[str, str]], school_holidays: List[datetime.date]) -> str:
    template = r'\ifdate{equals=%s}{\tikzset{every day/.style={fill=white, nearly opaque}}}{}'
    lines = []
    for (isodate, _) in public_holidays:
        lines.append(template % isodate[5:])
    for date in school_holidays:
        lines.append(template % date.isoformat()[5:])
    return '\n'.join(lines)


def get_picture_tex(year: str, pics: List[str]) -> str:
    # Note that there is no space in the resulting tex between commands, as to avoid whitespaces and therfore
    # white spaces :)
    picture_paths = get_absolute_picture_file_names(year, pics)
    if not picture_paths:
        return ""
    elif len(picture_paths) == 1:
        return fr"\includegraphics[height=\paperheight,width=\paperwidth]{{{picture_paths[0]}}}"
    elif len(picture_paths) == 2:
        return (
            fr"\includegraphics[height=\paperheight,width=.5\paperwidth]{{{picture_paths[0]}}}"
            fr"\includegraphics[height=\paperheight,width=.5\paperwidth]{{{picture_paths[1]}}}"
        )
    elif len(picture_paths) == 3:
        # Assume one upright picture first, followed by two vertical pictures
        return fr"""
                \begin{{minipage}}{{0.5\paperwidth}}
                    \includegraphics[width=\textwidth]{{{picture_paths[0]}}}
                \end{{minipage}}\begin{{minipage}}{{0.5\paperwidth}}
                    \includegraphics[width=\textwidth]{{{picture_paths[1]}}}
                    \includegraphics[width=\textwidth]{{{picture_paths[2]}}}
                \end{{minipage}}
                """
    elif len(picture_paths) == 4:
        return (
            fr"\includegraphics[height=.5\paperheight,width=.5\paperwidth]{{{picture_paths[0]}}}"  # no whitespace
            fr"\includegraphics[height=.5\paperheight,width=.5\paperwidth]{{{picture_paths[1]}}}"
            "\n"
            fr"\includegraphics[height=.5\paperheight,width=.5\paperwidth]{{{picture_paths[2]}}}"  # no whitespace
            fr"\includegraphics[height=.5\paperheight,width=.5\paperwidth]{{{picture_paths[3]}}}"
        )
    else:
        raise NotImplementedError(f"Did not implement specifications for {len(picture_paths)} pictures")


def create_calendar(name: str, year: str, state: str, mark_holidays: bool, pics: List[str], birthdays: List[Tuple[str, str]], footer: str) -> None:
    # create dicts
    main_path = Path(__file__).parent
    tex_path = main_path / year / 'tex'
    tex_path.mkdir(exist_ok=True)

    school_holidays = get_school_holidays(year, state) if mark_holidays else []
    public_holidays = get_public_holidays(year, state)

    # create latex file
    with open('calendar_template.tex') as f:
        template = Template(f.read())
    termine = get_latex_holiday_names(public_holidays) + '\n' + get_latex_birthdays(birthdays)
    tex = template.substitute(
        year=year,
        ferien=get_latex_free_days(public_holidays, school_holidays),
        termine=termine,
        pictures=get_picture_tex(year, pics),
        footer=footer,
    )
    latex_file_name = tex_path / f"{name}.tex"
    with open(latex_file_name, 'w') as f:
        f.write(tex)

    # compile and delete unnecessary files
    subprocess.run(['rubber', '-d', '--into',  tex_path, latex_file_name])
    latex_file_name.unlink(missing_ok=True)
    latex_file_name.with_suffix(".aux").unlink(missing_ok=True)
    latex_file_name.with_suffix(".log").unlink(missing_ok=True)
    latex_file_name.with_suffix(".rubbercache").unlink(missing_ok=True)


def main():
    config = configparser.ConfigParser()
    config.read(args.config_file_name)
    name = Path(args.config_file_name).stem
    print(f"Try to create calendar {name}")
    state = config.get('Einstellungen', 'Bundesland')
    mark_holidays = config.getboolean('Einstellungen', 'Ferien')
    footer = config.get('Einstellungen', 'Fusszeile')
    footer = footer or ""  # set default value
    pics = config.get('Einstellungen', 'Bilder')
    pics = [x.strip() for x in pics.split(',')]
    birthdays = config.items('Geburtstage')

    # Guess year from path name
    possible_years = re.findall(r'(\d{4})', args.config_file_name)
    if len(possible_years):
        year = possible_years[-1]
    else:
        logging.warning('Could not extract year from file path')
        year = "1970"
    create_calendar(name, year, state, mark_holidays, pics, birthdays, footer)
    print(f"⇒ Created calendar {name}")


if __name__ == '__main__':
    main()
