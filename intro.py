#!/usr/bin/env python3
"""Molten Orbit. True-colour block animation for Kitty and rice replay.

Two square pixels share each character cell. Only the artwork has a background
colour. No alternate screen, terminal palette changes, input reads or assets.
"""
import os
import random
import signal
import sys
import time
from functools import lru_cache
from math import ceil, cos, exp, floor, sin, sqrt

DURATION = 3.25
FPS = 28
CSI = '\033['


def palette(hexes):
    return tuple('#' + color for color in hexes.split())


ICE = palette('2c83ff 16ceff 14fff5 74fffa c7fffa')
FIRE = palette('ff374e ff641d ff9422 ffce47 fff49f fffbea')
WHITE = '#fffdf2'
MESSAGES = (
    ("Okey, job's done...", 0.12, 1.55, ICE),
    ("Free to go now.", 1.70, DURATION, FIRE[1:]),
)

# Deep violet dust, basalt, incandescent fractures and the polished road.
DUST = palette('04030a 090614 11091e 1a0c33 290d4b 3b115e 521571 6b178a '
               '861b9e a423ab be2bad e143ae f86eb9 ff9fdb ffc7f9 fff4ff')
LAVA = palette('080610 110a19 1b1022 342037 542039 86132a bc1022 e51711 '
               'ff3507 ff5705 ff8006 ffa70e ffd444 fff38a fffbd4 fffff8')
TRACK = palette('090a20 111335 1d2052 292f72 3b438e 535eae 6a78ce 8494ec '
                'a3b5ff bccaff d3deff e4ecff f0f5ff f9fcff ffffff')
FLAME = palette('7a114b c40b56 ff1765 ff3645 ff6916 ffb12a fff4ac ffffe5 ffffff')
RAIL = palette('2a0819 7f0b18 e3190e ff5705 ff9306 ffc325 fff48a fffff3')
GLOW = palette('531351 921d83 dd2d95 ff5aa9 ff95cc ffc2ef ffeaff ffffff')


