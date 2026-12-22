"""Einblendungen ohne DaVinci (18.11.2026): Belegkarte mit Markern, B-Roll/Demo (Vollbild-Karte, Vollbild schlicht, Demo oben, 50/50 unten).

Baut die Bilder, die der Renderer (engine/render.py) über das Kamerabild legt. Nur ffmpeg, keine weitere Abhängigkeit.
Werte und Formeln stammen aus pipeline/12_build_visuals.py (card_geom, broll_frames, fit_card, build_overlay), damit beide Wege
dasselbe Bild liefern. Kalibrierung gegen den DaVinci-Export des Selbsttest-Reels: siehe KAL und engine/STAND.md.
"""
import hashlib, json, subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
import sys
sys.path.insert(0, str(ROOT / 'pipeline')); import plattform as _P; FFMPEG, FFPROBE = _P.ff('ffmpeg'), _P.ff('ffprobe')   # eine Stelle für alle Teile (pipeline/plattform.ff), ES_FFMPEG_DIR gilt überall
# Fusion-Werte -> Pixel. shadow_sigma: Fusion-Blur 52 entspricht einem Gauß mit Sigma 52 * Faktor (bei 1080 Breite).
KAL = {'shadow_sigma': 0.65, 'corner': 0.5}


def look_filter(lut, adjust=None, tag='x'):
    """Look (LUT) plus Farbregler als Filterstück für ein rgb24-Bild; beginnt mit Komma oder ist leer.
    adjust: staerke 0..1 (wie stark der Look greift), helligkeit ±0,3, kontrast ±0,4, saettigung ±1, waerme ±1. tag macht die Zwischennamen eindeutig."""
    a = adjust or {}; st = float(a.get('staerke', 1)); out = ''
    if lut and st > 0.001:
        l3 = f"lut3d=file='{_esc(lut_pfad(lut))}':interp=tetrahedral"
        out += f',{l3}' if st >= 0.999 else f',split[lo{tag}][lg{tag}];[lg{tag}]{l3}[ll{tag}];[lo{tag}][ll{tag}]blend=all_mode=normal:all_opacity={st:.3f}'
    b, c, w, sa = (float(a.get(k, 0)) for k in ('helligkeit', 'kontrast', 'waerme', 'saettigung'))
    if abs(b) > 1e-4 or abs(c) > 1e-4 or abs(w) > 1e-4:
        k = lambda g: f"'clip(((val/255-0.5)*{1 + c:.4f}+0.5+{b:.4f})*{g:.4f}*255,0,255)'"
        out += f",lutrgb=r={k(1 + 0.12 * w)}:g={k(1 + 0.01 * w)}:b={k(1 - 0.12 * w)}"
    if abs(sa) > 1e-4:
        S = 1 + sa; lr, lg, lb = 0.2126, 0.7152, 0.0722; m = 1 - S
        out += (f',colorchannelmixer=rr={lr + (1 - lr) * S:.4f}:rg={lg * m:.4f}:rb={lb * m:.4f}:gr={lr * m:.4f}:gg={lg + (1 - lg) * S:.4f}:gb={lb * m:.4f}:br={lr * m:.4f}:bg={lg * m:.4f}:bb={lb + (1 - lb) * S:.4f}')
    return out


def _esc(p): return str(p).replace('\\', '/').replace(':', '\\:').replace("'", "\\'").replace(',', '\\,').replace('[', '\\[').replace(']', '\\]')


def lut_pfad(name):
    """Look-Datei finden: mitgelieferte Looks (assets/luts) oder eigene des Nutzers (eigene/looks)."""
    n = Path(str(name)).name; n = n if n.endswith('.cube') else n + '.cube'
    for d in (ROOT / 'assets' / 'luts', ROOT / 'eigene' / 'looks'):
        if (d / n).exists(): return d / n
    return ROOT / 'assets' / 'luts' / n


