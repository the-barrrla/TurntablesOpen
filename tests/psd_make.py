"""PSD для проверок — такой, каким его пишет Фотошоп: слои с прозрачностью, папки, маски, эффекты, живой текст и сведённая картинка.
Буквы рисует Pillow, описание текста (шрифт, размер, поворот, изгиб) — как в настоящем файле."""
import io
import math
import warnings

import numpy as np
from PIL import Image, ImageDraw, ImageFont
from psd_tools import PSDImage
from psd_tools.constants import BlendMode, Tag
from psd_tools.psd.descriptor import Bool, Descriptor, DescriptorBlock, DescriptorBlock2, Double, Enumerated, RawData, String, UnitFloat
from psd_tools.psd.tagged_blocks import TaggedBlock, TypeToolObjectSetting
from psd_tools.terminology import Unit

warnings.filterwarnings("ignore", category=DeprecationWarning)


def font(name, size):
    for n in (name, "arial.ttf", "DejaVuSans.ttf"):
        try:
            return ImageFont.truetype(n, size)
        except OSError:
            continue
    raise SystemExit("нет ни одного шрифта с русскими буквами")


def shop(la):
    """Прозрачность — каналом слоя, как у Фотошопа: библиотека кладёт её маской."""
    rec, ch = la.low_level, la._channels
    ids = [int(c.id) for c in rec.channel_info]
    if -2 in ids:
        i, j = ids.index(-1), ids.index(-2)
        ch[i], rec.channel_info[i].length, rec.mask_data = ch[j], rec.channel_info[j].length, None
        del ch[j], rec.channel_info[j]
    return la


def layer(psd, im, name, left=0, top=0, mode=BlendMode.NORMAL):
    psd.create_pixel_layer(im, name, top=top, left=left, blend_mode=mode)
    return shop(psd[-1])


def engine(text, ps, size, kind, **st):
    s = lambda v: b"(\xfe\xff" + v.encode("utf-16-be").replace(b"\\", b"\\\\").replace(b"(", b"\\(").replace(b")", b"\\)") + b")"
    look = {"Font": 0, "FontSize": f"{size:.4f}", "AutoLeading": "true", "Leading": "0.0", "FauxBold": "false", "FauxItalic": "false", "FontCaps": 0, "VerticalScale": "1.0", "HorizontalScale": "1.0", "Tracking": 0, **st}
    n, look = str(len(text) + 1).encode(), "\n".join(f"/{k} {v}" for k, v in look.items()).encode()
    d = lambda *q: b"<<\n" + b"\n".join(q) + b"\n>>"
    return b"\n\n" + d(
        b"/EngineDict", d(b"/Editor", d(b"/Text " + s(text + "\r")),
                          b"/ParagraphRun", d(b"/RunArray [", d(b"/ParagraphSheet", d(b"/DefaultStyleSheet 0", b"/Properties", d(b"/Justification 0"))), b"]", b"/RunLengthArray [ " + n + b" ]"),
                          b"/StyleRun", d(b"/RunArray [", d(b"/StyleSheet", d(b"/StyleSheetData", d(look))), b"]", b"/RunLengthArray [ " + n + b" ]"),
                          b"/Rendered", d(b"/Version 1", b"/Shapes", d(b"/WritingDirection 0", b"/Children [", d(b"/ShapeType %d" % kind, b"/Procession 0", b"/Cookie", d(b"/Photoshop", d(b"/ShapeType %d" % kind))), b"]"))),
        b"/ResourceDict", d(b"/FontSet [", d(b"/Name " + s(ps), b"/Script 0", b"/FontType 0", b"/Synthetic 0"), b"]",
                            b"/StyleSheetSet [", d(b"/Name " + s("Normal RGB"), b"/StyleSheetData", d(b"/Font 0", b"/FontSize 12.0")), b"]", b"/TheNormalStyleSheet 0"))


