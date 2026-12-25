"""범종 소리(맥놀이), 낮은 울림, 돌이 놓이는 소리를 수식만으로 합성한다."""
import numpy as np, sys, wave
SR, T = 48000, 30.0; n = int(SR*T); t = np.arange(n)/SR; g = np.random.default_rng(7); mix = np.zeros((n, 2))

def add(x, at, pan=0., vol=1.):
    i = int(at*SR); x = x[:max(0, n-i)]; a = (pan+1)*np.pi/4; mix[i:i+len(x), 0] += x*np.cos(a)*vol; mix[i:i+len(x), 1] += x*np.sin(a)*vol
def lowpass(x, fc):
    X = np.fft.rfft(x); f = np.fft.rfftfreq(len(x), 1/SR); return np.fft.irfft(X/np.sqrt(1+(f/fc)**4), len(x))
def bell(f0=64., d=16.):                                    # 한국 범종: 비화성 부분음 + 아주 가까운 두 음의 맥놀이
    q = np.arange(int(d*SR))/SR; s = 0
    for r, a, dec, beat in ((1, 1., 9., .36), (2.62, .62, 5.5, .9), (4.03, .34, 3.2, 1.3), (5.41, .26, 2.0, 1.9), (7.2, .15, 1.2, 2.3), (9.6, .10, .7, 3.1), (12.4, .07, .4, 0)):
        p = g.uniform(0, 6.28); s = s + a*np.exp(-q/dec)*(np.sin(2*np.pi*f0*r*q+p) + .8*np.sin(2*np.pi*(f0*r+beat)*q+p*1.7))
    hit = lowpass(g.normal(size=len(q)), 420)*np.exp(-q/.05)*2.2; return (s*(1-np.exp(-q/.004)) + hit)*np.exp(-np.maximum(q-d+2, 0)*2)
def thud(size=1.):                                          # 돌이 자리에 앉는 소리
    q = np.arange(int(.9*SR))/SR; f = 92/size; s = np.sin(2*np.pi*(f*q + 12*(1-np.exp(-q*22))/22*3))*np.exp(-q*11/size)*.9
    return s + lowpass(g.normal(size=len(q)), 700/size)*np.exp(-q*38)*1.1 + lowpass(g.normal(size=len(q)), 2600)*np.exp(-q*90)*.25

add(bell(), .35, 0, .30); add(bell(66.5, 13), 14.35, -.1, .24); add(bell(64., 8.5), 22.4, .1, .26)
S = 3.4                                                     # 조립 장면의 시작. 아래 시각은 shots.h의 부재 도착 시각과 같다
for a, b, d, m, size, v in ((.1, 1.9, 1., 9, 1.15, .13), (.2, 1.9, .8, 4, 1.2, .14), (2.3, 4.6, .95, 15, 1.25, .16), (4.1, 5.4, .9, 7, 1.3, .15), (4.6, 6.1, .9, 6, 1.1, .11), (5.1, 7., .95, 10, 1.1, .12), (6.9, 8.9, .85, 16, 1.1, .11), (7.7, 9.3, .75, 14, .85, .10)):
    for o in np.linspace(0, 1, m): add(thud(size*g.uniform(.9, 1.1)), S+a+d*.72+(b-a-d)*o+g.uniform(-.02, .02), g.uniform(-.6, .6), v*g.uniform(.7, 1.1))
add(thud(1.9), S+2.45, 0, .42); add(thud(1.7), S+7.0, 0, .24); add(thud(2.1), S+9.78, 0, .50); add(bell(96., 6), S+9.78, 0, .06)
drone = sum(a*np.sin(2*np.pi*f*t + 1.3*np.sin(2*np.pi*w*t+p)) for f, a, w, p in ((64, .5, .07, 0), (96, .34, .05, 1), (128.3, .20, .09, 2), (192.4, .10, .11, 3), (256.8, .05, .13, 4)))
env = np.interp(t, [0, 2.5, 3.4, 9, 13.6, 14.6, 19, 24, 28, 30], [0, .5, .55, .8, 1., .75, .9, 1., .7, 0]); wind = lowpass(g.normal(size=n), 260)*(.6+.4*np.sin(2*np.pi*t/9.7))
for c, ph in ((0, 0.), (1, .8)): mix[:, c] += drone*env*.085*(1+.15*np.sin(2*np.pi*.17*t+ph)) + np.roll(wind, c*911)*env*.10
pent = [192, 216, 256, 288, 324, 384]                       # 오음계로 드문드문 울리는 맑은 소리
for at, k, p in ((15.6, 2, -.4), (16.9, 4, .3), (18.3, 3, -.2), (19.7, 5, .4), (21.0, 4, -.3), (23.8, 2, .2), (25.0, 3, -.2), (26.5, 5, .3), (27.6, 4, 0), (28.5, 0, 0)):
    q = np.arange(int(3.5*SR))/SR; f = pent[k]; add((np.sin(2*np.pi*f*q)+.35*np.sin(2*np.pi*f*2.01*q)*np.exp(-q*2)+.12*np.sin(2*np.pi*f*3.02*q)*np.exp(-q*4))*np.exp(-q*1.25)*(1-np.exp(-q*60)), at, p, .045)
m = int(3.2*SR); q = np.arange(m)/SR; wet = np.zeros_like(mix)  # 석실의 울림
for c in (0, 1): ir = lowpass(g.normal(size=m), 2200)*np.exp(-q*2.3); ir /= np.sqrt((ir**2).sum()); L = 1 << (n+m).bit_length(); wet[:, c] = np.fft.irfft(np.fft.rfft(mix[:, c], L)*np.fft.rfft(ir, L), L)[:n]
o = mix + .38*wet; o = np.tanh(o/np.abs(o).max()*1.5)/np.tanh(1.5)*.56; o *= np.clip((T-t)/1.2, 0, 1)[:, None]
with wave.open(sys.argv[1], 'wb') as f: f.setnchannels(2); f.setsampwidth(2); f.setframerate(SR); f.writeframes((o*32767).astype('<i2').tobytes())