def ff(*a):
    subprocess.run([FFMPEG, '-v', 'error', '-y', *map(str, a)], check=True)


def size(p):
    st = json.loads(subprocess.run([FFPROBE, '-v', 'error', '-select_streams', 'v:0', '-show_entries', 'stream=width,height:stream_side_data=rotation', '-of', 'json', str(p)],
                                   capture_output=True, text=True, check=True).stdout)['streams'][0]
    w, h = st['width'], st['height']
    if any(abs(d.get('rotation', 0)) == 90 for d in st.get('side_data_list', [])): w, h = h, w
    return w, h


def ease(p, tangent):
    a1, a2, a3 = 3 * tangent, 3 - 9 * tangent, 6 * tangent - 2
    return f"(st(1,root({a1:.5f}*ld(0)+{a2:.5f}*ld(0)*ld(0)+{a3:.5f}*ld(0)*ld(0)*ld(0)-clip({p},0,1),1))*0+3*ld(1)*ld(1)-2*ld(1)*ld(1)*ld(1))"


def esc(p):
    return str(p).replace('\\', '/').replace(':', '\\:').replace("'", "\\'").replace(',', '\\,').replace('[', '\\[').replace(']', '\\]')


def rounded(path, w, h, r):
    """Graubild w x h: weißes Rechteck mit runden Ecken (Radius r), Kante geglättet."""
    r = max(0.0, min(r, w / 2, h / 2))
    ff('-f', 'lavfi', '-i', f'color=black:s={w}x{h},format=gray', '-vf',
       f"geq=lum='255*clip({r}+0.5-hypot(max(0,max({r}-X-0.5,X+0.5-({w}-{r}))),max(0,max({r}-Y-0.5,Y+0.5-({h}-{r})))),0,1)'", '-frames:v', '1', path)


def fit_card(width, y, aw, ah, x, BW, BH, SZ):
    """Wie pipeline/12 fit_card: Karte von den Rändern fernhalten (Breite in Bildbreiten, y = Mitte, 0 = unten)."""
    (SX0, SX1), (SY0, SY1) = SZ['box_px']['x'], SZ['box_px']['y']; notes = []; maxw = 2 * min(x * BW - SX0, SX1 - x * BW) / BW
    if width > maxw: notes.append(f'Breite {width:.2f} -> {maxw:.2f}'); width = maxw
    hpx = ah * width * BW / aw
    if hpx > SY1 - SY0:
        w2 = width * (SY1 - SY0) / hpx; notes.append(f'Höhe {hpx:.0f} px -> Breite {w2:.2f}'); width = w2; hpx = ah * width * BW / aw
    top = (1 - y) * BH - hpx / 2
    if top < SY0 or top + hpx > SY1:
        top2 = min(max(top, SY0), SY1 - hpx); y2 = 1 - (top2 + hpx / 2) / BH; notes.append(f'Lage y {y:.3f} -> {y2:.3f}'); y = y2
    return width, y, notes


