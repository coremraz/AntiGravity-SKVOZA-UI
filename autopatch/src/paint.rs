// Native owner-drawn buttons retain tab order, accessible names and keyboard activation.
use super::{panel::*, tr};
use std::ptr::null_mut;
use windows_sys::{
    core::w,
    Win32::{
        Foundation::RECT,
        Graphics::{Gdi::*, GdiPlus::*},
        UI::Controls::*,
    },
};

const BG: u32 = 0x141517;
const INK: u32 = 0xf5f6fa;
const SOFT: u32 = 0xb1b5be;
const LINE: u32 = 0x303237;
const BLUE: u32 = 0xa7c7ff;
const DARK: u32 = 0x10213c;
const GOOD: u32 = 0x72d9ab;
const AMBER: u32 = 0xffc073;
const DIM: u32 = 0x8b929e;

fn bgr(rgb: u32) -> u32 {
    (rgb & 255) << 16 | (rgb & 0xff00) | rgb >> 16
}
struct Canvas {
    dc: HDC,
    dpi: u32,
}
impl Canvas {
    #[allow(clippy::too_many_arguments)] // DrawText bounds, type and colour in logical pixels.
    unsafe fn text(
        &self,
        value: &str,
        x: i32,
        y: i32,
        width: i32,
        height: i32,
        size: i32,
        weight: i32,
        color: u32,
        center: bool,
    ) -> i32 {
        let d = self.dpi;
        let font = CreateFontW(
            -px(size, d),
            0,
            0,
            0,
            weight,
            0,
            0,
            0,
            DEFAULT_CHARSET as u32,
            0,
            0,
            CLEARTYPE_QUALITY as u32,
            0,
            w!("Segoe UI"),
        );
        let old = SelectObject(self.dc, font);
        SetBkMode(self.dc, TRANSPARENT as i32);
        SetTextColor(self.dc, bgr(color));
        let mut r = RECT {
            left: px(x, d),
            top: px(y, d),
            right: px(x + width, d),
            bottom: px(y + height, d),
        };
        let utf = wide(value);
        let flags = DT_SINGLELINE
            | DT_VCENTER
            | DT_NOPREFIX
            | DT_END_ELLIPSIS
            | if center { DT_CENTER } else { DT_LEFT };
        DrawTextW(self.dc, utf.as_ptr(), -1, &mut r, flags);
        DrawTextW(
            self.dc,
            utf.as_ptr(),
            -1,
            &mut r,
            DT_SINGLELINE | DT_NOPREFIX | DT_CALCRECT,
        );
        SelectObject(self.dc, old);
        DeleteObject(font);
        ((r.right - r.left) * 96 + d as i32 / 2) / d as i32
    }
    unsafe fn fill(&self, x: i32, y: i32, w: i32, h: i32, r: i32, color: u32) {
        let s = self.dpi as f32 / 96.;
        let (x, y, w, h, t) = (
            x as f32 * s,
            y as f32 * s,
            w as f32 * s,
            h as f32 * s,
            (r * 2) as f32 * s,
        );
        let (mut g, mut brush, mut path) = (null_mut(), null_mut(), null_mut());
        GdipCreateFromHDC(self.dc, &mut g);
        GdipSetSmoothingMode(g, SmoothingModeAntiAlias);
        GdipCreateSolidFill(0xff000000 | color, &mut brush);
        if r == 0 {
            GdipFillRectangle(g, brush as _, x, y, w, h);
        } else if h == t && w == t {
            GdipFillEllipse(g, brush as _, x, y, w, h);
        } else {
            GdipCreatePath(FillModeWinding, &mut path);
            for (a, b, angle) in [
                (x, y, 180.),
                (x + w - t, y, 270.),
                (x + w - t, y + h - t, 0.),
                (x, y + h - t, 90.),
            ] {
                GdipAddPathArc(path, a, b, t, t, angle, 90.);
            }
            GdipClosePathFigure(path);
            GdipFillPath(g, brush as _, path);
            GdipDeletePath(path);
        }
        GdipDeleteBrush(brush as _);
        GdipDeleteGraphics(g);
    }
    unsafe fn stroke(&self, x: i32, y: i32, line: f32, color: u32, points: &[(i32, i32)]) {
        let s = self.dpi as f32 / 96.;
        let (mut g, mut pen) = (null_mut(), null_mut());
        GdipCreateFromHDC(self.dc, &mut g);
        GdipSetSmoothingMode(g, SmoothingModeAntiAlias);
        GdipCreatePen1(0xff000000 | color, line * s, UnitPixel, &mut pen);
        GdipSetPenLineCap197819(pen, LineCapRound, LineCapRound, DashCapRound);
        for p in points.windows(2) {
            GdipDrawLine(
                g,
                pen,
                (x + p[0].0) as f32 * s,
                (y + p[0].1) as f32 * s,
                (x + p[1].0) as f32 * s,
                (y + p[1].1) as f32 * s,
            );
        }
        GdipDeletePen(pen);
        GdipDeleteGraphics(g);
    }
    unsafe fn mark(&self) {
        let s = self.dpi as f32 / 96.;
        self.fill(24, 22, 48, 48, 13, 0x222936);
        let (mut g, mut pen) = (null_mut(), null_mut());
        GdipCreateFromHDC(self.dc, &mut g);
        GdipSetSmoothingMode(g, SmoothingModeAntiAlias);
        GdipCreatePen1(0xff000000 | BLUE, 3.8 * s, UnitPixel, &mut pen);
        GdipSetPenLineCap197819(pen, LineCapRound, LineCapRound, DashCapRound);
        GdipDrawBezier(
            g,
            pen,
            34. * s,
            55. * s,
            42. * s,
            54. * s,
            41. * s,
            36. * s,
            48. * s,
            36. * s,
        );
        GdipDrawBezier(
            g,
            pen,
            48. * s,
            36. * s,
            55. * s,
            36. * s,
            54. * s,
            54. * s,
            62. * s,
            55. * s,
        );
        GdipDeletePen(pen);
        GdipDeleteGraphics(g);
        self.fill(46, 50, 5, 5, 2, 0xf0f6ff);
    }
    unsafe fn arrow(&self, x: i32, y: i32, c: u32) {
        self.stroke(x, y, 1.35, c, &[(1, 9), (9, 1), (3, 1)]);
        self.stroke(x, y, 1.35, c, &[(9, 1), (9, 7)]);
    }
}
unsafe fn buffer(dc: HDC, r: RECT, dpi: u32, bg: u32, paint: impl FnOnce(&Canvas)) {
    let w = r.right - r.left;
    let h = r.bottom - r.top;
    if w <= 0 || h <= 0 {
        return;
    }
    let mem = CreateCompatibleDC(dc);
    let bitmap = CreateCompatibleBitmap(dc, w, h);
    let old = SelectObject(mem, bitmap);
    let brush = CreateSolidBrush(bgr(bg));
    FillRect(
        mem,
        &RECT {
            left: 0,
            top: 0,
            right: w,
            bottom: h,
        },
        brush,
    );
    DeleteObject(brush);
    paint(&Canvas { dc: mem, dpi });
    BitBlt(dc, r.left, r.top, w, h, mem, 0, 0, SRCCOPY);
    SelectObject(mem, old);
    DeleteObject(bitmap);
    DeleteDC(mem);
}

