# -*- coding: utf-8 -*-
"""生成程序自己的图标 assets/app.ico / app.png（一个被「抠」掉一口的方块）。"""
import os

from PIL import Image, ImageDraw

HERE = os.path.dirname(os.path.abspath(__file__))
ASSETS = os.path.join(os.path.dirname(HERE), 'assets')


def rounded_mask(size, radius):
    mask = Image.new('L', (size, size), 0)
    ImageDraw.Draw(mask).rounded_rectangle([0, 0, size - 1, size - 1], radius=radius, fill=255)
    return mask


def main():
    os.makedirs(ASSETS, exist_ok=True)
    S = 1024
    img = Image.new('RGBA', (S, S), (0, 0, 0, 0))
    grad = Image.new('RGB', (S, S))
    d = ImageDraw.Draw(grad)
    for y in range(S):
        t = y / float(S)
        c = (int(48 + 60 * t), int(96 + 74 * t), int(232 + 20 * t))
        d.line([(0, y), (S, y)], fill=c)
    d2 = ImageDraw.Draw(grad)
    d2.ellipse([int(S * 0.15), int(S * -0.25), int(S * 0.95), int(S * 0.75)], fill=(96, 176, 255))

    img.paste(grad, (0, 0), rounded_mask(S, int(S * 0.22)))

    # 右上角抠掉一块，示意「去背景」
    bite = Image.new('L', (S, S), 0)
    ImageDraw.Draw(bite).ellipse([int(S * 0.72), int(S * -0.06), int(S * 1.06), int(S * 0.30)], fill=255)
    img.putalpha(Image.composite(Image.new('L', (S, S), 0), img.getchannel('A'), bite))

    d3 = ImageDraw.Draw(img)
    # 一道剪刀般的斜杠
    d3.line([(int(S * 0.22), int(S * 0.80)), (int(S * 0.66), int(S * 0.22))],
            fill=(255, 255, 255, 255), width=int(S * 0.075))
    d3.ellipse([int(S * 0.17), int(S * 0.71), int(S * 0.31), int(S * 0.85)], outline=(255, 255, 255, 255),
               width=int(S * 0.055))
    d3.ellipse([int(S * 0.58), int(S * 0.13), int(S * 0.72), int(S * 0.27)], outline=(255, 255, 255, 255),
               width=int(S * 0.055))

    img.resize((256, 256), Image.LANCZOS).save(os.path.join(ASSETS, 'app.png'), 'PNG')
    img.save(os.path.join(ASSETS, 'app.ico'), 'ICO',
             sizes=[(16, 16), (24, 24), (32, 32), (48, 48), (64, 64), (128, 128), (256, 256)])
    print('已生成', ASSETS)


if __name__ == '__main__':
    main()