def card_layer(derived, src, card, markers, dur, fps, W, H, BW, BH, SZ, CARD, MARK, radius=None):
    """Belegkarte mit Schatten und Markern als Bild(folge) in Kartengröße plus Rand.
    markers: [{'rect_src': [x0, y0, x1, y1], 'grow': [f0, f1] | None}] (None = steht schon). Zeiten in Frames ab Take-Anfang.
    Liefert dict: file (PNG oder Folge f-%04d.png), seq (bool), x/y (Lage der Ebene im Bild, oben links), box_px (Karte im 1080er Raum), notes."""
    K = W / BW; sw, sh_ = size(src); crop = card.get('crop')
    if crop: sw, sh_ = crop[2] - crop[0], crop[3] - crop[1]
    cx = card.get('x', CARD.get('default_x', .5))
    width, y, notes = fit_card(card.get('width', CARD.get('default_width', .83)), card.get('y', CARD.get('default_y', .255)), sw, sh_, cx, BW, BH, SZ)
    cw = round(width * W / 2) * 2; ch = round(sh_ * cw / sw / 2) * 2; s = cw / sw; hn = ch / H
    rad = (radius if radius is not None else CARD['corner_radius'] if hn > .25 else CARD['corner_radius_small']) * min(cw, ch) * KAL['corner']
    S = CARD['shadow']; sig = S['blur'] * K * KAL['shadow_sigma']; ox, oy = round(S['offset_px'][0] * K), round(S['offset_px'][1] * K)
    P = int(3 * sig) + max(abs(ox), abs(oy)) + 2; P += P % 2; lw, lh = cw + 2 * P, ch + 2 * P
    mk = []
    for m in markers:
        x0, y0, x1, y1 = m['rect_src']; mx, my = round(x0 * s), round(y0 * s); bw, bh = max(2, round((x1 - x0) * s)), max(2, round((y1 - y0) * s))
        mx, my = max(0, min(mx, cw - bw)), max(0, min(my, ch - bh)); mk.append({'x': mx, 'y': my, 'w': bw, 'h': bh, 'grow': m.get('grow')})
    anim = any(m['grow'] for m in mk)
    key = hashlib.sha1(json.dumps([str(src), Path(src).stat().st_mtime_ns, crop, cw, ch, rad, S, mk, dur if anim else 0, MARK, KAL, str(fps), CARD.get('entry_tangent')]).encode()).hexdigest()[:10]
    d = derived / f'engine-karte-{Path(src).stem}-{key}'; out = d / ('f-%04d.png' if anim else 'karte.png'); done = d / 'fertig'
    hx = sh_ * width * BW / sw / BH   # ungerundet, wie im alten Weg protokolliert
    geo = {'file': str(out), 'seq': anim, 'x': round(cx * W - cw / 2) - P, 'y': round((1 - y) * H - ch / 2) - P, 'notes': notes,
           'box_px': [round(cx * BW - width * BW / 2), round((1 - y) * BH - hx * BH / 2), round(cx * BW + width * BW / 2), round((1 - y) * BH + hx * BH / 2)]}
    if done.exists():
        return geo
    d.mkdir(parents=True, exist_ok=True); cm = d / '_maske.png'; rounded(cm, cw, ch, rad)
    img = ['-loop', '1', '-framerate', str(fps)]; inputs = [*img, '-i', src, *img, '-i', cm]; g = []
    pre = (f'crop={crop[2] - crop[0]}:{crop[3] - crop[1]}:{crop[0]}:{crop[1]},' if crop else '') + f'scale={cw}:{ch}:flags=lanczos,format=rgb24'
    g.append(f"[0:v]{pre},split={len(mk) + 1}[k0]" + ''.join(f'[q{i}]' for i in range(len(mk))))
    a, col = MARK['alpha'], MARK['color']; fac = [min(1, 1 - a + c) for c in col]; tg = CARD.get('entry_tangent', .45)   # Fusion-Merge „Multiply“: Hintergrund * (Farbe + 1 - Alpha), am Export nachgemessen
    for i, m in enumerate(mk):
        mm = d / f'_marker{i}.png'; rounded(mm, m['w'], m['h'], .25 * min(m['w'], m['h']) * KAL['corner']); inputs += [*img, '-i', mm]
        wexp = f"{m['w']}*{ease(f'((n-{m['grow'][0]})/{m['grow'][1] - m['grow'][0]})', tg)}" if m['grow'] else str(m['w'])
        g.append(f"[q{i}]crop={m['w']}:{m['h']}:{m['x']}:{m['y']},colorchannelmixer=rr={fac[0]:.4f}:gg={fac[1]:.4f}:bb={fac[2]:.4f}[p{i}]")
        g.append(f"[{i + 2}:v]format=gray,split[ma{i}][mb{i}];[mb{i}]pad={2 * m['w']}:{m['h']}:0:0:black,crop={m['w']}:{m['h']}:x='{m['w']}-({wexp})':y=0[rv{i}];"
                 f"[ma{i}][rv{i}]blend=all_mode=multiply[al{i}];[p{i}][al{i}]alphamerge[pm{i}];[k{i}][pm{i}]overlay={m['x']}:{m['y']}:format=auto,format=rgb24[k{i + 1}]")
    g.append(f"[1:v]format=gray,split[c1][c2];[k{len(mk)}][c1]alphamerge[fg]")
    g.append(f"[c2]pad={lw}:{lh}:{P + ox}:{P + oy}:black,gblur=sigma={sig:.2f},lutyuv=y='val*{S['alpha']}'[sa];color=black:s={lw}x{lh}:r={fps},format=rgb24[sc];[sc][sa]alphamerge[sh]")
    g.append(f"[sh][fg]overlay={P}:{P}:format=auto,format=rgba[o]")
    (d / '_graph.txt').write_text(';\n'.join(g))
    ff(*inputs, '-/filter_complex', d / '_graph.txt', '-map', '[o]', '-frames:v', dur if anim else 1, '-start_number', '0', out)
    done.write_text(json.dumps(geo)); return geo