pub unsafe fn background(dc: HDC, v: &View) {
    let r = RECT {
        left: 0,
        top: 0,
        right: px(WIDTH, v.dpi),
        bottom: px(HEIGHT, v.dpi),
    };
    buffer(dc, r, v.dpi, BG, |p| {
        p.mark();
        let width = p.text("Antigravity", 86, 18, 162, 28, 20, 600, INK, false);
        p.text(
            &v.version,
            86 + width + 9,
            21,
            106,
            26,
            14,
            400,
            SOFT,
            false,
        );
        p.fill(
            87,
            54,
            8,
            8,
            4,
            if v.warning {
                AMBER
            } else if v.working {
                BLUE
            } else if v.installed {
                GOOD
            } else {
                DIM
            },
        );
        p.text(
            v.status(),
            102,
            46,
            242,
            22,
            13,
            400,
            if v.warning { AMBER } else { SOFT },
            false,
        );
        for y in [155, 363] {
            p.fill(24, y, 360, 1, 0, LINE);
        }
        p.text(
            tr("Проверка Antigravity", "Check Antigravity"),
            24,
            214,
            238,
            38,
            14,
            400,
            INK,
            false,
        );
        p.text(
            tr("Обновления GitHub", "GitHub releases"),
            24,
            260,
            238,
            38,
            14,
            400,
            INK,
            false,
        );
    });
}

