#!/usr/bin/env python3
"""Molten orbit — full-size Braille intro (U+2800 to U+28FF).

The active terminal grid determines the artwork size. No stdin, alternate
screen, background colours or external dependencies. Also runs via runpy.
"""
import os
import random
import signal
import sys
import time
from functools import lru_cache
from math import ceil, cos, floor, sin, sqrt

DURATION = 3.25
FPS = 28
CSI = '\033['
ICE = ('#2c83ff','#16ceff','#14fff5','#74fffa','#c7fffa')
FIRE = ('#ff374e','#ff641d','#ff9422','#ffce47','#fff49f','#fffbea')
MESSAGES = (
    # Text, start, end, palette. Leave the caption row empty between messages.
    ("Okey, job's done...", 0.12, 1.55, ICE),
    ("Free to go now.", 1.70, DURATION, FIRE[1:]),
)
WHITE = '#fffdf2'
DOTS = (1, 2, 4, 64, 8, 16, 32, 128)
BRAILLE = tuple(chr(0x2800+i) for i in range(256))
SAMPLES = tuple((x,y) for x in (-.25,.25) for y in (-.75,-.25,.25,.75))
DITHER = ((-1.0, 5.0, 1.0, 6.0, 3.5, 2.5, 4.5, 0),
          (1.0, 6.0,-1.0, 5.0, 4.5, 0, 3.5, 2.5))


