"""
Funcoes vectoriais partilhadas por animacao_cairo.py e frame_1947.py.
Nao importa nenhum dos dois (animacao_cairo corre o pipeline todo ao importar).

As funcoes mask_to_polys* precisam do recorte e da escala do mapa; recebem-nos
em `geo` = (rmin, rmax, cmin, cmax, scale_x, scale_y).
"""
import numpy as np
import cairo
import cv2
from shapely.geometry import Polygon, MultiPolygon
from shapely.ops import unary_union
from scipy.ndimage import gaussian_filter
from scipy.interpolate import splprep, splev


def smooth_ring(coords):
    pts = np.array(coords)
    if len(pts) < 6:
        return pts
    if np.allclose(pts[0], pts[-1]):
        pts = pts[:-1]
    if len(pts) < 6:
        return np.vstack([pts, pts[0:1]])
    perim = np.sum(np.sqrt(np.sum(np.diff(pts, axis=0)**2, axis=1)))
    n = max(20, min(200, int(perim / 3)))
    s = max(0, len(pts) * 0.5)
    try:
        tck, u = splprep([pts[:, 0], pts[:, 1]], s=s, per=True, k=3)
        x, y = splev(np.linspace(0, 1, n), tck)
        r = np.column_stack([x, y])
        return np.vstack([r, r[0:1]])
    except Exception:
        return np.vstack([pts, pts[0:1]])


def smooth_ring_light(coords):
    pts = np.array(coords)
    if len(pts) < 6:
        return pts
    if np.allclose(pts[0], pts[-1]):
        pts = pts[:-1]
    if len(pts) < 6:
        return np.vstack([pts, pts[0:1]])
    perim = np.sum(np.sqrt(np.sum(np.diff(pts, axis=0)**2, axis=1)))
    n = max(20, min(300, int(perim / 2)))
    s = max(0, len(pts) * 0.05)
    try:
        tck, u = splprep([pts[:, 0], pts[:, 1]], s=s, per=True, k=3)
        x, y = splev(np.linspace(0, 1, n), tck)
        r = np.column_stack([x, y])
        return np.vstack([r, r[0:1]])
    except Exception:
        return np.vstack([pts, pts[0:1]])


def mask_to_polys(mask, geo, stol=1.5):
    rmin, rmax, cmin, cmax, scale_x, scale_y = geo
    cr = mask[rmin:rmax, cmin:cmax].astype(np.float32)
    cr = gaussian_filter(cr, sigma=1.0)
    b = (cr > 0.35).astype(np.uint8) * 255
    cs, hi = cv2.findContours(b, cv2.RETR_CCOMP, cv2.CHAIN_APPROX_SIMPLE)
    if not cs or hi is None:
        return MultiPolygon()
    hi = hi[0]
    polys = []
    for i, c in enumerate(cs):
        if hi[i][3] != -1 or len(c) < 4:
            continue
        p = c.squeeze().astype(np.float64)
        if p.ndim != 2 or p.shape[0] < 4:
            continue
        p[:, 0] *= scale_x
        p[:, 1] *= scale_y
        hs = []
        ch = hi[i][2]
        while ch != -1:
            h = cs[ch].squeeze().astype(np.float64)
            if h.ndim == 2 and h.shape[0] >= 4:
                h[:, 0] *= scale_x
                h[:, 1] *= scale_y
                hs.append(h.tolist())
            ch = hi[ch][0]
        try:
            pg = Polygon(p.tolist(), hs)
            if pg.is_valid and pg.area > 10:
                pg = pg.simplify(stol, preserve_topology=True)
                if not pg.is_empty:
                    polys.append(pg)
        except Exception:
            continue
    if not polys:
        return MultiPolygon()
    m = unary_union(polys)
    if isinstance(m, Polygon):
        m = MultiPolygon([m])
    elif not isinstance(m, MultiPolygon):
        return MultiPolygon()
    return m


def mask_to_polys_upscale(mask, geo, stol=1.5, upscale=8, sigma=None):
    rmin, rmax, cmin, cmax, scale_x, scale_y = geo
    cr = mask[rmin:rmax, cmin:cmax].astype(np.uint8)
    up = cv2.resize(cr, (cr.shape[1] * upscale, cr.shape[0] * upscale),
                    interpolation=cv2.INTER_NEAREST)
    if sigma is None:
        sigma = upscale * 0.3
    up_f = gaussian_filter(up.astype(np.float32), sigma=sigma)
    binary = (up_f > 0.4).astype(np.uint8) * 255
    contours, hier = cv2.findContours(binary, cv2.RETR_CCOMP,
                                      cv2.CHAIN_APPROX_SIMPLE)
    if not contours or hier is None:
        return MultiPolygon()
    hier = hier[0]
    polys = []
    asx = scale_x / upscale
    asy = scale_y / upscale
    for i, cnt in enumerate(contours):
        if hier[i][3] != -1 or len(cnt) < 4:
            continue
        pts = cnt.squeeze().astype(np.float64)
        if pts.ndim != 2 or pts.shape[0] < 4:
            continue
        pts[:, 0] *= asx
        pts[:, 1] *= asy
        holes = []
        ch = hier[i][2]
        while ch != -1:
            h = contours[ch].squeeze().astype(np.float64)
            if h.ndim == 2 and h.shape[0] >= 4:
                h[:, 0] *= asx
                h[:, 1] *= asy
                holes.append(h.tolist())
            ch = hier[ch][0]
        try:
            pg = Polygon(pts.tolist(), holes)
            if pg.is_valid and pg.area > 5:
                pg = pg.simplify(stol, preserve_topology=True)
                if not pg.is_empty:
                    polys.append(pg)
        except Exception:
            continue
    return MultiPolygon(polys) if polys else MultiPolygon()


def draw_sp(ctx, poly):
    if poly.is_empty:
        return
    se = smooth_ring(list(poly.exterior.coords))
    if len(se) < 3:
        return
    ctx.move_to(se[0][0], se[0][1])
    for x, y in se[1:]:
        ctx.line_to(x, y)
    ctx.close_path()
    for hole in poly.interiors:
        sh = smooth_ring(list(hole.coords))
        if len(sh) < 3:
            continue
        ctx.move_to(sh[0][0], sh[0][1])
        for x, y in sh[1:]:
            ctx.line_to(x, y)
        ctx.close_path()


def draw_sp_light(ctx, poly):
    if poly.is_empty:
        return
    se = smooth_ring_light(list(poly.exterior.coords))
    if len(se) < 3:
        return
    ctx.move_to(se[0][0], se[0][1])
    for x, y in se[1:]:
        ctx.line_to(x, y)
    ctx.close_path()
    for hole in poly.interiors:
        sh = smooth_ring_light(list(hole.coords))
        if len(sh) < 3:
            continue
        ctx.move_to(sh[0][0], sh[0][1])
        for x, y in sh[1:]:
            ctx.line_to(x, y)
        ctx.close_path()


def stroke_mp(ctx, mp, color, lw):
    ctx.set_source_rgb(color[0] / 255, color[1] / 255, color[2] / 255)
    ctx.set_line_width(lw)
    ctx.set_line_join(cairo.LINE_JOIN_ROUND)
    for p in (list(mp.geoms) if hasattr(mp, 'geoms') else [mp]):
        if p.is_empty:
            continue
        se = smooth_ring(list(p.exterior.coords))
        if len(se) < 3:
            continue
        ctx.move_to(se[0][0], se[0][1])
        for x, y in se[1:]:
            ctx.line_to(x, y)
        ctx.close_path()
    ctx.stroke()