pub unsafe fn item(d: &DRAWITEMSTRUCT, v: &View) {
    let r = d.rcItem;
    let id = d.CtlID as i32;
    let hot = v.hot == id;
    let selected = d.itemState & ODS_SELECTED != 0;
    let focused = d.itemState & ODS_FOCUS != 0 && d.itemState & ODS_NOFOCUSRECT == 0;
    let width = ((r.right - r.left) * 96 + v.dpi as i32 / 2) / v.dpi as i32;
    let height = ((r.bottom - r.top) * 96 + v.dpi as i32 / 2) / v.dpi as i32;
    if d.CtlType == ODT_MENU {
        let key = d.itemID as i32 / 2048;
        let num = d.itemID % 2048;
        let checked = num
            == if key == APP {
                v.prefs.app_minutes
            } else {
                v.prefs.github_minutes
            };
        buffer(
            d.hDC,
            r,
            v.dpi,
            if selected { 0x383c45 } else { 0x212327 },
            |p| {
                if checked {
                    p.stroke(8, 10, 1.7, BLUE, &[(1, 6), (5, 10), (12, 2)]);
                }
                p.text(
                    &duration(num),
                    31,
                    0,
                    84,
                    32,
                    14,
                    400,
                    if checked { BLUE } else { INK },
                    false,
                );
            },
        );
        return;
    }
    buffer(d.hDC, r, v.dpi, BG, |p| {
        let color = if hot || selected { BLUE } else { SOFT };
        match id {
            PATCH => {
                let fg = if v.working {
                    SOFT
                } else if v.installed {
                    INK
                } else {
                    DARK
                };
                let bg = if v.working {
                    LINE
                } else if v.installed {
                    if hot {
                        0x383a40
                    } else {
                        0x282a2e
                    }
                } else if selected {
                    0x83a9e3
                } else if hot {
                    0xbdd7ff
                } else {
                    BLUE
                };
                p.fill(0, 0, 360, 44, 10, bg);
                let label = v.label(PATCH);
                let w = p.text(
                    &label,
                    if v.working { 0 } else { 24 },
                    0,
                    if v.working { 360 } else { 336 },
                    43,
                    15,
                    600,
                    fg,
                    true,
                );
                let x = (360 - w) / 2 - 12;
                if !v.working && v.queued {
                    p.stroke(x, 14, 1.7, fg, &[(2, 2), (14, 14)]);
                    p.stroke(x, 14, 1.7, fg, &[(14, 2), (2, 14)]);
                } else if !v.working && v.installed {
                    p.stroke(x, 14, 1.7, fg, &[(5, 1), (1, 5), (5, 9)]);
                    p.stroke(
                        x,
                        14,
                        1.7,
                        fg,
                        &[(1, 5), (11, 5), (14, 7), (14, 12), (12, 14), (6, 14)],
                    );
                } else if !v.working {
                    p.stroke(x, 14, 1.7, fg, &[(8, 0), (8, 10)]);
                    p.stroke(x, 14, 1.7, fg, &[(4, 6), (8, 10), (12, 6)]);
                    p.stroke(x, 14, 1.7, fg, &[(1, 11), (1, 14), (15, 14), (15, 11)]);
                }
            }
            AUTO => {
                let enabled = v.enabled;
                p.text(
                    tr("Автопатчер", "AutoPatch"),
                    0,
                    0,
                    170,
                    46,
                    15,
                    600,
                    INK,
                    false,
                );
                let state = if enabled {
                    tr("Вкл.", "On")
                } else {
                    tr("Выкл.", "Off")
                };
                p.text(
                    state,
                    238,
                    0,
                    78,
                    46,
                    13,
                    400,
                    if enabled { BLUE } else { SOFT },
                    true,
                );
                let track = if enabled {
                    if hot {
                        0xc6dcff
                    } else {
                        BLUE
                    }
                } else if hot {
                    0x575b64
                } else {
                    0x40434b
                };
                p.fill(318, 11, 42, 24, 12, track);
                p.fill(
                    if enabled { 339 } else { 321 },
                    14,
                    18,
                    18,
                    9,
                    if enabled { DARK } else { 0xf6f6f7 },
                );
            }
            APP | GITHUB => {
                p.fill(0, 1, 116, 36, 8, if hot { 0x393d45 } else { 0x24262a });
                let value = if id == APP {
                    v.prefs.app_minutes
                } else {
                    v.prefs.github_minutes
                };
                p.text(&duration(value), 0, 0, 89, 37, 14, 500, INK, true);
                p.stroke(88, 16, 1.65, color, &[(0, 0), (5, 5), (10, 0)]);
            }
            CHECK => {
                p.fill(0, 0, 360, 38, 9, if hot { 0x303743 } else { 0x222936 });
                let w = p.text(&v.label(id), 20, 0, 340, 38, 14, 500, BLUE, true);
                let x = (360 - w) / 2 - 15;
                p.stroke(
                    x,
                    11,
                    1.55,
                    BLUE,
                    &[
                        (14, 6),
                        (12, 3),
                        (9, 1),
                        (6, 1),
                        (3, 3),
                        (1, 6),
                        (1, 10),
                        (3, 13),
                        (6, 15),
                        (10, 15),
                        (13, 13),
                    ],
                );
                p.stroke(x, 11, 1.55, BLUE, &[(14, 1), (14, 6), (9, 6)]);
            }
            FOLDER => {
                if hot {
                    p.fill(0, 0, 38, 38, 9, LINE);
                }
                p.stroke(
                    9,
                    10,
                    1.6,
                    color,
                    &[(1, 3), (7, 3), (10, 6), (19, 6), (19, 17), (1, 17), (1, 3)],
                );
                p.stroke(9, 10, 1.45, color, &[(1, 9), (19, 9)]);
            }
            TG | VPN => {
                let x = if id == TG { 5 } else { 24 };
                if id == TG {
                    p.stroke(
                        x,
                        11,
                        1.45,
                        color,
                        &[(0, 8), (18, 1), (15, 16), (7, 10), (13, 6)],
                    );
                    p.stroke(x, 11, 1.4, color, &[(0, 8), (5, 10), (7, 15), (9, 12)]);
                } else {
                    p.stroke(
                        x,
                        10,
                        1.6,
                        color,
                        &[
                            (9, 1),
                            (17, 4),
                            (16, 12),
                            (13, 16),
                            (9, 19),
                            (5, 16),
                            (2, 12),
                            (1, 4),
                            (9, 1),
                        ],
                    );
                    p.stroke(x, 10, 1.55, color, &[(6, 9), (8, 11), (12, 7)]);
                }
                let length = p.text(&v.label(id), x + 27, 0, 99, 39, 14, 500, color, false);
                p.arrow(x + 35 + length, 15, color);
            }
            _ => {}
        }
        if focused {
            let outline = RECT {
                left: 2,
                top: 2,
                right: px(width, v.dpi) - 2,
                bottom: px(height, v.dpi) - 2,
            };
            DrawFocusRect(p.dc, &outline);
        }
    });
}