def text(psd, words, size, at, ttf="arial.ttf", ps="ArialMT", angle=0, color=(43, 27, 12), bend=0, box=0, scale=1.0, **st):
    """Живой текст. at — начало первой строки по основанию букв; bend — дуга в градусах; box — ширина абзаца; scale — растянут рамкой."""
    f, px = font(ttf, round(size * scale * 4)), size * scale
    wide, lead, lines = lambda v: f.getlength(v) / 4, 1.2 * px, []
    for par in words.split("\r"):
        cur = ""
        for w in par.split(" ") if box else ():
            cur, was = (cur + " " + w).strip(), cur
            if was and wide(cur) > box:
                lines.append(was)
                cur = w
        lines.append(cur if box else par)
    R = int(math.hypot(max(map(wide, lines)), lead * len(lines) + px) + px * 3)
    im = Image.new("L", (R * 2, R * 2), 0)
    for i, line in enumerate(lines):
        if bend:
            L, half, run, up = wide(line), math.radians(abs(bend)) / 2, 0, 1 if bend > 0 else -1
            rad = L / half / 2
            for ch in line:
                t, k = (run + wide(ch) / 2 - L / 2) / rad, int(px * 12)
                run += wide(ch)
                g = Image.new("L", (k, k), 0)
                ImageDraw.Draw(g).text((k / 2, k / 2), ch, font=f, fill=255, anchor="ms")
                g = g.rotate(-math.degrees(t) * up, Image.BICUBIC).resize((k // 4, k // 4), Image.LANCZOS)
                im.paste(255, (int(R + L / 2 + rad * math.sin(t) - k / 8), int(R + up * (rad - rad * math.cos(t)) - k / 8)), g)
        elif line:
            g = Image.new("L", (int(f.getlength(line)) + 40, int(px * 8)), 0)
            ImageDraw.Draw(g).text((20, px * 5), line, font=f, fill=255, anchor="ls")
            im.paste(255, (int(R - 5), int(R + i * lead - px * 1.25)), g.resize((g.width // 4, g.height // 4), Image.LANCZOS))
    if angle:
        im = im.rotate(-angle, Image.BICUBIC, center=(R, R))
    b = im.getbbox()
    im = im.crop(b)
    la = layer(psd, Image.merge("RGBA", [Image.new("L", im.size, v) for v in color] + [im]), words[:20].replace("\r", " "), int(at[0]) - R + b[0], int(at[1]) - R + b[1])
    c, s = math.cos(math.radians(angle)) * scale, math.sin(math.radians(angle)) * scale
    data, warp = DescriptorBlock(classID=b"TxLr"), DescriptorBlock(classID=b"warp")
    data[b"Txt "], data[b"EngineData"] = String(words + "\0"), RawData(engine(words, ps, size, 1 if box else 0, **st))
    warp[b"warpStyle"], warp[b"warpValue"] = Enumerated(typeID=b"warpStyle", enum=b"warpArc" if bend else b"warpNone"), Double(bend / 1.8)
    k = Tag.TYPE_TOOL_OBJECT_SETTING
    la.tagged_blocks[k] = TaggedBlock(key=k, data=TypeToolObjectSetting(version=1, transform=(c, s, -s, c, float(at[0]), float(at[1] - (px * .75 if box else 0))), text_version=50, text_data=data, warp_version=1, warp=warp))
    return la


def effect(la, kind, size, color=(0, 0, 0), distance=0, opacity=75):
    """Эффект слоя: FrFX — обводка снаружи, OrGl — свечение, DrSh — тень."""
    num, ink, e = lambda v, u=Unit.Pixels: UnitFloat(unit=u, value=float(v)), Descriptor(classID=b"RGBC"), Descriptor(classID=kind)
    for k, v in zip((b"Rd  ", b"Grn ", b"Bl  "), color):
        ink[k] = Double(float(v))
    e[b"enab"], e[b"Md  "], e[b"Clr "], e[b"Opct"] = Bool(True), Enumerated(typeID=b"BlnM", enum=b"Nrml"), ink, num(opacity, Unit.Percent)
    if kind == b"FrFX":
        e[b"Styl"], e[b"PntT"], e[b"Sz  "] = Enumerated(typeID=b"FStl", enum=b"OutF"), Enumerated(typeID=b"FrFl", enum=b"SClr"), num(size)
    else:
        e[b"Ckmt"], e[b"blur"], e[b"Nose"] = num(0), num(size), num(0, Unit.Percent)
    if kind == b"DrSh":
        e[b"uglg"], e[b"lagl"], e[b"Dstn"], e[b"layerConceals"] = Bool(False), num(120, Unit.Angle), num(distance), Bool(True)
    k = Tag.OBJECT_BASED_EFFECTS_LAYER_INFO
    if k not in la.tagged_blocks:
        fx = DescriptorBlock2(classID=b"null")
        fx[b"Scl "], fx[b"masterFXSwitch"] = num(100, Unit.Percent), Bool(True)
        la.tagged_blocks[k] = TaggedBlock(key=k, data=fx)
    la.tagged_blocks[k].data[kind] = e
    return la


def ground(psd, seed=1):
    """Земля, море, горы умножением и бумага поверх: по одной картинке не угадать, что было под буквами."""
    W, H = psd.size
    r = np.random.default_rng(seed)
    n = lambda k: np.asarray(Image.fromarray((r.random((H // k + 2, W // k + 2)) * 255).astype("uint8")).resize((W, H), Image.BICUBIC)).astype(float) / 255
    a, b, c = n(W // 6), n(W // 26), n(4)
    flat = lambda v, alpha: Image.fromarray(np.dstack([np.full((H, W, 3), v, "uint8"), alpha.clip(0, 255).astype("uint8")]))
    layer(psd, Image.fromarray(np.stack([120 + 60 * b + 20 * c, 150 + 40 * b + 20 * c, 80 + 30 * b + 20 * c], 2).clip(0, 255).astype("uint8")), "Земля")
    psd.create_pixel_layer(flat((70, 120, 160), ((a + b * .3) < .5) * 255.), "Море")                 # прозрачность маской: бывает и так
    layer(psd, flat((110, 90, 70), np.clip(b - .55, 0, 1) * 500), "Горы", mode=BlendMode.MULTIPLY)
    layer(psd, Image.fromarray(np.dstack([(200 + 55 * n(20)).astype("uint8")] * 3 + [np.full((H, W), 120, "uint8")])), "Бумага", mode=BlendMode.MULTIPLY)


def done(psd):
    """(файл, та же карта без единого текста) — сведённая картинка в файле такая, какой её сложил бы Фотошоп."""
    raw = io.BytesIO()
    psd.save(raw)
    look = lambda keep: PSDImage.open(io.BytesIO(raw.getvalue())).composite(layer_filter=lambda la: la.is_visible() and keep(la)).convert("RGB")
    out, doc = io.BytesIO(), PSDImage.open(io.BytesIO(raw.getvalue()))
    doc._record.image_data.set_data([c.tobytes() for c in look(lambda la: True).split()], doc._record.header)
    doc.save(out)
    return out.getvalue(), look(lambda la: la.kind != "type")


def world(W=1200, H=800):
    """Карта со всем, что встречается: (файл, она же без текстов)."""
    psd = PSDImage.new("RGB", (W, H))
    ground(psd)
    isle = Image.new("L", (W, H), 0)
    ImageDraw.Draw(isle).ellipse((560, 60, 1120, 420), fill=255)
    effect(layer(psd, Image.merge("RGBA", [Image.new("L", (W, H), v) for v in (214, 190, 130)] + [isle]), "Остров"), b"DrSh", 12, distance=8)
    text(psd, "Железные горы", 40, (120, 150))
    effect(text(psd, "Северный край", 26, (120, 420), angle=-15, scale=1.5, color=(150, 40, 30), ps="TrajanPro-Regular"), b"FrFX", 3, (255, 244, 216), opacity=100)
    text(psd, "Залив Туманов", 44, (700, 640), bend=70, color=(20, 60, 110), ps="Georgia-Italic", ttf="georgiai.ttf")
    a = effect(text(psd, "Остров Ветров", 40, (680, 200), color=(255, 240, 200), ps="Arial-BoldMT", ttf="arialbd.ttf"), b"DrSh", 6, distance=4)
    b = text(psd, "порт", 22, (900, 300), FontCaps=2)
    psd.create_group([a, b], "Остров").opacity = 200
    psd.create_group([text(psd, "Тайный лаз", 30, (300, 560))], "Секреты").visible = False
    text(psd, "Великая степь кочевых народов", 22, (120, 520), box=190)
    m = text(psd, "Под маской", 30, (300, 700))
    m.create_mask(Image.new("L", (m.width, m.height), 0), top=m.top, left=m.left)
    light = Image.new("RGBA", (W, H), (255, 200, 90, 0))
    ImageDraw.Draw(light).rectangle((760, 0, 960, H), fill=(255, 200, 90, 70))
    layer(psd, light, "Свет")
    return done(psd)
