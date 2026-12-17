// SPDX-License-Identifier: Apache-2.0
// Portrait test. Orthographic camera, skinned relief mesh and articulated oral cavity.
// Input: 1200 by 1490 RGB texture and whitespace-separated pose vectors. Output: raw RGB.
use std::{
    env, fs,
    io::{self, Write},
};
// The second portrait has a shorter lower face and an asymmetric smile.
const SECOND: bool = cfg!(second_portrait);
// Keep temporal response independent of the baked-in smile correction.
const SOFT_NEUTRAL: bool = cfg!(soft_neutral);
const EASE: bool = SECOND || SOFT_NEUTRAL;
const MOUTH: f32 = if SECOND { 596. } else { 589. };
// Optional auto-fit profile in the normalized camera. Coordinates cover
// both eyes, lip half-width, chin and 41 lip samples spanning 240 pixels.
struct Fit {
    p: [f32; 47],
}
static FIT: std::sync::OnceLock<Fit> = std::sync::OnceLock::new();
fn eye(u: f32) -> (f32, f32) {
    if let Some(f) = FIT.get() {
        let k = if u < MOUTH { 0 } else { 2 };
        return (f.p[k], f.p[k + 1]);
    }
    match (SECOND, u < 586.) {
        (true, true) => (471., 572.),
        (true, false) => (693., 558.),
        (false, true) => (473., 534.),
        (false, false) => (701., 528.),
    }
}
const W: usize = 1200;
const H: usize = 1490;
type Color = [f32; 3];
fn clamp(x: f32) -> f32 {
    x.clamp(0., 1.)
}
fn smooth(x: f32) -> f32 {
    let a = clamp(x);
    a * a * (3. - 2. * a)
}
fn bell(t: f32) -> f32 {
    (-t * t).exp()
}
fn tint(mut col: Color, s: f32) -> Color {
    for c in &mut col {
        *c *= s
    }
    col
}
#[derive(Clone, Copy, Default)]
struct V {
    x: f32,
    y: f32,
    z: f32,
    u: f32,
    v: f32,
    c: Color,
}
// Build an expression-dependent correction for the two baked-in smile
// folds. Sample neighboring skin in texture space, retaining pore detail.
const PATCH_X: usize = 436;
const PATCH_Y: usize = 694;
const PATCH_W: usize = 320;
const PATCH_H: usize = 150;
fn fold_map(tex: &[u8]) -> Vec<[f32; 3]> {
    let mut map = vec![[0.; 3]; PATCH_W * PATCH_H];
    if !SECOND {
        return map;
    }
    for v in PATCH_Y..PATCH_Y + PATCH_H {
        for u in PATCH_X..PATCH_X + PATCH_W {
            let (x, y) = (u as f32, v as f32);
            let right = x > MOUTH;
            let (center, edge, y0, strength) = if right {
                (725. - 0.009 * (y - 753.).powi(2), 694., 754., 0.90)
            } else {
                (468. + 0.008 * (y - 777.).powi(2), 492., 776., 0.72)
            };
            let zone = bell((x - center) / 17.) * bell((y - y0) / 35.);
            let corner = bell((x - edge) / 15.) * bell((y - if right { 769. } else { 782. }) / 13.);
            let protect = smooth(((x - MOUTH).abs() - 79.) / 16.);
            let weight = protect * (strength * zone + 0.77 * corner).min(0.90);
            if weight < 0.001 {
                continue;
            }
            let i = (v - PATCH_Y) * PATCH_W + u - PATCH_X;
            for c in 0..3 {
                let pixel = |x: usize, y: usize| tex[3 * (y * W + x) + c] as f32;
                let mut low = 0.;
                let mut skin = 0.;
                for k in 0..5 {
                    low += pixel(u + k - 2, v) + pixel(u, v + k - 2);
                    let outer = if right { 740 + k } else { 451 + k };
                    skin += pixel(outer, v) + pixel(u, v + 34 + k);
                }
                let delta = 0.1 * (skin - low);
                map[i][c] = weight * delta.clamp(-30., 54.);
            }
        }
    }
    map
}
// The face rig stays in registration space. Map every surface, including the
// interior of the mouth, into the original portrait's uncropped slide frame.
#[derive(Clone, Copy)]
struct Stage {
    sx: f32,
    sy: f32,
    x: f32,
    y: f32,
    transparent: bool,
}
impl Stage {
    fn bounds(self) -> [usize; 4] {
        [
            (380. * self.sx + self.x).round() as usize,
            (688. * self.sy + self.y).round() as usize,
            (800. * self.sx + self.x).round() as usize,
            (928. * self.sy + self.y).round() as usize,
        ]
    }
}
struct Screen {
    stage: Option<Stage>,
    alpha: Vec<u8>,
    mouth: [usize; 4],
    relax: f32,
    folds: std::sync::Arc<Vec<[f32; 3]>>,
    blink: f32,
    rgb: Vec<Color>,
    depth: Vec<f32>,
    material: u8,
    visible: Vec<u8>,
    tex: Vec<u8>,
}
impl Screen {
    fn tri(&mut self, a: V, b: V, c: V, textured: bool) {
        let ax = b.x - a.x;
        let ay = b.y - a.y;
        let bx = c.x - a.x;
        let by = c.y - a.y;
        let area = ax * by - ay * bx;
        if area.abs() < 0.0001 {
            return;
        }
        let xa = a.x.min(b.x.min(c.x)).floor().max(0.) as usize;
        let xb = a.x.max(b.x.max(c.x)).ceil().min(W as f32) as usize;
        let ya = a.y.min(b.y.min(c.y)).floor().max(0.) as usize;
        let yb = a.y.max(b.y.max(c.y)).ceil().min(H as f32) as usize;
        for y in ya..yb {
            let dy = y as f32 + 0.5 - a.y;
            for x in xa..xb {
                let dx = x as f32 + 0.5 - a.x;
                let q = (dx * by - dy * bx) / area;
                let r = (dy * ax - dx * ay) / area;
                let p = 1. - q - r;
                if q < -0.00003 || r < -0.00003 || p < -0.00003 {
                    continue;
                }
                let z = p * a.z + q * b.z + r * c.z;
                let idx = y * W + x;
                if self.depth[idx] > z {
                    continue;
                }
                self.depth[idx] = z;
                // Measure the winning surface after occlusion, before encoding.
                let [l, t, right, bottom] = self.mouth;
                if (t..bottom).contains(&y) && (l..right).contains(&x) {
                    self.visible[(y - t) * (right - l) + x - l] = self.material;
                }
                let mut color: Color =
                    std::array::from_fn(|i| a.c[i] * p + b.c[i] * q + c.c[i] * r);
                if self.stage.is_some() {
                    self.alpha[idx] = 255;
                }
                if textured {
                    let u = a.u * p + b.u * q + c.u * r;
                    let mut v = a.v * p + b.v * q + c.v * r;
                    let mut lid_blend = 0.;
                    if self.blink > 0.001 && (471.0..632.0).contains(&v) {
                        let (cx, cy) = eye(u);
                        let q = (u - cx) / 54.;
                        if q.abs() < 1.12 {
                            let w = smooth((1.12 - q.abs()) / 0.32);
                            let t = self.blink * w;
                            let top = cy - 19.
                                + 20. * q * q
                                + if SECOND {
                                    if cx > 586. {
                                        -6. * q
                                    } else {
                                        2. * q
                                    }
                                } else {
                                    0.
                                };
                            let bottom = cy + 18. - 11. * q * q + if SECOND { -4. * q } else { 0. };
                            let seam = cy + 10. - 8. * q * q - if SECOND { 4. * q } else { 0. };
                            let a = top + (seam - top) * t;
                            let b = bottom + (seam - bottom) * t;
                            let delta = v - seam;
                            let orig = v;
                            if v < a {
                                v -= (a - top) * clamp((v - cy + 39.) / (a - cy + 39.));
                                // Fade the open-eye lash texture as the upper lid turns down.
                                if EASE {
                                    lid_blend = 0.84
                                        * smooth(t / 0.85)
                                        * smooth((orig - cy + 32.) / 13.)
                                        * smooth((a - orig) / 4.);
                                }
                            } else if v > b {
                                v += (bottom - b) * clamp((cy + 44. - v) / (cy + 44. - b));
                            }
                            let skin = t * bell((orig - a + 12.) / 10.);
                            let lash = bell((orig - a) / 2.1) * t;
                            color = tint(
                                color,
                                1. + 0.12 * skin - 0.63 * lash - 0.07 * t * bell(delta / 3.),
                            );
                        }
                    }
                    if let Some(stage) = self.stage {
                        // Bilinear sampling of premultiplied RGBA keeps antialiased hair
                        // and transparent clothing edges aligned with the moving mesh.
                        let tx = ((u + 0.5) * stage.sx + stage.x - 0.5).clamp(0., 1198.999);
                        let ty = ((v + 0.5) * stage.sy + stage.y - 0.5).clamp(0., 1488.999);
                        let j = (ty as usize * W + tx as usize) * 4;
                        let sample = |i: usize| {
                            let row = |k: usize| {
                                self.tex[j + i + k] as f32 * (1. - tx.fract())
                                    + self.tex[j + i + k + 4] as f32 * tx.fract()
                            };
                            row(0) * (1. - ty.fract()) + row(W * 4) * ty.fract()
                        };
                        let alpha = sample(3);
                        self.alpha[idx] = (alpha + 0.5) as u8;
                        for i in 0..3 {
                            let mut value = sample(i);
                            if lid_blend > 0. && j > 64 && j + 64 < self.tex.len() {
                                let mut sum = 0.;
                                for dist in [4., 7., 11., 14.] {
                                    let k = (stage.sx * dist).round() as usize * 4;
                                    sum += self.tex[j + i + k] as f32 + self.tex[j + i - k] as f32;
                                }
                                value += lid_blend * (sum * 0.125 - value);
                            }
                            color[i] *= value;
                        }
                        self.rgb[idx] = color;
                        continue;
                    }
                    let u = u.clamp(0., 1198.999);
                    let v = v.clamp(0., 1488.999);
                    let j = (v as usize * W + u as usize) * 3;
                    let (tx, ty) = (u.fract(), v.fract());
                    for i in 0..3 {
                        let row = |k| {
                            self.tex[j + i + k] as f32 * (1. - tx)
                                + self.tex[j + i + k + 3] as f32 * tx
                        };
                        let mut value = row(0usize) * (1. - ty) + row(W * 3) * ty;
                        if EASE && lid_blend > 0. {
                            let neighbor = |k: usize| self.tex[j + i + k * 3] as f32;
                            let mean = (neighbor(4)
                                + neighbor(7)
                                + neighbor(11)
                                + neighbor(14)
                                + self.tex[j + i - 12] as f32
                                + self.tex[j + i - 24] as f32
                                + self.tex[j + i - 33] as f32
                                + self.tex[j + i - 42] as f32)
                                * 0.125;
                            value += lid_blend * (mean - value);
                        }
                        if SECOND
                            && self.relax > 0.
                            && (PATCH_X..PATCH_X + PATCH_W - 1).contains(&(u as usize))
                            && (PATCH_Y..PATCH_Y + PATCH_H - 1).contains(&(v as usize))
                        {
                            let offset = (v as usize - PATCH_Y) * PATCH_W + u as usize - PATCH_X;
                            let row =
                                |j: usize| self.folds[j][i] * (1. - tx) + self.folds[j + 1][i] * tx;
                            value +=
                                self.relax * ((1. - ty) * row(offset) + ty * row(offset + PATCH_W));
                        }
                        color[i] *= value;
                    }
                }
                self.rgb[idx] = color;
            }
        }
    }
    fn patch(&mut self, nx: usize, ny: usize, tex: bool, f: impl Fn(f32, f32) -> V) {
        let mut row = vec![V::default(); nx + 1];
        for y in 0..=ny {
            let mut left = V::default();
            for x in 0..=nx {
                let mut v = f(x as f32 / nx as f32, y as f32 / ny as f32);
                if let Some(s) = self.stage {
                    v.x = v.x * s.sx + s.x;
                    v.y = v.y * s.sy + s.y;
                }
                if x > 0 && y > 0 {
                    self.tri(left, row[x], v, tex);
                    self.tri(left, v, row[x - 1], tex);
                }
                left = row[x];
                row[x] = v;
            }
        }
    }
    fn pixels(&self, out: &mut Vec<u8>) {
        out.clear();
        if let Some(stage) = self.stage {
            for (rgb, &a) in self.rgb.iter().zip(&self.alpha) {
                let opacity = a as f32 / 255.;
                for (i, c) in rgb.iter().enumerate() {
                    let bg = [233., 238., 241.][i];
                    let value = if stage.transparent {
                        if a == 0 {
                            0.
                        } else {
                            c / opacity
                        }
                    } else {
                        c + bg * (1. - opacity)
                    };
                    out.push((value + 0.5) as u8);
                }
                if stage.transparent {
                    out.push(a);
                }
            }
            return;
        }
        for rgb in &self.rgb {
            for c in rgb {
                out.push((c + 0.5) as u8);
            }
        }
    }
}
// 30 Hz rig. Filter the heavier mandible separately from fast labial gestures.
// The centered kernels preserve timing and never overwrite the contact channels.
fn condition(input: &[[f32; 18]]) -> Vec<[f32; 18]> {
    let mut result = input.to_vec();
    for (i, p) in result.iter_mut().enumerate() {
        let tap = |d: isize, j: usize| {
            input[(i as isize + d).clamp(0, input.len() as isize - 1) as usize][j]
        };
        let blend = |j: usize| {
            (tap(0, j) * 6. + (tap(-1, j) + tap(1, j)) * 4. + tap(-2, j) + tap(2, j)) / 16.
        };
        let jaw = 0.18 * p[0] + 0.82 * blend(0);
        // Diminishing travel on loud vowels. The lips provide the remaining aperture.
        p[0] = jaw * (if SECOND { 0.94 } else { 0.87 }) / (1. + 0.009 * jaw);
        for k in [8, 15] {
            p[k] = blend(k) * if k == 8 { 0.81 } else { 0.58 };
        }
        p[12] = blend(12);
        if EASE {
            // Ease the heavier controls with a symmetric
            // window while keeping all six articulation targets intact.
            let slow = |j: usize| {
                (20. * tap(0, j)
                    + 15. * (tap(-1, j) + tap(1, j))
                    + 6. * (tap(-2, j) + tap(2, j))
                    + tap(-3, j)
                    + tap(3, j))
                    / 64.
            };
            let jaw = 0.88 * slow(0) + 0.12 * blend(0);
            p[0] = 0.89 * jaw / (1. + 0.009 * jaw);
            for k in [8, 9, 10, 11, 12, 13, 14, 15, 16] {
                let gain = match k {
                    8 => 0.81,
                    15 => 0.58,
                    _ => 1.,
                };
                p[k] = gain * slow(k);
            }
        }
    }
    result
}
// Limit jaw skinning to the submental fold. The width scales with travel,
// so the moving chin never folds the surface over the stationary neck.
fn attachment(v: f32, border: f32, jaw: f32) -> f32 {
    let width = 32. + jaw * 0.98;
    smooth((border + width - v) / (width + 8.))
}
// The relief surface includes the backdrop. Keep light changes in a
// conservative interior of the face, independent of the wider skinning
// weights needed for a continuous silhouette. Work in source coordinates
// so the feather follows the jaw without pumping as the mouth opens.
fn portrait_light(dx: f32, v: f32) -> f32 {
    let width = 192. - 46. * smooth((v - 590.) / 206.);
    smooth((width - dx.abs()) / 41.) * smooth((v - 246.) / 156.) * smooth((1040. - v) / 54.)
}
fn chin_light(dx: f32, v: f32, border: f32) -> f32 {
    bell((v - border - 15.) / 21.) * smooth((128. - dx.abs()) / 61.)
}
#[derive(Clone, Copy, Default)]
struct Muscles {
    round: f32,
    wide: f32,
    lift: f32,
    relax: f32,
    load: f32,
    bite: f32,
    seal: f32,
    spread: f32,
    release: f32,
    gap: f32,
    show: f32,
    adjacent_seal: f32,
    near_seal: f32,
}
// Corners and cheeks ease through nearby shapes. The lips can still seal
// instantly, including closures inside runs of voiced speech.
fn muscles(poses: &[[f32; 18]], i: usize) -> Muscles {
    let mut m = Muscles::default();
    for (j, w) in [0.045, 0.13, 0.22, 0.26, 0.20, 0.11, 0.035]
        .iter()
        .enumerate()
    {
        let q = poses[(i + j).saturating_sub(3).min(poses.len() - 1)];
        // Broader, symmetric support for profiles with slower follow.
        let w = if EASE {
            [0.070, 0.13, 0.19, 0.22, 0.19, 0.13, 0.070][j]
        } else {
            *w
        };
        let round = clamp(q[2]);
        let wide = clamp(-q[2] * 4.6);
        let opening = smooth((q[1] - 3.) / 16.);
        let engage = clamp(q[1] / 6.) * (1. - q[6]);
        m.load += w * vowel(q[1], q[2], q[4], q[5], q[6]);
        m.round += w * round;
        m.wide += w * wide;
        m.lift += w * engage * (1. - round) * (0.55 * q[12] + 0.6 * wide + 0.26 * opening);
        m.relax += w * clamp(1.23 * round + 0.79 * opening + 0.47 * q[4] + 0.24 * q[6]);
        if EASE {
            match j {
                2 | 4 => m.adjacent_seal = m.adjacent_seal.max(q[6]),
                1 | 5 => m.near_seal = m.near_seal.max(q[6]),
                _ => {}
            }
            m.seal += w * q[6];
            m.bite += w * q[4];
            m.spread += w * q[2].min(0.);
            m.release += w * smooth((q[1] * 2.12 - 6.) / 38.);
            // Shorter support for the inner lip than for the corners.
            let lip = [0., 0.035, 0.21, 0.51, 0.21, 0.035, 0.][j];
            m.gap += lip * q[1];
            m.show += lip * q[3];
        }
    }
    m
}
// Pass 6 separates sustained jaw travel from fast lip articulation.
// Pass 7 adds the interior and pass 8 coordinates the upper face.
fn vowel(gap: f32, round: f32, bite: f32, tongue: f32, seal: f32) -> f32 {
    smooth((gap - 6.) / 13.)
        * (1. - clamp(round))
        * (1. - bite)
        * (1. - 0.90 * tongue)
        * (1. - seal)
}
fn hinge(jaw: f32, load: f32) -> (f32, f32, f32) {
    // Incisors descend as the joint translates slightly forward.
    // Keep the correction bounded through the largest stressed vowels.
    let travel = (jaw * 2.19 + 6.7 * load * smooth(jaw / 9.)).min(42.);
    let glide = smooth(travel / 42.) * load;
    (travel, 2.6 * glide, 8.5 * glide)
}
// Thin openings admit less light. Retain some incisor exposure during a bite.
fn dental_light(gap: f32, bite: f32, d: f32) -> f32 {
    let opening = smooth((gap - 0.3) / 13.);
    let light = 0.14 + 0.86 * opening + 0.29 * bite * (1. - opening);
    light * (1. - 0.32 * smooth((d - 25.) / 52.))
}
fn render(s: &mut Screen, pose: [f32; 18], muscle: Muscles, pass: u8) {
    let [jaw, gap, round, show, bite, tongue, seal, blink, nod, yaw, roll, brow, cheeks, widen, shift, rise, gaze, chest] =
        pose;
    debug_assert!(pass >= 6);
    // Use the low-frequency posture to bias the two cheeks, and let
    // one mouth corner initiate a gesture. Keep the seam continuous.
    let expression = if pass >= 8 { 1. } else { 0. };
    let lead =
        expression * ((if SECOND { 0.44 } else { -0.36 }) + 6.0 * yaw + 0.12 * gaze).clamp(-1., 1.);
    s.blink = blink;
    s.depth.fill(-1000.);
    s.rgb.fill(if s.stage.is_some() {
        [0.; 3]
    } else {
        [224., 227., 229.]
    });
    s.alpha.fill(0);
    let (sn, cn) = nod.sin_cos();
    let (sy, cy) = yaw.sin_cos();
    let (sr, cr) = roll.sin_cos();
    let project = |x: f32, y: f32, z: f32, u: f32, v: f32, c: Color| {
        let weight = smooth((1060. - v) / 168.) * smooth((589. - (u - 600.).abs()) / 150.);
        let (xx, yy) = (x - 591., y - 576.);
        let (x1, z1) = (cy * xx + sy * z, cy * z - sy * xx);
        let (y1, z2) = (cn * yy - sn * z1, sn * yy + cn * z1);
        let body = smooth((1496. - v) / 401.);
        let breath = chest * body * smooth((v - 678.) / 330.);
        V {
            x: x + 0.5 + shift * body + weight * (cr * x1 - sr * y1 - xx) + breath * xx * 0.0008,
            y: y + 0.5 - rise * body * (0.12 + 0.88 * weight) - breath
                + weight * (sr * x1 + cr * y1 - yy),
            z: z2,
            u,
            v,
            c,
        }
    };
    let seam = |u: f32| {
        let d = u - MOUTH;
        if let Some(f) = FIT.get() {
            let pos = (20. + d / 6.).clamp(0., 39.999);
            let k = 6 + pos as usize;
            return f.p[k] + (f.p[k + 1] - f.p[k]) * pos.fract();
        }
        if SECOND {
            // Image-space points on the lip seam, starting at the left dimple.
            const LINE: [f32; 23] = [
                781., 784., 788., 790., 791., 791., 791., 792., 793., 793., 792., 791., 791., 791.,
                790., 786., 785., 783., 783., 780., 776., 770., 766.,
            ];
            let pos = ((u - 485.) / 10.).clamp(0., 21.999);
            let i = pos as usize;
            return LINE[i] + (LINE[i + 1] - LINE[i]) * pos.fract();
        }
        795.6 - 1.8 * bell((d.abs() - 37.) / 19.)
            + 1.35 * bell((d + 74.) / 13.)
            + 0.7 * (d / 15.).sin()
    };
    // A brief /m/ must close on its original frame. Let the surrounding
    // tissue prepare for it while keeping contact, tongue and rest targets.
    let weight = if EASE {
        smooth(gap / 3.) * (1. - smooth(bite.max(tongue).max(seal) / 0.65))
    } else {
        0.
    };
    let gap = gap + weight * (muscle.gap - gap);
    let show = show + weight * (muscle.show - show);
    // Ease the last 2 frames of fast vowel-to-seal transitions. Carry
    // incisor exposure with the lip, without shifting the closure itself.
    let limit = 36. - 17. * smooth((muscle.near_seal - 0.60) / 0.32);
    let limit = limit.min(36. - 26. * smooth((muscle.adjacent_seal - 0.58) / 0.34));
    let advance = if EASE {
        (gap - limit).max(0.) * (1. - smooth(bite.max(tongue) / 0.6))
    } else {
        0.
    };
    let show = show * (1. - 0.86 * advance / gap.max(1.));
    let gap = gap - advance;
    let outward = round.max(0.);
    let open = clamp(gap / 8.);
    let free = vowel(gap, round, bite, tongue, seal);
    let (jaw, slide, forward) = hinge(jaw, muscle.load);
    let extra = (9.5 + 6.0 * muscle.load) * free * if pass >= 7 { 0.83 } else { 1. };
    let gap = gap * (2.02 + 0.09 * open + 0.14 * smooth((gap - 10.) / 10.) * (1. - outward));
    let release = smooth((gap - 6.) / 38.);
    let gap = (gap + extra).min(73.);
    // Limit the last part of the excursion, leaving consonants unchanged.
    let gap = gap - 0.41 * (gap - 29.).max(0.) * smooth((gap - 29.) / 24.);
    // The corner follows the slow smile arc rather than snapping from the
    // resting smile to a neutral mouth on each individual consonant.
    let follow = if EASE { 0.89 } else { 0. };
    let corner_round = outward + follow * (muscle.round - outward);
    let corner_release = release + follow * (muscle.release - release);
    let corner_bite = bite + follow * (muscle.bite - bite);
    let corner_seal = seal + follow * (muscle.seal - seal);
    let stretch = round.min(0.) + follow * (muscle.spread - round.min(0.));
    let spread = -stretch * 3.6;
    let support = clamp(jaw / 31.);
    let rounding = 0.62 * corner_round + 0.38 * muscle.round;
    let soften = clamp(
        0.65 * muscle.relax + 0.35 * clamp(corner_release + corner_round + 0.52 * corner_bite),
    );
    // Ease into the upper limit so a strong vowel can release without a
    // one-frame change in cheek velocity. Match both slopes at the joins.
    let cheek_lift = if EASE && muscle.lift > 0.70 {
        1. - (1.30 - muscle.lift).max(0.).powi(2) / 1.20
    } else {
        muscle.lift.min(1.)
    };
    s.relax = clamp(1.32 * soften + 0.14 * rounding);
    let lip_drive = (0.18 * clamp(gap / 10.) + 0.82 * smooth((gap - 5.) / 19.))
        * (1. - seal)
        * (1. - 0.95 * outward);
    let smile = if SECOND {
        cheeks * (0.57 - 0.47 * soften) - 1.18 * soften - 0.29 * corner_seal + 0.31 * muscle.wide
            - 0.23 * corner_bite
    } else {
        cheeks * (0.97 - 0.58 * soften) - 0.26 * soften + 0.46 * muscle.wide + 0.26 * cheek_lift
    };
    let smile = smile - (if SECOND { 0.08 } else { 0.34 }) * muscle.load;
    let half = if SECOND {
        93. - 20. * corner_round - 3. * corner_release - 11. * corner_bite
    } else {
        86. - 19. * corner_round - 1. * corner_release - 9. * corner_bite
    };
    let half = if let Some(f) = FIT.get() {
        half * f.p[4] / 90.
    } else {
        half
    };
    let dome = |dx: f32| {
        clamp(1. - (dx / half).powi(2)).powf(0.78 - 0.13 * release - 0.13 * outward - 0.09 * free)
    };
    let oral = |x: f32, y: f32, z, c| {
        // Align the teeth to the head tilt, independently of the smile.
        let y = if SECOND {
            y - 4.8 - 0.067 * (x - MOUTH)
        } else if SOFT_NEUTRAL {
            let (lx, ly) = eye(470.);
            let (rx, ry) = eye(700.);
            y + ((ry - ly) / (rx - lx).max(1.)).clamp(-0.12, 0.12) * (x - MOUTH)
        } else {
            y
        };
        project(x, y, z, x, y, c)
    };
    // Mouth in depth, fixed upper arcade, lower teeth following the mandible.
    s.visible.fill(0);
    s.material = 1;
    s.patch(40, 20, false, |a, b| {
        // Both fixed and fitted faces need the same lateral margin for
        // corner stretch and parallax, including at the peak of a smile.
        let (width, top, height) = if FIT.get().is_some() {
            (340., 742., 150.)
        } else if SECOND {
            (340., 750., 144.)
        } else {
            (340., 757., 136.)
        };
        let x = MOUTH + (a - 0.5) * width;
        // Recess the extensions behind the jaw and neck even when tilted.
        let back = 92. - 135. * smooth(((x - MOUTH).abs() - 110.) / 43.);
        oral(
            x,
            top + b * height,
            back,
            tint(
                [54., 16., 23.],
                (0.31 + 0.51 * bell((x - MOUTH) / 58.)) * (0.52 + 0.96 * b) * (1. - 0.23 * release),
            ),
        )
    });
    s.material = 2;
    if pass >= 7 {
        // A recessed tongue body fills the floor of the mouth. The blade
        // travels separately to pass the incisor edge on dental consonants.
        let reach = smooth((tongue - 0.10) / 0.83);
        let trough = 797. + 0.34 * jaw + 1.3 * free + 9. * outward;
        let tip = trough + (795.8 + 0.04 * jaw - trough) * reach;
        s.patch(96, 44, false, |a, b| {
            let l = 2. * a - 1.;
            let arc = (1. - l * l).sqrt();
            let radius = 66. - 30. * reach + 8. * smooth(b * 3.);
            let x = MOUTH + l * radius + 1.6 * reach;
            let y = tip + (1. - arc) * (15. + 7. * reach) + 1.5 * bell(l * 7.) + b * 57. + l * 1.2;
            let z = 115. + arc * 10. + (53. * reach + 3.) * bell((b - 0.11) * 4.2) - 15. * b;
            let groove = bell((l + 0.04) * 9.) * bell((b - 0.24) * 4.);
            let gleam = bell((b - 0.17 + 0.04 * l) * 21.) * bell((l.abs() - 0.33) * 5.);
            let shade = (0.22 + 0.64 * arc + 0.23 * reach)
                * (0.47 + 0.53 * bell((b - 0.26) * 4.5))
                * (1. - 0.14 * groove - 0.33 * outward
                    + 0.16 * gleam
                    + 0.022 * (l * 28. + b * 19.).sin())
                * (0.46 + 0.54 * smooth(b * 9.) + 0.28 * reach * (1. - smooth(b * 9.)));
            // Surface detail stays in tongue coordinates while the blade moves.
            let grain = (87. * l + 18. * b).sin() * (32. * l - 75. * b).cos();
            let ridge = bell((l.abs() - 0.21 + 0.05 * b) * 7.);
            let shade = shade
                * (0.88 + 0.12 * reach + 0.07 * ridge + 0.062 * grain)
                * (0.56 + 0.44 * smooth(gap / 21.));
            oral(x, y, z, tint([181., 78., 84.], shade))
        });
    } else {
        s.patch(56, 26, false, |a, b| {
            let l = 2. * a - 1.;
            let arc = (1. - l * l).sqrt();
            let x = MOUTH + l * (57. - (if SECOND { 15. } else { 22. }) * tongue);
            let tip = 6. * release - 0.9 * tongue
                + 5. * outward
                + if SECOND {
                    799. + 0.25 * jaw - 7.6 * tongue + 13. * outward
                } else {
                    798. + 0.31 * jaw - 7.7 * tongue
                };
            let y = tip
                + 13. * (1. - arc)
                + b * (27. + 0.31 * jaw) * arc
                + 1.6 * bell(l * 7.) * (1. - b)
                + 0.85 * l;
            let shade = (0.46 + 0.52 * tongue + 0.22 * arc
                - if SECOND { 0.21 * outward } else { 0. })
                * (0.43 + 0.54 * bell((b - 0.39) * 3.5) + 0.13 * bell((b - 0.14) * 13.))
                * (1. - 0.16 * bell(l * 9.) - 0.056 * bell((l.abs() - 0.35) * 8.));
            oral(
                x,
                y,
                129. + arc * 8. + tongue * 34. + 4.5 * bell((b - 0.18) * 6.),
                tint([182., 85., 90.], shade),
            )
        });
    }
    for bottom in [false, true] {
        s.material = if bottom { 4 } else { 3 };
        for side in [-1., 1.] {
            let mut edge = 0.;
            for (i, w) in [26., 21., 17., 15., 13.].iter().enumerate() {
                let offset = side * [0.54, -0.83, 0.42, 0.33, -0.46][i];
                let width = if bottom {
                    [18., 17., 16., 14., 12.][i]
                } else {
                    *w
                } + offset;
                s.patch(22, 17, false, |a, b| {
                    let d = edge + width * a;
                    let x = MOUTH + side * d;
                    let l = 2. * a - 1.;
                    let yy = 1.85 * l.powi(6)
                        + [0., 1.85, 0.2, 1.85, 2.8][i]
                        + 0.00056 * d * d
                        + side * [0.25, -0.3, 0.3, 0., 0.][i];
                    // Adjacent tooth crowns have separate radii, lengths,
                    // bevel highlights and translucency along their edge.
                    let yy = if pass >= 7 {
                        2.65 * l.powi(4)
                            + [0., 2.25, 0.92, 2.8, 3.65][i]
                            + 0.0007 * d * d
                            + side * [0.37, -0.45, 0.5, 0.14, -0.45][i]
                            + 0.52 * l
                    } else {
                        yy
                    };
                    let cusp = [0.0, 0.5, 2.15, 0.92, 1.0][i] * bell((l + 0.12) * 1.65);
                    let yy = 0.84 * yy - cusp + 0.24 * (0.31 * d + side).sin();
                    let y = if bottom {
                        801. + jaw * 0.88
                            + yy
                            + 11. * outward
                            + if pass >= 7 {
                                5.4 * release + 6. * outward
                            } else {
                                0.
                            }
                            + (1. - b) * 25.
                    } else {
                        798.5 - yy - (1. - b) * 26.
                    };
                    let shade = (0.985 - 0.65 * (d / 86.).powi(2) - 0.126 * l.powi(8))
                        * (0.34 + 0.66 * smooth(b * 1.24) - 0.07 * bell((b - 1.) / 0.085))
                        * ((0.72 + 0.28 * clamp(show / 3.)) * (1. - 0.83 * outward))
                        * (if bottom {
                            (if pass >= 7 { 0.64 } else { 0.48 }) - 0.25 * outward
                        } else {
                            1.
                        })
                        * (0.958
                            + 0.054 * bell((l + 0.35) * 2.7)
                            + 0.032 * bell((b - 0.67) * 8.) * bell(l * 1.8)
                            - 0.013 * side * l);
                    let shade = if pass >= 7 {
                        let edge = 0.11 * bell((b - 1.) * 13.) + 0.10 * l.powi(6);
                        let glint = 0.058 * bell((b - 0.72) * 9.) * bell((l + 0.16) * 3.);
                        let arch = 1. - 0.35 * smooth((d - 34.) / 50.);
                        let shadow = 1. - 0.12 * bite - 0.08 * tongue - 0.16 * (1. - open);
                        shade * (0.98 - edge + glint) * shadow * arch
                    } else {
                        shade
                    };
                    // Matte dentin under translucent enamel. Anchor highlights
                    // to the curved crown, with a small view-dependent offset.
                    let glint = bell((l + 0.29 * side - yaw * 3.4) * 4.6)
                        * bell((b - 0.74 - 0.08 * l) * 10.);
                    let edge = smooth((b - 0.86) / 0.14);
                    let warm = [0., 2., 6., 5., 4.][i] + 5. * (1. - b);
                    let shade = (shade
                        * (0.901 + 0.019 * side - 0.013 * i as f32 + 0.016 * (d * 1.27 + b).sin())
                        + 0.058 * glint)
                        * dental_light(gap, bite, d);
                    oral(
                        x,
                        y,
                        (if bottom {
                            if pass >= 7 {
                                152. - 0.19 * jaw
                            } else {
                                144. - 0.42 * jaw
                            }
                        } else {
                            167.
                        }) - 0.0038 * d * d
                            - 2.3 * l * l,
                        tint(
                            if pass >= 7 {
                                [
                                    238. - 6. * edge,
                                    228. - warm,
                                    215. + 11. * edge - warm * 1.8,
                                ]
                            } else {
                                [246., 236., 227.]
                            },
                            shade,
                        ),
                    )
                });
                edge += width;
            }
        }
    }
    let (sj, cj) = ((jaw - slide) / 321.).sin_cos();
    s.material = 0;
    let (left, right, top, base) = if let Some(f) = s.stage {
        (
            (-32. - f.x) / f.sx,
            (1232. - f.x) / f.sx,
            (-48. - f.y) / f.sy,
            (1540. - f.y) / f.sy,
        )
    } else {
        (-26., 1226., -40., 1519.)
    };
    // Keep the original tessellation density near the lips. The torso needs
    // fewer vertices because breathing fades out below the collar.
    let stage = s.stage.is_some();
    for bottom in [false, true] {
        s.patch(
            if stage { 360 } else { 320 },
            if bottom { 167 } else { 207 },
            true,
            |a, b| {
                let u = if stage {
                    let t = 2. * a - 1.;
                    let edge = if t < 0. { 600. - left } else { right - 600. };
                    600. + t * (600. + (edge - 600.) * t.powi(4))
                } else {
                    left + (right - left) * a
                };
                let mid = seam(u);
                let v = if bottom {
                    mid + if stage {
                        b * (600. + (base - mid - 600.) * b.powi(4))
                    } else {
                        (base - mid) * b
                    }
                } else {
                    top + (mid - top) * b
                };
                let dx = u - MOUTH;
                let dy = v - mid;
                let face = clamp(1. - (dx / 312.).powi(2) - ((v - 538.) / 494.).powi(2)).sqrt();
                let mut z = 227. * face
                    + 70. * bell(dx / 59.) * bell((v - 665.) / 100.)
                    + 32. * bell(dx / 105.) * bell(dy / 63.);
                let (mut x, mut y) = (u, v);
                let side = smooth((268. - dx.abs()) / 131.);
                let border = if SECOND {
                    946. - 128. * (dx.abs() / 198.).min(1.).powf(2.15)
                } else {
                    FIT.get().map_or(959., |f| f.p[5]) - 158. * (dx.abs() / 217.).min(1.).powf(1.73)
                };
                let mass = (smooth((v - 605.) / 204.) * (1. - side)
                    + side * smooth((v - 727.) / 132.))
                    * smooth((if SECOND { 249. } else { 270. } - dx.abs()) / 74.)
                    * attachment(v, border, jaw);
                let chin = smooth((v - 796.) / 111.) * side;
                let depth = z * (1. - chin) + chin * (199. - 0.0019 * dx * dx);
                let jaw_y = (slide + (v - 593.) * (cj - 1.) + (depth + 122.) * sj) * mass;
                z += (forward - (v - 593.) * sj + (depth + 122.) * (cj - 1.)) * mass;
                x -= dx * mass * jaw * 0.00032;
                let corner =
                    bell((dx.abs() - if SECOND { 99. } else { 91. }) / 41.) * bell(dy / 56.);
                let cheek = bell((dx.abs() - 144.) / 82.) * bell((v - 679.) / 99.);
                let arc = dome(dx);
                let bow = (1.5 * bell(dx / 13.) - 0.92 * bell((dx.abs() - 21.) / 11.)) * open;
                // Free the upper lip to elevate over fixed incisors. Use a broader
                // upper lip arc and let the lower lip roll up on F and V.
                let reveal = (3.25 + 3.25 * cheek_lift + 1.55 * muscle.wide)
                    * lip_drive
                    * (1. - bite)
                    * (1. - 0.55 * tongue);
                let lift = reveal
                    + if SECOND {
                        show * 2.93 + 0.60 * bow - 3.2 * outward - 1.2 * bite
                    } else {
                        show * 2.82 + 0.65 * bow - 2.4 * outward - bite
                    };
                let joint = (0.22 * jaw + 7.2 * muscle.load + 1.8 * rounding + corner_seal
                    - 4.0 * cheek_lift)
                    * bell(dx / 141.);
                let joint = if SECOND {
                    joint + rounding * 1.6 * bell((dx.abs() - 73.) / 52.)
                } else {
                    joint
                };
                let upper = joint + arc * (1.6 * seal - lift + 1.2 * bite - joint);
                let lip_y = if bottom {
                    upper + arc * (gap + 0.92 * reveal + 0.24 * bite + free * (1. - arc) * 6.)
                } else {
                    upper - arc * (1. - arc) * lip_drive * (5.5 + 1.8 * release)
                };
                let mask =
                    smooth((182. - dx.abs()) / 83.) * bell(dy / if bottom { 70. } else { 44. });
                // Roll the lower vermilion outward and spread the stretch into
                // the chin pad so a broad vowel cannot flatten the lower lip.
                let mask = if bottom {
                    mask + (1. - mask) * free * bell(dy / 82.) * arc
                } else {
                    mask
                };
                y += jaw_y * (1. - mask) + mask * lip_y;
                if bottom {
                    z += (4.2 * free - 3.1 * bite) * bell(dy / 25.) * arc;
                    y += 1.75 * free * bell((dy - 24.) / 22.) * arc;
                }
                let oral_w = bell(dx / if SECOND { 155. } else { 136. }) * bell(dy / 68.);
                x -= dx
                    * ((if SECOND { 0.445 } else { 0.387 }) * (stretch + rounding)
                        + 0.012 * corner_release
                        + 0.044 * corner_bite)
                    * oral_w;
                z += 19. * outward * oral_w + bite * arc * if bottom { -7. } else { 0.8 };
                // The corners release inward on open vowels. Spread the load over
                // the lower cheek and allow the pad to follow the expression.
                let pad = bell((dx.abs() - 148.) / 88.) * bell((v - 642.) / 81.);
                let lower = bell((dx.abs() - 131.) / 74.) * bell((v - 795.) / 109.);
                let narrow = 0.021 * support + 0.020 * rounding;
                let tension = cheek_lift * (if SECOND { 0.85 } else { 1.11 });
                let fold =
                    bell((dx.abs() - (94. + 0.47 * (v - 706.))) / 23.) * bell((v - 741.) / 66.);
                x += dx.signum() * (4.7 * tension * cheek - 3.4 * rounding * lower);
                y -= tension * (6.8 * cheek + 3.9 * pad + 1.3 * corner);
                z += tension * (7.8 * cheek - 3. * fold) - 3.6 * rounding * lower;
                x += dx.signum() * smile * (5.7 * corner + 2.3 * cheek);
                x -= dx * narrow * lower;
                y += 2.8 * support * lower - 2.7 * (cheeks + 0.55 * spread) * pad;
                z += 4.2 * cheeks * pad - 4.8 * soften * lower;
                y -= smile * (12.1 * corner + 5.0 * cheek);
                z += 5. * smile * cheek;
                y += cheek * (0.069 * jaw + 1.4 * round);
                x -= cheek * dx * 0.016 * round;
                let mut shade = 1. + 0.0025 * yaw * dx * face;
                if pass >= 8 {
                    let bias = lead * (dx / 103.).clamp(-1., 1.);
                    let strain = muscle.wide * 0.64 + 0.42 * tension + 0.24 * cheeks;
                    let pull = (1. - muscle.round) * strain;
                    let compression = muscle.load * (1. - 0.68 * muscle.round);
                    let side = (dx / 49.).clamp(-1., 1.);
                    let jowl = bell((dx.abs() - 158.) / 55.) * bell((v - 761.) / 91.);
                    let apple = bell((dx.abs() - 162.) / 77.) * bell((v - 625.) / 68.);
                    let high = (1. + 0.34 * bias) * pull;
                    // Let the lower cheek descend and narrow as the upper pad
                    // rises. This gives the nasolabial fold a soft changing edge.
                    x += side
                        * (high * (2.0 * apple + 2.6 * corner)
                            - compression * (4.3 * jowl + 1.4 * lower));
                    y += compression * (5.1 * jowl + 1.8 * lower)
                        - high * (5.2 * apple + 2.7 * cheek)
                        - bias * corner * (2.6 * strain + 2.25 * compression + 1.3 * muscle.round);
                    z += high * (5.8 * apple - 1.8 * fold) - compression * 4.8 * jowl;
                    shade *=
                        1. + high * (0.042 * apple - 0.041 * fold) - 0.042 * compression * jowl;
                    let wing = bell((dx.abs() - 48.) / 24.) * bell((v - 700.) / 23.);
                    x += side * wing * (1.36 * high + 0.84 * compression);
                    y -= wing * (1.6 * high + 1.3 * compression);
                }
                shade *= 1. - 0.082 * support * chin_light(dx, v, border);
                shade *= 1. + smile * (0.043 * cheek - 0.064 * corner) - 0.022 * rounding * corner;
                shade *= 1.
                    + tension * (0.049 * pad - 0.066 * fold - 0.04 * lower)
                    + 0.018 * rounding * cheek;
                let left = u < 586.;
                let (ex, line) = eye(u);
                let q = (u - ex) / 55.;
                let rel = v - line;
                let eye_w = bell(q * 0.85);
                // Raise the outer cheek and ease the lower lid into a stressed vowel.
                let squint = clamp(0.34 * cheeks + 0.56 * cheek_lift - 0.16 * widen);
                let outer = bell((dx.abs() - 165.) / 65.) * bell((rel - 34.) / 56.);
                y -= 3.6 * squint * outer;
                shade *=
                    1. + 0.031 * squint * outer - 0.023 * squint * eye_w * bell((rel - 26.) / 10.);
                y -= (if left { 2.03 } else { 1.72 })
                    * brow
                    * bell(q * 0.64)
                    * bell((v - line + 50.) / 56.)
                    * smooth((-rel - 13.) / 28.);
                let accent = expression * (if left { -lead } else { lead });
                let brow_pad =
                    bell(q * 0.78) * bell((rel + 55.) / 34.) * smooth((-rel - 15.) / 25.);
                y -= accent * (0.36 * brow + 0.8 * cheeks) * brow_pad;
                y -= expression * (1.25 + 0.34 * accent) * squint * eye_w * bell((rel - 22.) / 12.);
                let mut sample = v;
                let mut tex_x = u;
                if q.abs() < 1.25 && rel.abs() < 60. {
                    let iris = bell((u - ex) / 28.) * bell(rel / 16.);
                    tex_x -= gaze * iris * (1. - blink);
                    sample -= expression
                        * (nod * 22. - 0.18 * widen).clamp(-1.6, 1.6)
                        * iris
                        * (1. - blink);
                    y -= eye_w
                        * (1. - blink)
                        * (1.94 * widen * bell((rel + 16.) / 11.)
                            + (3.6 * cheeks + 3.2 * cheek_lift) * bell((rel - 20.) / 12.));
                }
                // Neutralize the original upward seam at wide openings, retaining
                // the head tilt. Leave the smile untouched at rest.
                if SECOND {
                    let target = 792.2 - 0.064 * dx;
                    y += (target - mid)
                        * 0.64
                        * soften
                        * bell(dy / 46.)
                        * smooth((130. - dx.abs()) / 38.);
                }
                // Darken the inner rim where the lip turns into the mouth.
                let rim = bell(dy / 5.5) * arc;
                if pass >= 7 {
                    let crease = bell((dx.abs() - half * 0.91) / 14.) * bell(dy / 10.);
                    shade *= 1. - 0.16 * open * crease - 0.12 * rim * open;
                    if bottom {
                        shade *= 1. + 0.046 * free * arc * bell((dy - 18.) / 11.);
                    }
                }
                shade *= 1. - (0.12 + 0.10 * rounding) * open * rim;
                let lip_w = bell(dy / 11.) * arc;
                if bottom {
                    sample += bite * arc * 7.9 * bell(dy / 22.);
                }
                if SECOND {
                    shade *= 1. - 0.07 * lip_w * open;
                }
                sample += if bottom { 3.5 } else { -2.5 } * lip_w * clamp(gap / 9.);
                shade *= 1. - 0.12 * lip_w * open;
                shade = 1. + portrait_light(dx, v) * (shade - 1.);
                project(x, y, z, tex_x, sample, [shade; 3])
            },
        );
    }
}