def card_geom(src, W, H, K, L):
    """Einspieler-Karte: Video so groß wie möglich mit Rand und runden Ecken. (x, y, w, h, radius) in Timeline-Pixeln (wie pipeline/12)."""
    m = round(L.get('margin_px', 40) * K); r = round(L.get('radius_px', 32) * K); sw, sh = size(src)
    s = min((W - 2 * m) / sw, (H - 2 * m) / sh); w, h = round(sw * s / 2) * 2, round(sh * s / 2) * 2
    return (W - w) // 2, (H - h) // 2, w, h, r


def broll_caption_center(src, br, W, H, BW, BH, K, LAYOUTS, CAP, SZ):
    """Wo die Caption bei B-Roll steht (wie pipeline/12 cap_center). Liefert [x, y] mit y von unten."""
    lay = br.get('layout', 'full'); L = LAYOUTS.get('full', {})
    if lay == 'full' and L.get('style', 'card') == 'card':
        x, y, w, h, r = card_geom(src, W, H, K, L); cy = (y + h + L.get('caption_gap_px', 70) * K + CAP['size_px_at_1080'] * K * 0.6) / K
        if cy + 60 <= SZ['box_px']['y'][1]: return [0.5, 1 - cy / BH]
    return LAYOUTS.get(lay, {}).get('caption_center', CAP['center'])


