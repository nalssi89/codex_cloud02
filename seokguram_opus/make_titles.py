"""제목과 설명 자막을 투명 그림으로 만든다."""
import sys
import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageFilter
W, H = int(sys.argv[2]), int(sys.argv[2])*9//16; K = W/1920; F = '/usr/share/fonts/truetype/nanum/'
def text(dr, x, y, s, f, fill, tr=0, anchor='l'):          # 자간을 줄 수 있는 글자
    w = sum(f.getlength(c)+tr for c in s)-tr; x = x-w/2 if anchor == 'm' else x-w if anchor == 'r' else x
    for c in s: dr.text((x, y), c, font=f, fill=fill, anchor='ls'); x += f.getlength(c)+tr
def layer(fn, big=False):                                    # 글자 뒤를 은은하게 어둡게
    im = Image.new('RGBA', (W, H)); fn(ImageDraw.Draw(im)); a = im.getchannel('A').filter(ImageFilter.GaussianBlur(7*K)); sh = Image.new('RGBA', (W, H)); sh.putalpha(a.point(lambda v: min(255, int(v*.75)))); 
    X, Y = np.meshgrid(np.linspace(0, 1, W), np.linspace(0, 1, H)); s = lambda a, b, v: (lambda q: q*q*(3-2*q))(np.clip((v-a)/(b-a), 0, 1))
    g = s(.42, .75, X)*.52 if big else s(.62, .90, Y)*s(.70, .15, X)*.80; bg = Image.new('RGBA', (W, H)); bg.putalpha(Image.fromarray((g*255).astype('uint8'))); return Image.alpha_composite(Image.alpha_composite(bg, sh), im)
M = lambda s: ImageFont.truetype(F+'NanumMyeongjoBold.ttf', int(s*K)); G = lambda s: ImageFont.truetype(F+'NanumBarunGothic.ttf', int(s*K)); C, D, L = (246, 240, 228, 255), (214, 204, 186, 235), (214, 176, 112, 230)
def title(d):
    text(d, 1130*K, 560*K, '석굴암', M(150), C, 18*K); d.line([(1136*K, 610*K), (1660*K, 610*K)], fill=L, width=max(1, int(2*K))); text(d, 1138*K, 668*K, '경주 토함산 · 통일신라 8세기', G(34), D, 3*K)
def cap(a, b):
    def f(d): d.rectangle([110*K, 866*K, 116*K, 976*K], fill=L); text(d, 146*K, 914*K, a, M(58), C, 2*K); text(d, 147*K, 970*K, b, G(37), D, 1*K)
    return f
T = [title, cap('본존불과 연꽃 대좌', '석굴의 한가운데, 부처가 먼저 자리를 잡습니다'), cap('판석 29장', '보살과 제자, 천부와 수문장을 새긴 벽'), cap('열 개의 감실과 광배', '벽 위에 둘러앉은 작은 방, 부처의 머리 뒤 연꽃'), cap('쐐기돌 서른 개', '돌의 무게로 서로를 붙잡아 돔을 버팁니다'), cap('천개석', '마지막 연꽃 돌이 하늘을 닫습니다'), cap('전실에서 주실로', '금강역사와 사천왕을 지나 부처를 만나는 길'), cap('벽의 부조', '십일면관음과 열 명의 제자'), cap('본존불', '고요히 숙인 얼굴, 촘촘히 말린 나발')]
for i, f in enumerate(T): layer(f, i == 0).save(f'{sys.argv[1]}/title_{i}.png')
