# MAPLE creator: Mahesh Vaijainthymala Krishnamoorthy (Mahesh Vaikri)
"""Inline theme shared by standalone reports without an asset server."""

# Inline the Studio brand symbol so exported snapshots need no asset server.
LOGO = (
    '<svg class="mark" viewBox="28 38 764 210" role="img" aria-label="MAPLE">\n'
    '<g transform="translate(133 132) scale(0.94)">\n'
    '  <g fill="none" stroke="#ef351b" stroke-width="29" stroke-linejoin="round" '
    'stroke-linecap="round">\n'
    '    <path transform="rotate(0)" d="M0 0V-50L43.30127 -75L86.60254 -50V-3"/>\n'
    '    <path transform="rotate(120)" d="M0 0V-50L43.30127 -75L86.60254 '
    '-50V-3"/>\n'
    '    <path transform="rotate(240)" d="M0 0V-50L43.30127 -75L86.60254 '
    '-50V-3"/>\n'
    "  </g>\n"
    "</g>\n"
    '<g transform="translate(272 183) scale(1)">\n'
    '  <g fill="#fafaf8">\n'
    '    <g transform="translate(0 0) scale(0.17803030303030304)">\n'
    '      <path transform="scale(1 -1) translate(-49 0)" d="M49 0L49 302Q49 370 '
    "79.5 420.5Q110 471 165 499.5Q220 528 296 528Q334 528 366.5 520Q399 512 425.5 "
    "498.5Q452 485 471 468L473 468Q493 485 518.5 498.5Q544 512 577 520Q610 528 "
    "648 528Q725 528 780.5 499.5Q836 471 866.5 420.5Q897 370 897 302L897 0L719 "
    "0L719 293Q719 314 709 331.5Q699 349 681.5 360Q664 371 640 371Q616 371 598.5 "
    "360Q581 349 571 331.5Q561 314 561 293L561 0L384 0L384 293Q384 314 374 "
    "331.5Q364 349 346 360Q328 371 304 371Q281 371 263 360Q245 349 235 331.5Q225 "
    '314 225 293L225 0Z"/>\n'
    "    </g>\n"
    '    <g transform="translate(158.96969696969697 0) '
    'scale(0.17803030303030304)">\n'
    '      <path transform="scale(1 -1) translate(-32 0)" d="M262 -13Q195 -13 143 '
    "21Q91 55 61.5 114Q32 173 32 250Q32 330 68 393Q104 456 168 492Q232 528 319 "
    "528Q404 528 466 493Q528 458 562 396.5Q596 335 596 256L596 0L426 0L426 79L422 "
    "79Q408 52 386 31Q364 10 333.5 -1.5Q303 -13 262 -13ZM315 142Q346 142 368.5 "
    "156.5Q391 171 403.5 197.5Q416 224 416 257Q416 290 403.5 315Q391 340 368.5 "
    "355Q346 370 315 370Q285 370 262 355Q239 340 226.5 315Q214 290 214 257Q214 "
    '224 226.5 197.5Q239 171 262 156.5Q285 142 315 142Z"/>\n'
    "    </g>\n"
    '    <g transform="translate(269.3787878787879 0) '
    'scale(0.17803030303030304)">\n'
    '      <path transform="scale(1 -1) translate(-46 0)" d="M328 529Q393 529 445 '
    "508.5Q497 488 534 450.5Q571 413 590.5 362.5Q610 312 610 250Q610 172 578.5 "
    "113Q547 54 491 21Q435 -12 364 -12Q336 -12 310.5 -5Q285 2 264 15Q243 28 228 "
    "47L223 47L223 -214L46 -214L46 249Q46 334 81 396.5Q116 459 180 494Q244 529 "
    "328 529ZM328 374Q299 374 275.5 359Q252 344 239.5 318.5Q227 293 227 259Q227 "
    "227 239.5 201.5Q252 176 275.5 161Q299 146 328 146Q359 146 382 161Q405 176 "
    "417.5 201.5Q430 227 430 259Q430 293 417.5 318.5Q405 344 382 359Q359 374 328 "
    '374Z"/>\n'
    "    </g>\n"
    '    <g transform="translate(378.7878787878788 0) '
    'scale(0.17803030303030304)">\n'
    '      <path transform="scale(1 -1) translate(-49 0)" d="M49 0L49 730L225 '
    '730L225 0Z"/>\n'
    "    </g>\n"
    '    <g transform="translate(418.1212121212121 0) '
    'scale(0.17803030303030304)">\n'
    '      <path transform="scale(1 -1) translate(-32 0)" d="M330 0Q243 0 176 '
    "31Q109 62 70.5 119.5Q32 177 32 257Q32 346 69.5 406Q107 466 168 497Q229 528 "
    "299 528Q374 528 429.5 496.5Q485 465 516.5 408.5Q548 352 548 276Q548 260 546 "
    "238.5Q544 217 541 202L215 202Q221 181 234 167Q247 153 269 146.5Q291 140 318 "
    "140L492 140L492 0ZM209 304L381 304Q381 318 377.5 330.5Q374 343 366.5 "
    "353.5Q359 364 349.5 372Q340 380 326.5 384Q313 388 297 388Q276 388 260.5 "
    '381.5Q245 375 234 363.5Q223 352 217 337Q211 322 209 304Z"/>\n'
    "    </g>\n"
    "  </g>\n"
    "</g>\n"
    "</svg>"
)

THEME = """
:root {
  color-scheme:light; --primary:#ff4a26; --on-primary:#141415;
  --ink:#141415; --quiet:#605e59; --wash:#f8f7f2; --surface:#fff;
  --mint:#006b60; --accent:#b42a0d; --line:#deddd8; --track:#e7e6e1;
  --error:#ad243e; --warning:#834500;
  color:var(--ink); background:var(--wash);
  font:1rem/1.5 system-ui,sans-serif; font-variant-numeric:tabular-nums;
}
@media screen and (prefers-color-scheme:dark) {
  :root {
    color-scheme:dark;
    --ink:#fafaf8; --quiet:#bdbcb8; --wash:#141415; --surface:#1e1e1f;
    --mint:#61dfca; --accent:#ff785d; --line:#3b3b3d; --track:#39393b;
    --error:#ff99a6; --warning:#ffca78;
  }
}
body { margin:0 }
header { background:#141415; color:white }
header .mark { width:110px; height:31px; flex:none }
@media print {
  header .mark { display:none }
  header :has(> .mark)::before { content:"MAPLE"; font-weight:700 }
  header { background:white; color:black }
}
:focus-visible { outline:3px solid var(--accent); outline-offset:2px }
::selection { background:#ffd2c8; color:#141415 }
input { caret-color:var(--accent) }
"""