fn main() -> io::Result<()> {
    let args: Vec<_> = env::args().collect();
    if args.len() > 3 {
        assert!(
            !SECOND,
            "Use the neutral portrait profile with automatic fitting"
        );
        let p: Vec<f32> = fs::read_to_string(&args[3])?
            .split_whitespace()
            .map(|s| s.parse().expect("fit number"))
            .collect();
        assert!(
            p.len() == 47
                && p.iter().all(|v| v.is_finite())
                && (65.0..=118.).contains(&p[4])
                && (890.0..=1010.).contains(&p[5])
                && p[6..].iter().all(|v| (746.0..=846.).contains(v))
        );
        assert!(FIT
            .set(Fit {
                p: p.try_into().unwrap()
            })
            .is_ok());
    }
    let pass = 10;
    let tex = fs::read(&args[1])?;
    let stage = if args.len() == 9 {
        let n = |i: usize| args[i].parse::<f32>().expect("slide framing");
        let f = Stage {
            sx: n(4),
            sy: n(5),
            x: n(6),
            y: n(7),
            transparent: args[8] == "alpha",
        };
        assert!((0.35..=1.).contains(&f.sx) && (0.35..=1.).contains(&f.sy));
        let [l, t, r, b] = f.bounds();
        assert!(l < r && r < W && t < b && b < H);
        Some(f)
    } else {
        None
    };
    let mouth = stage.map_or([380, 688, 800, 928], Stage::bounds);
    let [l, t, r, b] = mouth;
    assert_eq!(tex.len(), W * H * if stage.is_some() { 4 } else { 3 });
    let poses: Vec<[f32; 18]> = fs::read_to_string(&args[2])?
        .lines()
        .map(|line| {
            let p: Vec<f32> = line
                .split_whitespace()
                .map(|x| x.parse().unwrap())
                .collect();
            p.try_into().unwrap()
        })
        .collect();
    let poses = condition(&poses);
    let folds = std::sync::Arc::new(fold_map(&tex));
    let n = std::thread::available_parallelism().map_or(1, |x| (x.get() / 2).clamp(1, 8));
    // Bound memory to a pair of buffered frames per worker and emit in time order.
    std::thread::scope(|scope| -> io::Result<()> {
        let mut readers = Vec::new();
        for worker in 0..n {
            let (tx, rx) = std::sync::mpsc::sync_channel(1);
            readers.push(rx);
            let frames = &poses;
            let mut screen = Screen {
                folds: folds.clone(),
                relax: 0.,
                blink: 0.,
                rgb: vec![[0.; 3]; W * H],
                depth: vec![0.; W * H],
                stage,
                mouth,
                alpha: vec![0; if stage.is_some() { W * H } else { 0 }],
                visible: vec![0; (r - l) * (b - t)],
                material: 0,
                tex: tex.clone(),
            };
            scope.spawn(move || {
                for (i, pose) in frames.iter().enumerate().skip(worker).step_by(n) {
                    render(&mut screen, *pose, muscles(frames, i), pass);
                    // Fail the job if a seam exposes unpainted background.
                    for y in t..b {
                        assert!(
                            screen.depth[y * W + l..y * W + r]
                                .iter()
                                .all(|z| *z > -999.),
                            "Uncovered mouth surface on frame {}",
                            i
                        );
                    }
                    let mut data = Vec::with_capacity(W * H * 3);
                    screen.pixels(&mut data);
                    let mut counts = [0usize; 5];
                    for m in &screen.visible {
                        counts[*m as usize] += 1;
                    }
                    if tx.send((data, counts)).is_err() {
                        break;
                    }
                }
            });
        }
        let mut stdout = io::stdout().lock();
        let mut trace = env::var_os("AVATAR_TRACE")
            .map(fs::File::create)
            .transpose()?;
        for i in 0..poses.len() {
            let (data, c) = readers[i % n].recv().map_err(io::Error::other)?;
            stdout.write_all(&data)?;
            if let Some(f) = &mut trace {
                writeln!(f, "{i},{},{},{},{}", c[1], c[2], c[3], c[4])?;
            }
        }
        Ok(())
    })
}