def broll_frames(derived, src, br, n, fps_frac, W, H, BW, LAYOUTS, lut=None):
    """B-Roll/Demo als PNG-Folge in Timeline-Größe über den ganzen Take (wie pipeline/12 broll_frames, gleicher Ordnername:
    vorhandene Folgen aus dem alten Weg werden wiederverwendet). Liefert den Pfad f-%04d.png.
    Unschärfe seit 19.11.2026 mit gblur statt boxblur (boxblur gibt es nur unter GPL): Gauß mit Sigma r + 0,5 entspricht drei Box-Durchgängen mit Radius r."""
    K = W / BW; lay = br.get('layout', 'full'); d = derived / f"broll-{Path(br['file']).stem}-{br.get('src_in_s', 0)}-{lay}-{n}-{W}"; last = d / f'f-{n - 1:04d}.png'
    if last.exists():
        return d / 'f-%04d.png'
    d.mkdir(parents=True, exist_ok=True); ss = str(br.get('src_in_s', 0))
    if lay == 'full' and LAYOUTS.get('full', {}).get('style', 'card') == 'card':
        x, y, w, h, r = card_geom(src, W, H, K, LAYOUTS['full']); dim = LAYOUTS['full'].get('background_dim', 0.28); mask, shadow = d / '_mask.png', d / '_shadow.png'
        ff('-f', 'lavfi', '-i', f'color=black:s={w}x{h},format=gray', '-vf',
           f"geq=lum='255*lte(hypot(max(0,max({r}-X,X-({w}-1-{r}))),max(0,max({r}-Y,Y-({h}-1-{r})))),{r})'", '-frames:v', '1', mask)
        ff('-i', mask, '-filter_complex', f"[0]format=gray,pad={W}:{H}:{x}:{y + round(22 * K)}:black,gblur=sigma={round(35 * K) + 0.5},lutyuv=y='val*0.78'[a];color=black:s={W}x{H},format=rgba[c];[c][a]alphamerge",
           '-frames:v', '1', shadow)
        ff('-ss', ss, '-i', src, '-i', mask, '-loop', '1', '-i', shadow, '-an', '-filter_complex',
           f'[0:v]fps={fps_frac},tpad=stop_mode=clone:stop=-1,split[s1][s2];'
           f'[s1]scale={W}:{H}:force_original_aspect_ratio=increase,crop={W}:{H},gblur=sigma={round(30 * K) + 0.5},colorchannelmixer=rr={dim}:gg={dim}:bb={dim},format=rgba[bg];'
           f'[bg][2]overlay=0:0[bs];[s2]scale={w}:{h}:flags=lanczos,format=rgba[v];[1]format=gray[mm];[v][mm]alphamerge[fg];[bs][fg]overlay={x}:{y},format=rgba',
           '-frames:v', n, '-start_number', '0', d / 'f-%04d.png')
        mask.unlink(); shadow.unlink(); return d / 'f-%04d.png'
    if lay == 'split_top':
        hh = round(H * LAYOUTS['split_top']['demo_height'] / 2) * 2
        vf = f'scale={W}:{hh}:force_original_aspect_ratio=increase,crop={W}:{hh},format=rgba,pad={W}:{H}:0:0:color=black@0'
    elif lay == 'split':   # 50/50: Stock in der unteren Hälfte, Look mit reduzierter Stärke eingebacken
        hh = H // 2; mix = LAYOUTS.get('split', {}).get('stock_look_strength', 0.625)
        look = f"split[o][g];[g]lut3d=file='{esc(lut)}'[l];[o][l]blend=all_mode=normal:all_opacity={mix}," if mix > 0 and lut else ''
        vf = f'scale={W}:{hh}:force_original_aspect_ratio=increase,crop={W}:{hh},{look}format=rgba,pad={W}:{H}:0:{hh}:color=black@0'
    else:
        vf = f"scale={W}:{H}:force_original_aspect_ratio=decrease,pad={W}:{H}:(ow-iw)/2:(oh-ih)/2:color={LAYOUTS.get('full', {}).get('background', 'black')}"
    ff('-ss', ss, '-i', src, '-an', '-frames:v', n, '-vf', f'fps={fps_frac},tpad=stop_mode=clone:stop=-1,{vf},format=rgba', '-start_number', '0', d / 'f-%04d.png')
    return d / 'f-%04d.png'