def viewport(cols, rows):
    h = min(72, rows - 2, max(12, cols // 3))
    return min(256, cols - 2, 5*h), h


def smooth(x):
    x = max(0, min(1, x))
    return x*x*(3-2*x)


@lru_cache(maxsize=2)
def nebula(w, h):
    """Distant clouds and the violet backlight behind the orbital belt."""
    sky = []
    for y in range(h):
        row = []
        v = y/h
        for x in range(w):
            u = x/w
            haze = sin(u*20 + sin(v*9)) + .55*sin(v*17 - u*36) + .33*cos(63*u + 19*v)
            band = u - .31 - .17*v + .029*haze
            light = (6 + 3*v + haze)*exp(-47*band*band)
            light += (7 + haze)*exp(-42*(u-.67)**2 - 3*(v-.77)**2)
            light += 2.5*exp(-17*(u-.34)**2 - 2*(v-.2)**2)
            row.append(DUST[min(15, int(light))])
        sky.append(row)
    return sky


def streak(pixels, x, y, dx, dy, color):
    """Clipped line, including steep radial streaks."""
    n = max(1, round(max(abs(dx), abs(dy))))
    w = len(pixels[0])
    for i in range(n+1):
        px = round(x + dx*i/n)
        py = round(y + dy*i/n)
        if 0 <= px < w and 0 <= py < len(pixels):
            pixels[py][px] = color


def planet(pixels, cx, cy, radius, phase):
    """Rotate a field of branching molten seams over a spherical crust."""
    w = len(pixels[0])
    ct, st = cos(phase), sin(phase)
    inv = 1/radius
    glow = .17*radius + 1
    for y in range(max(0, floor(cy-radius-glow)), min(len(pixels), ceil(cy+radius+glow))):
        row = pixels[y]
        v = (y+.5-cy)*inv
        span = sqrt(max(0, (radius+glow)**2-(y+.5-cy)**2))
        for x in range(max(0, floor(cx-span)), min(w, ceil(cx+span))):
            u = (x+.5-cx)*inv
            d = u*u + v*v
            if d > 1:
                strength = 1 - radius*(sqrt(d)-1)/glow
                if strength > 0:
                    color = DUST[int(3 + 10*strength*strength)]
                    if color > row[x]:
                        row[x] = color
                continue
            z = sqrt(1-d)
            # Rotate the surface, then warp it with two scales of turbulence.
            p = 6.2*(u*ct + z*st) - 1.7*v
            q = 5.8*v + 1.9*(z*ct-u*st)
            a = p + .59*sin(2*q-p*.61) + .24*sin(4*p + 4*q)
            b = q + .54*sin(1.6*p) + .22*cos(5*q - 3*p)
            vein = abs(sin(1.87*a) + .77*cos(2.41*b) + .18*sin(6*a+3*b))
            branch = abs(cos(2.93*p+sin(3*q)) + .6*sin(4.2*q+1.2*p))
            heat = 12.9 - 13.5*vein + 1.6*sin(2*b-a) + 1.15*cos(9*p+4*q)
            heat = max(heat, 8.6-15*branch-2.4*vein, 1.9+1.9*sin(6*p-3*q)+cos(7*q+2*p))
            heat += d*d*d*3.2 + .9*u - .9*v
            if z < .28:
                heat = max(heat, 13.5-12*z)
            row[x] = LAVA[min(15,max(0,int(heat)))]


def space(w, h, van, t, distance):
    sky = [row.copy() for row in nebula(w,h)]
    rng = random.Random(991)
    for i in range(w*h//70):
        x = int((rng.random()*w - distance*(.12 + .14*(i%3))) % w)
        y = int(rng.random()*h)
        glint = DUST[9+i%6] if sin(i+4*t)>.48 else TRACK[3+i%4]
        if glint > sky[y][x]:
            sky[y][x] = glint

    for i,(u,v) in enumerate(((.09,.13),(.31,.18),(.36,.62),(.85,.11),(.23,.48))):
        x, y = round(w*u-distance*.38), round(h*v)
        arm = max(1, round(w*(.013+.006*sin(t*4+i))))
        for k in range(-arm, arm+1):
            color = DUST[15-abs(k)*7//arm]
            if 0 <= x+k < w:
                sky[y][x+k] = color
            if 0 <= x < w and 0 <= y+k < h:
                sky[y+k][x] = color

    # Parallax makes the nearby rocks pass faster than the primary.
    planet(sky, w*(.59-.0026*distance), h*.12, min(w*.211,h*.751), .22*t)
    for i,(x,y,r,speed) in enumerate((
        (.180,.76,.215,-.008), (.258,.30,.065,-.005), (.323,.63,.079,-.001),
        (.396,.846,.078,.001), (.288,.793,.044,-.004), (.125,.456,.058,-.012),
        (.676,.86,.094,.005), (.466,.919,.036,.002), (.82,.315,.038,.006))):
        planet(sky,w*(x+speed*distance),h*(y-.002*distance),max(1,h*r),i+.48*t)

    # Sodium windows and blue beams recede towards the right-hand rail.
    for x in range(round(.69*w), w):
        u = (x/w-.69)/.31
        height = int(h*(.055+.80*u))
        if height < 2:
            continue
        for y in range(h-height,h):
            tier = (h-y)/height
            phase = int(23/(u+.24)+distance*3+int(22*tier)*1.6)
            if tier>.65:
                col = RAIL[3+phase%4] if phase%4 and int(22*tier)%3==0 else DUST[1]
            else:
                col = TRACK[(1,2,2,4,3,1,1,6,5,2,3,1,2,1,7,2)[int(34*tier)%16]]
                if phase%8 < 2:
                    col = TRACK[1]
            sky[y][x] = col
    planet(sky,w*(.855+.013*distance), h*.738,h*.062,1.2+.39*t)
    for i in range(w//4):
        # Tiny spalls crossing the violet band.
        z = (rng.random()+distance*.085)%1
        x = round(van + (rng.random()-.38)*w*(.12+.65*z))
        y = round(h*(1-z**1.8))
        if 1 <= x < w and 1 <= y < h:
            sky[y][x] = LAVA[3 if i%3 else 10]
            if i%4==0:
                sky[y-1][x-1] = LAVA[8]
    for i in range(34):
        z = (rng.random()+distance*.2)%1
        edge = w-1 if i%2 else 0
        x = van+(edge-van)*(.65+.42*z)
        y = h*rng.uniform(.03,.87)
        streak(sky,x,y,(van-x)*.12,(h-y)*.12,(DUST[7],TRACK[4],GLOW[2])[i%3])
    return sky


def highway(pixels, w, h, van, t, distance):
    """Project the same moving road texture through every scanline."""
    horizon = len(pixels)
    depth = h - horizon
    bend = w*(.49+.035*sin(2.45*t)) - van
    for j in range(depth):
        f = (j+.5)/depth
        center = van + bend*f*(2-f)
        scale = w*(.032 + .82*f)
        z = 1.82/(f+.07) + distance
        row = []
        for x in range(w):
            lane = (x-center)/scale
            a = abs(lane)
            # Pale titanium center, darker side lanes, lit seams and arrows.
            panel = (z-.73*a) % 1
            shine = int(88*lane + .55*sin(z*3))
            tone = (1,0,1,-1,0,1,0,-1,0,0,2,0,0,-1,0,1)[shine%16]
            if a < .30:
                value = 10 + tone + (2 if panel<.18 else 0)
                if -.083 < lane < -.075 or .28 < a < .295:
                    value = 6
                if panel > .965:
                    value = 8
                if abs((z-2.4*a)%1-.5) < .033 and .11 < a < .275:
                    value = 14
                col = TRACK[value]
            elif a < .34:
                col = TRACK[14 if a < .323 else 4]
            elif a < .365:
                col = TRACK[6 if panel<.6 else 10]
            elif .63 < a < .65:
                col = TRACK[10]
            else:
                col = TRACK[3 + tone + (2 if panel < .08 else 0)]
                if .48 < a < .55 and z%1 < .22:
                    col = RAIL[6 if z%1 < .12 else 4]
                if lane>.36 and (z-2*a)%1 > .83:
                    col = GLOW[(4,5,6,7)[shine%4]]
            row.append(col)
        pixels.append(row)

    # The illuminated barrier grows in height and lamp spacing near the camera.
    for x in range(w):
        r = abs(x-van)/w
        top = int(horizon-h*(.006+r*(.40 if x<van else .14)))
        bottom = min(h,int(horizon+h*(.008+r*(.10 if x<van else .24))))
        span = max(1,bottom-top)
        phase = (2.3/(r+.022)+distance*1.6)%1
        for y in range(top,bottom):
            v = (y-top)/span
            if y == top:
                col = '#fff4ff'
            elif v < .27:
                col = '#2d1028'
            elif v > .87:
                col = GLOW[3 if phase<.4 else 5]
            elif phase < .62:
                col = RAIL[7 if .46 < v < .66 else 5 if .38 < v < .76 else 3]
            else:
                col = RAIL[1 if x<van else (3 if .42 < v < .75 else 2)]
            pixels[y][x] = col


def exhaust(pixels, x, y, slope, size, t, boost):
    """Hot white jets with gold fringes, reflected in a wider pink wake."""
    w, h = len(pixels[0]), len(pixels)
    for px in range(max(0,int(x)-1),w):
        dx = px+.5-x
        u = dx/max(size,w*.15)
        phase = u*23-31*t
        mid = y+dx*slope+.18*sin(phase*.52)
        width = .87+size*.056+dx*.060+.24*sin(phase)
        for py in range(max(0,int(mid-width*1.6)),min(h,ceil(mid+width*1.6))):
            edge = abs(py+.5-mid)/width
            if edge < .63:
                color = WHITE
            elif edge < 1.06:
                heat = 8.3-10*(edge-.6)-u+.42*sin(phase)+boost
                color = FLAME[max(2,min(8,int(heat)))]
            elif edge < 1.39+.09*sin(phase):
                color = GLOW[2+int(4*abs(sin(edge*6+phase*.18)))]
            else:
                continue
            pixels[py][px] = color


def rider(pixels, van, horizon, t, boost):
    w, h = len(pixels[0]), len(pixels)
    size = max(7, min(h*.64,w*.37)*(.91+.085*sin(3.1*t+.45)-.62*boost))
    center = .60*w-.062*w*sin(2.55*t)+.035*w*sin(4.1*t)
    cx = center + (van+.052*w-center)*boost
    cy = horizon + (.046*h+.50*sin(7*t))*(1-boost)
    lean = -.04+.10*sin(3.1*t)
    scale = size/64

    def project(x,y):
        return cx+(x-32)*scale, cy+(y-32+(x-32)*lean)*scale

    # Contact shadow and reflected light follow the rider's actual size.
    for k in range(-int(size*.082),int(size*.082)+1):
        cy_shadow = round(cy+size*.35+k)
        if horizon <= cy_shadow < h:
            extent = round(size*.32*sqrt(max(0,1-(k/(size*.083))**2)))
            x0 = round(cx-size*.105+k*1.25)
            for x in range(max(0,x0-extent),min(w,x0+extent)):
                d2 = ((x-x0)/(.32*size))**2+(k/(.083*size))**2
                tone = int(5.2+4.95*d2+.8*sin(.66*x+cy_shadow*.4+t*12))
                pixels[cy_shadow][x] = min(pixels[cy_shadow][x], TRACK[tone])

    for nx,ny,slope in ((44,36,.24),(57,57,.52)):
        x,y = project(nx,ny)
        for k in range(10):
            u = (k*.618+t*(1.5+k*.09))%1
            dx = (w-x)*u
            yy = y+dx*(slope+lean)+sin(8*k+ny)*(2+.14*dx)
            streak(pixels,x+dx,yy,1+u*4,(1+u*4)*slope,FLAME[k%7])
        exhaust(pixels,x,y,slope+lean,size,t,boost)

    # Paint the overlapping contours in back-to-front order.
    for ink, points in SILHOUETTE:
        path = [project(px,py) for px,py in points]
        edges = list(zip(path,path[1:]+path[:1]))
        first = max(0, floor(min(p[1] for p in path)))
        last = min(h, ceil(max(p[1] for p in path)))
        for y in range(first,last):
            hits = sorted(a+(y+.5-b)*(c-a)/(d-b)
                          for (a,b),(c,d) in edges if (b>y+.5)!=(d>y+.5))
            for a,b in zip(hits[::2],hits[1::2]):
                lo,hi = max(0,round(a)),min(w,round(b))
                if hi>lo:
                    pixels[y][lo:hi] = [INK[ink]]*(hi-lo)


# Black body and boots, petrol-blue facets, green cuffs and backlit gloves.
INK = ('', '#020409','#050f16','#07222f','#08505f','#0ca0ad',
       '#03891c','#50e938','#1de2df','#88fff9','#f7ffff','#ff8a25','#bc556b','#770e44')

SILHOUETTE = (
    # Far leg, boot and igniter.
    (1, ((18,24),(37,25),(45,30),(46,42),(39,42),(33,37),(20,34))),
    (3, ((26,29),(43,32),(38,34),(36,37))),
    (6, ((37,31),(40,32),(37,38),(35,36))),
    (11, ((44,31),(46,32),(44,37),(45,41),(42,39),(41,36))),
    (5, ((36,32),(42,30),(40,32),(37,34))),
    # Near leg and foreshortened boot.
    (1, ((17,25),(28,26),(26,34),(41,42),(49,46),(58,51),(59,63),
         (48,61),(36,51),(19,38))),
    (3, ((18,29),(22,35),(36,45),(33,46),(19,38))),
    (2, ((38,43),(48,47),(56,52),(45,50),(41,48))),
    (6, ((38,41),(43,43),(38,48),(43,54),(36,51),(34,47))),
    (7, ((35,45),(41,42),(37,46),(37,49))),
    (4, ((41,50),(48,54),(51,60),(43,56))),
    (8, ((41,51),(45,53),(47,57),(43,55))),
    (11, ((58,51),(58,61),(60,64),(56,62),(54,56))),
    (4, ((41,46),(44,46),(54,51),(49,50))),
    (3, ((42,48),(50,51),(47,51))),
    (6, ((49,58),(55,61),(52,61))),
    (7, ((35,46),(37,49),(34,48))),
    # Ear, face, chest stripe and clenched hand.
    (1, ((0,11),(14,10),(27,16),(31,28),(23,36),(14,31),(4,33),
         (9,29),(3,24),(4,19),(8,16))),
    (7, ((1,11),(12,12),(8,15))),
    (4, ((8,16),(6,21),(11,26),(14,30),(8,28),(5,24),(5,20))),
    (8, ((8,18),(9,23),(13,25),(13,29),(8,26),(7,22))),
    (1, ((8,21),(15,23),(11,25))),
    (10, ((10,22),(13,23),(11,24))),
    (6, ((13,22),(21,23),(20,30),(13,31))),
    (7, ((13,24),(15,25),(15,30),(13,30))),
    (3, ((23,25),(33,27),(34,30),(29,32))),
    (8, ((29,30),(34,29),(38,34),(36,37),(33,36),(34,34),(29,34))),
    (9, ((31,31),(34,30),(36,33),(32,33))),
    # Far arm with green cuff and luminous fingertips.
    (1, ((27,23),(40,14),(54,18),(61,23),(60,29),(51,26),(45,31),(33,27))),
    (4, ((34,19),(48,20),(52,25),(42,26),(36,29))),
    (8, ((35,19),(37,18),(37,28),(36,28))),
    (6, ((38,19),(42,18),(43,27),(39,28))),
    (7, ((39,19),(40,19),(41,26),(40,26))),
    (8, ((44,19),(53,18),(59,22),(60,28),(56,25),(51,24),(54,28),(52,30),(48,29))),
    (9, ((50,20),(55,20),(59,24),(60,28),(56,24),(54,24))),
    (10, ((56,23),(60,25),(60,28))),
    (9, ((48,26),(51,25),(53,29),(50,29))),
    (5, ((45,20),(46,24),(47,25),(47,21))),
    (5, ((48,20),(49,24),(50,25),(49,20))),
    (10, ((51,27),(53,28),(51,29))),
    # Long swept-back spines and hard cyan rim light.
    (1, ((7,19),(12,11),(19,5),(27,1),(38,0),(31,5),(27,11),(38,10),
         (55,16),(61,21),(53,19),(40,20),(26,26),(12,24))),
    (2, ((8,19),(17,9),(26,4),(36,1),(26,9),(22,16),(14,21))),
    (3, ((16,16),(24,8),(34,2),(27,9),(23,14))),
    (5, ((11,14),(20,5),(28,1),(38,0),(27,3),(19,8))),
    (3, ((36,13),(50,16),(58,20),(50,18),(37,20),(31,23))),
    (4, ((32,20),(45,17),(55,18),(43,19),(34,21))),
    (1, ((8,21),(25,15),(38,10),(33,19),(26,24),(16,25))),
    (3, ((11,23),(27,18),(36,12),(30,21),(22,24))),
    (5, ((11,23),(23,23),(30,20),(24,25),(16,25))),
    (4, ((20,12),(26,5),(34,2),(28,5))),
    (3, ((9,20),(12,15),(14,16),(11,20))),
    (2, ((15,20),(24,16),(19,19))),
    (5, ((45,17),(51,17),(57,19),(51,18))),
    (8, ((28,2),(38,0),(30,2))),
    # Reflections from the magma above and the rail below.
    (12, ((13,10),(19,5),(27,1),(35,.4),(27,2),(20,5.6))),
    (13, ((37,11),(42,12),(54,16),(50,15.5))),
    (12, ((38,50),(42,55),(47,59),(43,57))),
    (10, ((9,22),(12,23),(10,23.6))),
    (8, ((14,31),(19,30),(16,31.6))),
)


def frame(w, h, t):
    boost = smooth((t-1.52)/.91)
    distance = 1.78*t+.38*t*t+2.1*boost
    van = w*(.31+.026*sin(2.6*t))
    height = 2*(h-3)
    horizon = round(height*.483)
    image = space(w,horizon,van,t,distance)
    highway(image,w,height,van,t,distance)
    rider(image,van,horizon,t,boost)
    footer = [[(None,' ')]*w for _ in range(3)]
    captions(footer,t)
    return image, footer


def captions(grid, t):
    """Type one centered phrase at a time over a fresh caption row."""
    width = len(grid[0])
    for text, start, end, palette in MESSAGES:
        if not start <= t < end:
            continue
        x = (width - len(text)) // 2
        for i, char in enumerate(text):
            age = t - start - i * .045
            if age < 0:
                break
            color = WHITE if age < .095 else palette[i*len(palette)//len(text)]
            grid[-2][x+i] = color, char
        break

    # Fit the bar around the label as the text changes.
    label = 'IGNITION' if t <= .65 else 'BOOST'
    span = min(width - 2, max(53, (width*3//8) | 1))
    size = (span - len(label) - 4) // 2
    x = (width - 2*size - len(label) - 4) // 2
    end = x + 2*size + len(label) + 3
    palette = FIRE[:4]
    n = round(size * min(1, t/(DURATION-1/FPS)))
    for i in range(size):
        cell = (palette[i*len(palette)//size], '━') if i < n else ('#595583', '·')
        grid[-1][x+i] = grid[-1][end-i] = cell
    for i, ch in enumerate(label):
        grid[-1][x+size+2+i] = FIRE[-2], ch


@lru_cache(maxsize=512)
def paint(color, layer=38):
    return f'{CSI}{layer};2;%d;%d;%dm' % tuple(bytes.fromhex(color[1:]))


def render(frame, margin):
    """Use both halves of a cell, resetting the colour before every margin."""
    image, footer = frame
    pad = ' '*margin
    out = []
    for upper, lower in zip(image[::2], image[1::2]):
        row = [pad]
        fg = bg = None
        for top, bottom in zip(upper,lower):
            if top == bottom:
                if fg != top:
                    row.append(paint(top))
                    fg = top
                row.append('█')
            else:
                if fg != top:
                    row.append(paint(top))
                    fg = top
                if bg != bottom:
                    row.append(paint(bottom,48))
                    bg = bottom
                row.append('▀')
        row.append(CSI+'0m')
        out.append(''.join(row))
    for cells in footer:
        row = [pad]
        fg = None
        for color, ch in cells:
            if color and color != fg:
                row.append(paint(color))
                fg = color
            row.append(ch)
        out.append(''.join(row))
    return '\r\n'.join(out)+CSI+'0m'


def run():
    out = sys.stdout
    if (not out.isatty() or os.getenv('TERM') == 'dumb'
            or out.encoding.lower() not in ('utf-8', 'utf8')):
        return
    fd = out.fileno()
    cols, rows = os.get_terminal_size(fd)
    if cols < 48 or rows < 14:
        return
    w, h = viewport(cols, rows)
    margin = (cols-w)//2

    def stop(*_):
        raise KeyboardInterrupt

    old_handler = signal.signal(signal.SIGTERM, stop)
    # Kitty can present each frame in one go, even over multiple PTY writes.
    sync = os.getenv('TERM') == 'xterm-kitty'
    begin, end = (CSI+'?2026h', CSI+'?2026l') if sync else ('','')
    start = time.monotonic()
    try:
        # Clear only the visible area. Scrollback and the Kitty palette stay intact.
        top = (rows-h)//2
        prefix = f'{CSI}0m{CSI}?25l{CSI}2J{CSI}H{CSI}{top}B'
        while (t := time.monotonic()-start) < DURATION:
            picture = render(frame(w, h, t), margin)
            # A resize can reflow previous lines. Stop before moving up.
            if os.get_terminal_size(fd) != (cols, rows):
                break
            out.write(begin + prefix + picture + end)
            out.flush()
            prefix = f'\r{CSI}{h-1}A'
            deadline = start + min(DURATION, (int(t*FPS)+1)/FPS)
            time.sleep(max(0, deadline-time.monotonic()))
    except KeyboardInterrupt:
        pass
    finally:
        signal.signal(signal.SIGTERM, old_handler)
        out.write(end + CSI + '0m' + CSI + '?25h\r\n')
        out.flush()


# rice.py calls runpy.run_path without a run_name before starting Fastfetch.
if __name__ in ('__main__', '<run_path>'):
    run()