#[cfg(test)]
mod tests {
    use super::*;
    #[test]
    fn occlusion_at_lip_contact() {
        assert!(dental_light(1., 0., 0.) < 0.18);
        assert!(dental_light(9., 1., 0.) > dental_light(9., 0., 0.));
        assert!(dental_light(36., 0., 70.) < dental_light(36., 0., 0.));
    }
    #[test]
    fn constrained_vowel_travel() {
        for n in 0..=30 {
            let g = n as f32;
            for (r, b, t, s) in [(0., 1., 0., 0.), (0., 0., 0., 1.), (1., 0., 0., 0.)] {
                assert_eq!(vowel(g, r, b, t, s), 0.);
            }
            let (travel, slide, forward) = hinge(g, vowel(g, 0., 0., 0., 0.));
            assert!(travel <= 42. && slide <= travel && forward <= 8.5);
        }
        assert_eq!(hinge(0., 0.), (0., 0., 0.));
    }
    #[test]
    fn background_does_not_receive_jaw_light() {
        for y in 605..1060 {
            let v = y as f32;
            for sign in [-1., 1.] {
                for x in 128..300 {
                    let dx = sign * x as f32;
                    assert_eq!(chin_light(dx, v, v - 15.), 0.);
                    if x >= 192 || (x >= 155 && y >= 750) {
                        assert_eq!(portrait_light(dx, v), 0.);
                    }
                }
            }
        }
        assert_eq!(chin_light(0., 953., 938.), 1.);
        assert_eq!(portrait_light(0., 953.), 1.);
        assert_eq!(portrait_light(-100., 796.), 1.);
    }
    #[test]
    fn localized_jaw_weight() {
        for border in [959., 946., 830.] {
            for j in 0..=42 {
                let jaw = j as f32;
                assert!(attachment(border, border, jaw) > 0.87);
                assert_eq!(attachment(border + 75., border, jaw), 0.);
                // The neck transition remains ordered in projection.
                for v in -10..80 {
                    let y = border + v as f32;
                    let dy = attachment(y + 1., border, jaw) - attachment(y, border, jaw);
                    assert!(1. + jaw * dy > 0.10);
                }
            }
        }
    }
    #[test]
    fn fast_and_slow_channels() {
        let mut poses = [[0.; 18]; 9];
        poses[4] = [1.; 18];
        poses[4][0] = 20.;
        let new = condition(&poses);
        assert!(new[4][0] > new[3][0] && new[3][0] > new[2][0]);
        assert_eq!(new[4][0], new[4][0].min(10.));
        for (a, b) in poses.iter().zip(new.iter()) {
            assert_eq!(&a[1..8], &b[1..8]);
            assert_eq!(a[17], b[17]);
        }
    }
    #[test]
    fn steady_rest_and_real_contacts() {
        let rest = [[0.; 18]; 2];
        assert_eq!(&condition(&rest), &rest);
        let path = if SECOND {
            "build/visual_speech/poses.txt"
        } else {
            "build/performance.txt"
        };
        let poses: Vec<[f32; 18]> = fs::read_to_string(path)
            .unwrap()
            .lines()
            .map(|s| {
                s.split_whitespace()
                    .map(|x| x.parse().unwrap())
                    .collect::<Vec<_>>()
                    .try_into()
                    .unwrap()
            })
            .collect();
        let filtered = condition(&poses);
        let speed = |a: &[[f32; 18]]| {
            let mut steps: Vec<_> = a.windows(2).map(|w| (w[1][0] - w[0][0]).abs()).collect();
            steps.sort_by(f32::total_cmp);
            steps[steps.len() * 95 / 100]
        };
        println!(
            "95th percentile jaw step reduction {:.1}%",
            100. * (1. - speed(&filtered) / speed(&poses))
        );
        assert!(speed(&filtered) < 0.75 * speed(&poses));
        for (a, b) in poses.iter().zip(filtered.iter()) {
            assert_eq!(&a[1..8], &b[1..8]);
            assert!(b[0] * 2.19 < 42.);
        }
    }
}