def transition(name, fps_frac, w, h, out_dir):
    """Transition-Clip (auf Schwarz, wird im Modus Screen über den Schnitt gelegt) auf Framerate und Größe des Reels umdeuten
    (wie pipeline/transitions.make). Mitgeliefert: assets/transitions, eigene: eigene/transitions. Liefert (pfad, peak_frame, frames)."""
    from fractions import Fraction
    files = {}
    for d in (ROOT / 'assets' / 'transitions', ROOT / 'eigene' / 'transitions'):   # eigene überschreiben gleichnamige mitgelieferte
        if d.exists(): files.update({p.stem: p for p in sorted(d.glob('*')) if p.suffix.lower() in ('.mov', '.mp4')})
    if name not in files: raise SystemExit(f'Transition {name!r} unbekannt. Vorhanden: {sorted(files)}')
    src = files[name]; fps = str(Fraction(fps_frac)); out = Path(out_dir); out.mkdir(parents=True, exist_ok=True); dst = out / f'{name}-{w}x{h}-{fps.replace("/", "_")}.mov'
    if not dst.exists() or dst.stat().st_mtime < src.stat().st_mtime:
        ff('-r', fps, '-i', src, '-an', '-vf', f'scale={w}:{h}:force_original_aspect_ratio=increase:flags=lanczos,crop={w}:{h}', '-c:v', 'prores_ks', '-profile:v', '3', '-pix_fmt', 'yuv422p10le', dst)
    r = subprocess.run([FFPROBE, '-v', 'error', '-f', 'lavfi', '-i', f"movie='{esc(dst)}',signalstats", '-show_entries', 'frame_tags=lavfi.signalstats.YAVG', '-of', 'csv=p=0'], capture_output=True, text=True)
    ys = [float(x) for x in r.stdout.replace(',', ' ').split() if x.strip()]; pk = max(range(len(ys)), key=ys.__getitem__) if ys else 0
    pj = src.parent / 'peaks.json'; peaks = json.loads(pj.read_text()) if pj.exists() else {}
    return dst, int(peaks.get(src.name, pk)), len(ys)


SAFE_QUER = {'box_px': {'x': [96, 1824], 'y': [54, 1010]}, 'caption_max_width_px': 1500, 'glass_word_max_width_px': 1500, 'title_char_em': 0.36, 'title_half_height_em': 0.29}
SAFE_QUADRAT = {'box_px': {'x': [60, 1020], 'y': [60, 1020]}, 'caption_max_width_px': 900, 'glass_word_max_width_px': 900, 'title_char_em': 0.36, 'title_half_height_em': 0.29}


def rahmen(cfg, first_clip, style, fixed):
    """Format und Maße eines Videos (wie pipeline/common: Reel.base, reel_size, safe_zone, style_for).
    Liefert dict: quer, BW/BH (Koordinatenraum der Stilwerte: 1080x1920 hoch, 1920x1080 quer), W/H (Arbeits- und Exportgröße), SZ (Randschutz), STYLE.
    Im Querformat gelten zusätzlich die Werte aus style-profile.json -> quer (Captions unten, Karten neben dem Sprecher, kleinere Titel)."""
    fmt = str(cfg.get('format', 'hoch')).lower(); sw, sh = size(first_clip)
    if str(cfg.get('width', 'auto')).isdigit():
        W, H = int(cfg['width']), int(cfg.get('height', 1920)); quer = W > H; quadrat = W == H
    else:
        quadrat = fmt == 'quadrat'; quer = not quadrat and (fmt == 'quer' or (fmt == 'auto' and sw > sh)); W, H = (2160, 3840) if min(sw, sh) >= 2160 else (1080, 1920)
        if quer: W, H = H, W
        if quadrat: H = W
    block = 'quadrat' if quadrat else 'quer' if quer else None   # 1:1 (seit 1.3): eigener Koordinatenraum 1080 x 1080 und eigener Block im Stilprofil, wie beim Querformat
    if block:
        def merge(a, b):
            return {**a, **{k: merge(a[k], v) if isinstance(v, dict) and isinstance(a.get(k), dict) else v for k, v in b.items() if not k.startswith('_')}}
        over = style.get(block) or json.loads((ROOT / 'config' / 'style-profile.template.json').read_text()).get(block, {}); style = merge(style, over)
    return {'quer': quer, 'quadrat': quadrat, 'BW': 1920 if quer else 1080, 'BH': 1080 if quer or quadrat else 1920, 'W': W, 'H': H, 'STYLE': style,
            'SZ': fixed.get('safe_zone_1x1', SAFE_QUADRAT) if quadrat else fixed.get('safe_zone_16x9', SAFE_QUER) if quer else fixed['safe_zone_9x16']}