def viewport(cols, rows):
    """Leave safe margins for wrapping and for the prompt below the picture."""
    # A 1920 x 1080 window typically holds 192 x 54 or 213 x 60 cells.
    # Keep the road in proportion when the terminal is tiled or ultrawide.
    h = min(72, rows - 2, max(12, cols // 3))
    w = min(256, cols - 2, 5*h)
    return w, h


def smooth(x):
    x = max(0, min(1, x))
    return x*x*(3-2*x)


class Scene:
    """Each cell encodes two columns of four dots in Unicode Braille order."""
    def __init__(self, width, height):
        self.w = width
        self.h = height*2
        self.cells = [[(16,BRAILLE[0])]*width for _ in range(height)]

    def put(self, x, y, color, ch):
        if 0 <= x < self.w and 0 <= y < self.h:
            px,py = int(x*2),int(y*2)
            if ch == '+':
                self.line(x-1,y,x+1,y,color)
                self.line(x,y-1,x,y+1,color)
            elif ch == '✦':
                self.line(x-1.6,y,x+1.6,y,color,2)
                self.line(x,y-2.4,x,y+2.4,color)
            else:
                mask = {'─':0x12, '▪':0x36, '*':0x2e}.get(ch,DOTS[4*(px%2)+py%4])
                self.cells[py//4][px//2] = color, BRAILLE[mask]

    def line(self, x, y, endx, endy, color, weight=1):
        """Subcell strokes let the road bend smoothly at shallow angles."""
        x0, y0 = round(x*2), round(y*2)
        dx, dy = round(endx*2)-x0, round(endy*2)-y0
        n = max(abs(dx),abs(dy),1)
        for i in range(n+1):
            px, py = x0+round(dx*i/n), y0+round(dy*i/n)
            if not (0 <= px < self.w*2 and 0 <= py < self.h*2):
                continue
            row = self.cells[py//4]
            idx = px//2
            old, char = row[idx]
            mask = ord(char)-0x2800 if old == color else 0
            bit = (px%2)*4 + py%4
            mask |= DOTS[bit]
            if weight > 1:
                mask |= DOTS[bit ^ (1 if abs(dx)>abs(dy) else 4)]
            row[idx] = color, BRAILLE[mask]

    def half(self, x, y, color):
        if 0 <= x < self.w and 0 <= y < self.h:
            row = self.cells[y//2]
            old, char = row[x]
            mask = ord(char)-0x2800 if old == color else 0
            row[x] = color, BRAILLE[mask | (0xe4 if y%2 else 0x1b)]

    def orb(self, x, y, radius, t):
        """A rotating field of magma, sampled down to individual Braille dots."""
        ramp = ('#59375d','#8f305f','#ba2258','#ec2854','#ff475a',
                '#ff591d','#ff851e','#ffa827','#ffe062','#fff7c3')
        x0 = max(0, floor(x-radius-2))
        x1 = min(self.w, ceil(x+radius+2))
        y0 = max(0, floor((y-radius-2)/2))
        y1 = min(self.h//2, ceil((y+radius+2)/2))
        inv = 1/radius
        ct, st = cos(t), sin(t)

        # Sample two sides of each cell. Evaluate the flow once per column
        # and interpolate along its four vertical dots.
        def scanline(j):
            values = []
            v = (2*j-y)*inv
            for i in range(x0,x1):
                u = (i+.5-x)*inv
                d2 = u*u+v*v
                z = sqrt(max(0,1-d2))
                p = 5*(u*ct+z*st)+1.4*v
                q = 5*v+1.7*z
                a = p+.58*sin(1.9*q)+.22*cos(4*q+2*p)
                b = q+.73*sin(1.5*p)+.18*cos(q*2-3*p)
                seam = abs(sin(1.8*a)+.68*cos(2.4*b)+.22*sin(4*a+b))
                values.append(7.7-6.8*seam+1.5*v-1.1*u+3*d2*d2*d2)
            return values

        upper = scanline(y0)
        for j in range(y0,y1):
            lower = scanline(j+1)
            row = self.cells[j]
            dy = 2*j+1-y
            for n,i in enumerate(range(x0,x1)):
                dx = i+.5-x
                rim = radius-sqrt(dx*dx+dy*dy)
                if rim < -1.0:
                    continue
                if rim < 1.4:
                    # Use the actual arc instead of snapping to a cell edge.
                    bits = 0
                    for k,(sx,sy) in enumerate(SAMPLES):
                        r2 = (dx+sx)**2+(dy+sy)**2
                        if r2 <= radius*radius:
                            bits |= DOTS[k]
                    c = '#fffbb3' if .62*dy-.43*dx>radius*.22 else '#ff79ac'
                else:
                    a,b = upper[n],lower[n]
                    c = ramp[max(0,min(9,int(.5*(a+b))))]
                    # Offset the screen on alternating columns to avoid bands.
                    bits = 0
                    d = (b-a)*.25
                    heat = a+d*.5
                    thresholds = DITHER[i&1]
                    for k in range(4):
                        if heat >= thresholds[k]:
                            bits |= DOTS[k]
                        if heat >= thresholds[4+k]:
                            bits |= DOTS[4+k]
                        heat += d
                row[i] = c, BRAILLE[bits]
            upper = lower

    def space(self, van, horizon, t, distance):
        w, h = self.w, self.h
        rng = random.Random(991)
        for i in range(w*h//max(47, w//3)):
            x = (rng.random()*w-distance*.22*(1+i%3)) % w
            y = rng.random()*horizon
            self.put(x,y,('#614484','#ae92f8','#505887','#d1a1ed')[i%4],
                     '+' if sin(i+4*t)>.986 else '.')
        for dx,dy in ((.075,.13),(.32,.34),(.9,.19)):
            x, y = dx*w-distance*.6, dy*h
            self.put(x,y,'#ffd9ff','✦')
            for offset in (-1,1):
                self.put(x+2*offset,y,'#9859da','─')
        self.orb(w*(.646-.006*distance),h*.014,min(w*.215,h*.425),.18*t)
        self.orb(w*(.19-.013*distance),h*(.33-.004*distance),h*.125,.41*t+.88)
        self.orb(w*(.296-.006*distance),h*.18,h*.061,.2*t+1.2)
        self.orb(w*(.873+.008*distance),h*.345,h*.064,.25*t)
        # A clipped fan of radial streaks at either side of the lens.
        for i in range(18):
            side = -1 if i%2 else 1
            x = w if side>0 else 0
            y = horizon*rng.random()*.8
            z = 1-(distance*.42+rng.random())%1
            dx,dy = (x-van)*.26, (y-horizon)*.26
            self.line(x-z*dx,y-z*dy,x-(z-.46)*dx,y-(z-.46)*dy,
                      ('#573795','#ad55df','#365bd2')[i%3],1+i%2)
        for i in range(32 + w//10):
            z = (rng.random()+distance*.19)%1
            side = -1 if i%2 else 1
            dx = side*w*(.20+.94*z*z)
            dy = -h*(.04+.75*z*z)*rng.random()
            x, y = van+dx, horizon+dy
            if 0<x<w and 0<y<horizon:
                tail = .02 + .16*z*z
                self.line(x,y,x-dx*tail,y-dy*tail,('#b53797','#773cac','#6c6fec')[i%3])
                self.put(x,y,('#ffc6ed','#fb738b','#c59aff')[i%3],'·' if z<.5 else '*')

    def road(self, van, horizon, distance, t):
        w, h = self.w, self.h
        depth = h-horizon
        bend = w*(.50+.052*sin(t*2.55))-van

        def point(f, lane):
            return (van + bend*f*(2-f) + lane*w*(.018+1.28*f), horizon+f*depth)

        # Fixed longitudinal strips and short, moving transverse seams.
        for lane in (-.94,-.89,-.58,-.295,-.26,.26,.295,.58,.89,.94):
            if abs(lane) == .295:
                c = '#84c8ff' if lane<0 else '#ce9fff'
            elif abs(lane) == .94:
                c = '#fcaff6'
            else:
                c = '#4740ae'
            prev = point(0,lane)
            for i in range(1,13):
                nxt = point(i/12,lane)
                self.line(*prev,*nxt,c,2 if abs(lane) in (.295,.94) else 1)
                prev = nxt
                if not 0<=prev[0]<w:
                    break

        # Inverse depth moves the guard lights and lane markers in lockstep.
        for i in range(16):
            z = i + 1 - (distance%1)
            f = 1.36/(z+.37)
            near = min(1.08, 1.36/(z+.14))
            if f>1.08:
                continue
            for side in (-1,1):
                p = point(f,side*.32)
                q = point(f,side*.88)
                self.line(*p,*q,'#38378c')
                self.line(*point(f,side*.64),*point(near,side*.64),'#ffb04e',2)
                if f>.14:
                    self.line(*point(f,side*.315),*point(near,side*.315),'#cef7ff',2)
            if f>.12:
                x,y = point(f,0)
                for side in (-1,1):
                    self.line(x,y,*point(f+.085*f*f,side*.20),'#585bd3')

        # Project glowing longitudinal strips at each half-cell of height.
        for j in range(horizon, h):
            f = (j-horizon+.5)/depth
            for lane, hue, width in ((-.30,'#78baff',.5),(.30,'#be90ff',.5),
                                     (-.92,'#ff76d8',1),(.92,'#ff76d8',1),
                                     (-.77,'#494bcc',.7),(.77,'#494bcc',.7)):
                x,_ = point(f,lane)
                end,_ = point(f+1/depth,lane)
                edge = int(x)
                border = round(end + width*f*(-1 if lane<0 else 1))
                if 0<=edge<w:
                    for col in range(min(edge,border),max(edge,border)+1):
                        self.half(col, j, hue)

        # Short reflections on the outside of each luminous stripe.
        for i in range(24):
            f = ((.618*i + .25*distance)%1)**2
            lane = (.35 + (i*13 % 11)*.019) * (-1 if i%2 else 1)
            self.line(*point(f,lane),*point(f+.14*f*f,lane),
                      ('#423b9f','#4d70c3','#654caa')[i%3])

        # Moving reflections share the depth of the road panels.
        if w >= 128:
            for n in range(20):
                f = 1.36/(1.5 + (n%4) - (distance + n*.037)%1)
                if f > 1:
                    continue
                side = -1 if n%2 else 1
                lane = (.06 + .039*(n//4))*side
                self.line(*point(f,lane),*point(f+.105*f*f,lane),
                          ('#3568bc','#42389a','#8277da')[n%3])

        # A row of recessed amber panels rushes past each side of the rider.
        for i in range(6):
            f = 1.36/(i + 1.37 - distance%1)
            if .19 < f < .98:
                for lane in (-.615,.615):
                    x,y = point(f,lane)
                    if 0 < x < w:
                        for offset in range(-round(f*3),round(f*3)+1):
                            self.half(int(x)+offset,int(y),FIRE[4] if abs(offset)<f*2 else FIRE[1])

        # On wide terminals there is enough space to see the polished rails.
        # Draw the long continuous reflections behind the passing lights.
        if w >= 128:
            for side in (-1,1):
                for height, color in ((-.38,'#9d397d'),(.56,'#77355f'),(.82,'#583b85')):
                    x0, y0 = point(0,side)
                    for n in range(1,25):
                        f = n/24
                        x,_ = point(f,side)
                        y = horizon + f*depth*height
                        self.line(x0, y0, x, y, color)
                        x0,y0 = x,y
                        if not 0 <= x < w:
                            break

        # The upper rail is above eye level; the lower rail hugs the track.
        for side in (-1,1):
            prev = point(0,side)
            for j in range(1,25):
                f = j/24
                x,y = point(f,side)
                self.line(*prev,x,horizon-.50*f*depth,'#ff6bbd',2)
                prev = x,horizon-.50*f*depth
                if not 0<=x<w:
                    break
            for i in range(18):
                z = i+1-(distance%1)
                f = 1.36/(z+.37)
                near = 1.36/(z+.05)
                x,_ = point(f,side)
                xx,_ = point(near,side)
                if not 0 <= x < w:
                    continue
                self.line(x,horizon+.45*f*depth,xx,horizon+.45*near*depth,'#ff4625',2)
                if f>.12:
                    self.line(x,horizon-.58*f*depth,xx,horizon-.58*near*depth,'#fff4c6',2)
                for col in range(max(0,round(min(x,xx))),min(w,round(max(x,xx))+1)):
                    r = f+(near-f)*(col-x)/(xx-x or 1)
                    self.half(col, int(horizon+.12*r*depth), '#ff6f16')

                if f>.13:
                    self.put(x,horizon+.12*f*depth,'#fff2a6','▪')

    def jet(self, x, y, slope, size, t, boost):
        """Twin streams. Each stream has a solid core and a wispy edge."""
        for i in range(max(0,int(x)-1), self.w):
            dx = i+.5-x
            u = dx/max(size, self.w*.15)
            phase = u*23-31*t
            mid = y+dx*slope+.18*sin(phase*.52)
            width = 1.1+size*.052+dx*.053+.32*sin(phase)
            for j in range(max(0,int((mid-width-2)/2)),min(self.h//2,ceil((mid+width+2)/2))):
                delta = j*2+1-mid
                core = 1.32-abs(delta)/width-u*.24+.11*sin(phase+delta)+.23*boost
                bits = 0
                for k,(sx,sy) in enumerate(SAMPLES):
                    v = abs(delta+sy-slope*sx)/width
                    if v < 1-.018*((k*5+i*3+j*7)%14):
                        bits |= DOTS[k]
                if bits:
                    self.cells[j][i] = FIRE[max(0,min(5,int(core*5)))], BRAILLE[bits]

    def rider(self, van, horizon, t, boost):
        # The camera eases toward the rider, then loses ground on ignition.
        h, w = self.h, self.w
        size = min(h*.69,w*.39) * (.91+.085*sin(3.1*t+.45)-.63*boost)
        size = max(6, size)
        center = .60*w - .062*w*sin(2.55*t) + .035*w*sin(4.1*t)
        cx = center+(van+.052*w-center)*boost
        cy = horizon + (.044*h + .50*sin(7*t))*(1-boost)
        lean = -.04+.10*sin(3.1*t)
        scale = size/64

        def project(x,y):
            return cx+(x-32)*scale, cy+(y-32+(x-32)*lean)*scale

        # Twin jets follow the boots. Embers move independently down the lane.
        for nx,ny,slope in ((44,36,.24),(57,57,.52)):
            x,y = project(nx,ny)
            for k in range(10):
                u = (k*.618+t*(1.5+k*.09))%1
                dx = (w-x)*u
                yy = y+dx*(slope+lean)+sin(8*k+ny)*(2+.14*dx)
                self.line(x+dx,yy,x+dx+1+u*4,yy+(1+u*4)*slope,FIRE[k%5])

            self.jet(x,y,slope+lean,size,t,boost)

        # Scan-convert the overlapping shapes at 2x4 resolution per cell.
        x0 = max(0, floor(cx-size*.56))
        x1 = min(w, ceil(cx+size*.56))
        y0 = max(0, floor((cy-size*.60)/2))
        y1 = min(h//2, ceil((cy+size*.60)/2))
        pixels = [[0]*((x1-x0)*2) for _ in range((y1-y0)*4)]
        for ink, points in SILHOUETTE:
            path = [project(px,py) for px,py in points]
            edges = list(zip(path,path[1:]+path[:1]))
            first = max(y0*4, floor(2*min(p[1] for p in path)))
            last = min(y1*4, ceil(2*max(p[1] for p in path)))
            for py in range(first,last):
                y = (py+.5)*.5
                hits = sorted(a+(y-b)*(c-a)/(d-b)
                              for (a,b),(c,d) in edges if (b>y)!=(d>y))
                row = pixels[py-y0*4]
                for a,b in zip(hits[::2],hits[1::2]):
                    lo = max(0,round(2*(a-x0)))
                    hi = min(len(row),round(2*(b-x0)))
                    if hi > lo:
                        row[lo:hi] = [ink]*(hi-lo)

        # A terminal cell can carry just one foreground colour. Pick the
        # brightest material, but keep its exact outline against darker ink.
        for j in range(y0,y1):
            band = (j-y0)*4
            a,b,c,d = pixels[band:band+4]
            dest = self.cells[j]
            for i in range(x0,x1):
                x = (i-x0)*2
                values = (a[x],b[x],c[x],d[x],a[x+1],b[x+1],c[x+1],d[x+1])
                peak = max(values)
                if not peak:
                    continue
                # A glancing cyan light traces the unlit leading edges.
                if peak <= 3 and (0 in values or x == 0 or not b[x-1]
                                  or band == 0 or not pixels[band-1][x]):
                    color = '#36c9fc'
                    cutoff = 1
                else:
                    color = INK[peak]
                    cutoff = max(1,peak-1)
                bits = 0
                for k,ink in enumerate(values):
                    if ink >= cutoff:
                        bits |= DOTS[k]
                dest[i] = color, BRAILLE[bits]


# Hand drawn in a 64-unit square, back to front. Each layer uses a single ink.
INK = ('', '#293576','#1663a9','#038dbd','#00aecc','#13eeee',
       '#05ae46','#66fc39','#14e1e0','#80fffe','#f5ffff','#ff9c39')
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
)


def frame(w, h, t):
    scene = Scene(w,h-3)
    boost = smooth((t-1.52)/.91)
    distance = 1.78*t + .38*t*t + 2.1*boost
    van = w*(.31+.026*sin(2.6*t))
    horizon = round(scene.h*.49)
    scene.space(van,horizon,t,distance)
    scene.road(van,horizon,distance,t)
    scene.rider(van,horizon,t,boost)
    grid = scene.cells + [[(16,' ')]*w for _ in range(3)]
    captions(grid,t)
    return grid


@lru_cache(maxsize=256)
def foreground(color):
    if isinstance(color, int):
        return f'{CSI}38;5;{color}m'
    r,g,b = bytes.fromhex(color[1:])
    return f'{CSI}38;2;{r};{g};{b}m'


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
        cell = (palette[i*len(palette)//size], '⠶') if i < n else (60, '⠂')
        grid[-1][x+i] = grid[-1][end-i] = cell
    for i, ch in enumerate(label):
        grid[-1][x+size+2+i] = FIRE[-2], ch


def render(grid, margin):
    """Print ordinary lines. Spaces overwrite the previous frame's glyphs."""
    lines = []
    last = None
    for row in grid:
        out = [' ' * margin]
        for color, ch in row:
            if ch not in (' ', BRAILLE[0]) and color != last:
                out.append(foreground(color))
                last = color
            out.append(ch)
        lines.append(''.join(out))
    return '\r\n'.join(lines) + CSI + '0m'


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
        # Reset inherited styles before erasing the visible area. No custom
        # background, no palette changes, and no scrollback erase (CSI 3 J).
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
