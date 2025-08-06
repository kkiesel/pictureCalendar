# Picture Calendar

![Example Calendar](docs/calendar_for_person_a.png)

I like to give my relatives and friends a custom-made calendar at the end of the year.
It's kind of tradition now, so they all get individual calendars, with pictures from our activities past year, and each
year they get a new calendar.

I'm from Germany, so part of the logic is in German, and there are some German specific logics implemented,
e.g. German regional holidays, school terms, etc.

## Requirements
* LaTex
* convert (ImageMagick)
* identify (ImageMagick)

## How to
1. Create a folder for the year you'd like to create calendars for. Usually at end of 2029, I create the folder 2030 (for the upcoming year).
2. Pictures
   * The pictures should be in the DIN A format, landscape
   * For optimal results, the pictures should have a low contrast. A white moon on a black background isn't exactly what you normally want.
   * I search for beautiful pictures showing the loved ones of the person I create a calendar for.
   * Copy all the pictures in the "<year>/pics/" folder
   * Add the pictures' file names to the "<year>/pics/pics.ini" file, and give them easy to remember names. Usually the default brightness is good, but you can change this from picture to picture.
3. Create for each calendar you want to generate an ini file like in the example folder. In most cases, you can just copy the ini files from last year, and replace the pictures with the names you provided in the pic/pics.ini file.
4. Run ```python main.py 2019/calender_for_person_a.ini```