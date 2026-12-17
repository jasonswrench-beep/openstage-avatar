// SPDX-License-Identifier: Apache-2.0
// Portrait test. Orthographic camera, skinned relief mesh and articulated oral cavity.
// Input: 1200 by 1490 RGB texture and whitespace-separated pose vectors. Output: raw RGB.
use std::{
    env, fs,
    io::{self, Write},
};
// The second portrait has a shorter lower face and an asymmetric smile.
const SECOND: bool = cfg!(second_portrait);
const MOUTH: f32 = if SECOND { 596. } else { 589. };
fn eye(u: f32) -> (f32, f32) {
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
struct Screen {
    blink: f32,
    rgb: Vec<Color>,
    depth: Vec<f32>,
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
                let mut color: Color =
                    std::array::from_fn(|i| a.c[i] * p + b.c[i] * q + c.c[i] * r);
                if textured {
                    let u = (a.u * p + b.u * q + c.u * r).clamp(0., 1198.999);
                    let v = (a.v * p + b.v * q + c.v * r).clamp(0., 1488.999);
                    let mut v = v;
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
                                if SECOND {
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
                    let j = (v as usize * W + u as usize) * 3;
                    let (tx, ty) = (u.fract(), v.fract());
                    for i in 0..3 {
                        let row = |k| {
                            self.tex[j + i + k] as f32 * (1. - tx)
                                + self.tex[j + i + k + 3] as f32 * tx
                        };
                        let mut value = row(0usize) * (1. - ty) + row(W * 3) * ty;
                        if SECOND && lid_blend > 0. {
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
                let v = f(x as f32 / nx as f32, y as f32 / ny as f32);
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
    }
    result
}
// Limit jaw skinning to the submental fold. The width scales with travel,
// so the moving chin never folds the surface over the stationary neck.
fn attachment(v: f32, border: f32, jaw: f32) -> f32 {
    let width = 32. + jaw * 0.98;
    smooth((border + width - v) / (width + 8.))
}
fn render(s: &mut Screen, pose: [f32; 18]) {
    let [jaw, gap, round, show, bite, tongue, seal, blink, nod, yaw, roll, brow, cheeks, widen, shift, rise, gaze, chest] =
        pose;
    s.blink = blink;
    s.depth.fill(-1000.);
    s.rgb.fill([224., 227., 229.]);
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
    let outward = round.max(0.);
    let open = clamp(gap / 8.);
    let jaw = jaw * 2.19;
    let gap = gap * (2.02 + 0.09 * open);
    let release = smooth((gap - 6.) / 38.);
    let spread = (-round).max(0.) * 3.6;
    let support = clamp(jaw / 31.);
    let soften = (release * 0.72 + outward * 0.88 + support * 0.28).min(1.);
    let smile = if SECOND {
        cheeks * (0.66 - 0.54 * soften) - 1.23 * soften - 0.27 * seal + 0.25 * spread
    } else {
        cheeks * (0.96 - 0.74 * soften) - 0.35 * soften + 0.22 * spread
    };
    let half = if SECOND {
        94. - 25. * outward - 6. * release
    } else {
        85. - 20. * outward - 4. * release
    };
    let dome =
        |dx: f32| clamp(1. - (dx / half).powi(2)).powf(0.86 - 0.22 * release - 0.1 * outward);
    let oral = |x: f32, y: f32, z, c| {
        // Align the teeth to the head tilt, independently of the smile.
        let y = if SECOND {
            y - 4.8 - 0.067 * (x - MOUTH)
        } else {
            y
        };
        project(x, y, z, x, y, c)
    };
    // Mouth in depth, fixed upper arcade, lower teeth following the mandible.
    s.patch(40, 20, false, |a, b| {
        let x = MOUTH + (a - 0.5) * if SECOND { 229. } else { 203. };
        oral(
            x,
            if SECOND {
                757. + b * 112.
            } else {
                769. + b * 93.
            },
            92.,
            tint(
                [61., 19., 26.],
                (0.50 + 0.33 * bell((x - MOUTH) / 61.)) * (0.93 + 0.24 * b),
            ),
        )
    });
    s.patch(56, 26, false, |a, b| {
        let l = 2. * a - 1.;
        let arc = (1. - l * l).sqrt();
        let x = MOUTH + l * (57. - (if SECOND { 15. } else { 22. }) * tongue);
        let tip = 2. * release - 1.4 * tongue
            + if SECOND {
                799. + 0.25 * jaw - 7.6 * tongue + 13. * outward
            } else {
                798. + 0.31 * jaw - 7.7 * tongue
            };
        let y = tip + 17. * (1. - arc) + b * (25. + 0.29 * jaw) * arc;
        let shade = (0.56 + 0.37 * tongue + 0.24 * arc - if SECOND { 0.21 * outward } else { 0. })
            * (0.57 + 0.38 * bell((b - 0.38) * 3.7))
            * (1. - 0.13 * bell(l * 10.));
        oral(
            x,
            y,
            129. + arc * 8. + tongue * 36.,
            tint([182., 85., 90.], shade),
        )
    });
    for bottom in [false, true] {
        for side in [-1., 1.] {
            let mut edge = 0.;
            for (i, w) in [26., 21., 17., 15., 13.].iter().enumerate() {
                let width = if bottom { w * 0.82 } else { *w };
                s.patch(16, 10, false, |a, b| {
                    let d = edge + width * a;
                    let x = MOUTH + side * d;
                    let l = 2. * a - 1.;
                    let yy = 1.5 * l.powi(6) + [0., 1.6, 0.3, 2.1, 3.2][i] + 0.00078 * d * d;
                    let y = if bottom {
                        801. + jaw * 0.88 + yy + (1. - b) * 25.
                    } else {
                        797.2 - yy - (1. - b) * 24.
                    };
                    let shade = (0.93 - 0.54 * (d / 86.).powi(2) - 0.16 * l.powi(8))
                        * (0.44 + 0.56 * b)
                        * (0.84 + 0.16 * clamp(show / 3.))
                        * (if bottom { 0.56 - 0.32 * outward } else { 1. })
                        * (0.96 + 0.04 * bell((l + 0.4) * 3.));
                    oral(
                        x,
                        y,
                        (if bottom { 144. - 0.42 * jaw } else { 167. })
                            - 0.0038 * d * d
                            - 2.3 * l * l,
                        tint([245., 229., 211.], shade),
                    )
                });
                edge += width;
            }
        }
    }
    let (sj, cj) = (jaw / 321.).sin_cos();
    for bottom in [false, true] {
        s.patch(320, if bottom { 167 } else { 207 }, true, |a, b| {
            let u = -26. + 1252. * a;
            let mid = seam(u);
            let v = if bottom {
                mid + (1519. - mid) * b
            } else {
                -40. + (mid + 40.) * b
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
                959. - 158. * (dx.abs() / 217.).min(1.).powf(1.73)
            };
            let mass = (smooth((v - 605.) / 204.) * (1. - side) + side * smooth((v - 727.) / 132.))
                * smooth((if SECOND { 249. } else { 270. } - dx.abs()) / 74.)
                * attachment(v, border, jaw);
            let chin = smooth((v - 796.) / 111.) * side;
            let depth = z * (1. - chin) + chin * (199. - 0.0019 * dx * dx);
            let jaw_y = ((v - 593.) * (cj - 1.) + (depth + 122.) * sj) * mass;
            z += (-(v - 593.) * sj + (depth + 122.) * (cj - 1.)) * mass;
            x -= dx * mass * jaw * 0.00032;
            let corner = bell((dx.abs() - if SECOND { 99. } else { 91. }) / 41.) * bell(dy / 56.);
            let cheek = bell((dx.abs() - 144.) / 82.) * bell((v - 679.) / 99.);
            let arc = dome(dx);
            let bow = (1.5 * bell(dx / 13.) - 0.92 * bell((dx.abs() - 21.) / 11.)) * open;
            let lift = if SECOND {
                show * 2.90 + bow - 3.2 * outward + 0.34 * bite
            } else {
                show * 2.76 + bow - 2.4 * outward
            };
            let joint = (0.24 * jaw + 2.6 * outward + seal) * bell(dx / 141.);
            let joint = if SECOND {
                joint + outward * 5. * bell((dx.abs() - 73.) / 52.)
            } else {
                joint
            };
            let lip_y = joint * (1. - arc)
                + arc * (1.6 * seal - lift + 1.8 * bite)
                + if bottom { gap * arc } else { 0. };
            let mask = smooth((182. - dx.abs()) / 83.) * bell(dy / if bottom { 70. } else { 44. });
            y += jaw_y * (1. - mask) + mask * lip_y;
            let oral_w = bell(dx / if SECOND { 155. } else { 136. }) * bell(dy / 68.);
            x -= dx * ((if SECOND { 0.49 } else { 0.408 }) * round + 0.026 * release) * oral_w;
            z += 19. * outward * oral_w + bite * arc * if bottom { -7. } else { 0.8 };
            // The corners release inward on open vowels. Spread the load over
            // the lower cheek and allow the pad to follow the expression.
            let pad = bell((dx.abs() - 148.) / 88.) * bell((v - 642.) / 81.);
            let lower = bell((dx.abs() - 131.) / 74.) * bell((v - 795.) / 109.);
            let narrow = 0.026 * support + 0.024 * outward;
            x += dx.signum() * smile * (5.7 * corner + 2.3 * cheek);
            x -= dx * narrow * lower;
            y += 2.8 * support * lower - 2.7 * (cheeks + 0.55 * spread) * pad;
            z += 4.2 * cheeks * pad - 4.8 * soften * lower;
            y -= smile * (12.1 * corner + 5.0 * cheek);
            z += 5. * smile * cheek;
            y += cheek * (0.069 * jaw + 1.4 * round);
            x -= cheek * dx * 0.016 * round;
            let mut shade = 1. + 0.0025 * yaw * dx * face;
            shade *= 1. - 0.082 * support * bell((v - border - 15.) / 21.) * side;
            shade *= 1. + smile * (0.043 * cheek - 0.10 * corner) - 0.09 * outward * corner;
            let left = u < 586.;
            let (ex, line) = eye(u);
            let q = (u - ex) / 55.;
            let rel = v - line;
            let eye_w = bell(q * 0.85);
            y -= (if left { 2.03 } else { 1.72 })
                * brow
                * bell(q * 0.64)
                * bell((v - line + 50.) / 56.)
                * smooth((-rel - 13.) / 28.);
            let mut sample = v;
            let mut tex_x = u;
            if q.abs() < 1.25 && rel.abs() < 60. {
                let iris = bell((u - ex) / 28.) * bell(rel / 16.);
                tex_x -= gaze * iris * (1. - blink);
                y -= eye_w
                    * (1. - blink)
                    * (1.94 * widen * bell((rel + 16.) / 11.)
                        + 3.6 * cheeks * bell((rel - 20.) / 12.));
            }
            let lip_w = bell(dy / 11.) * arc;
            if bottom {
                sample += bite * arc * 5.3 * bell(dy / 22.);
            }
            if SECOND {
                shade *= 1. - 0.07 * lip_w * open;
            }
            sample += if bottom { 3.5 } else { -2.5 } * lip_w * clamp(gap / 9.);
            shade *= 1. - 0.12 * lip_w * open;
            project(x, y, z, tex_x, sample, [shade; 3])
        });
    }
}

fn main() -> io::Result<()> {
    let args: Vec<_> = env::args().collect();
    let tex = fs::read(&args[1])?;
    assert_eq!(tex.len(), W * H * 3);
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
    let n = std::thread::available_parallelism().map_or(1, |x| (x.get() / 2).clamp(1, 8));
    // Bound memory to a pair of buffered frames per worker and emit in time order.
    std::thread::scope(|scope| -> io::Result<()> {
        let mut readers = Vec::new();
        for worker in 0..n {
            let (tx, rx) = std::sync::mpsc::sync_channel(1);
            readers.push(rx);
            let frames = &poses;
            let mut screen = Screen {
                blink: 0.,
                rgb: vec![[0.; 3]; W * H],
                depth: vec![0.; W * H],
                tex: tex.clone(),
            };
            scope.spawn(move || {
                for pose in frames.iter().skip(worker).step_by(n) {
                    render(&mut screen, *pose);
                    let mut data = Vec::with_capacity(W * H * 3);
                    screen.pixels(&mut data);
                    if tx.send(data).is_err() {
                        break;
                    }
                }
            });
        }
        let mut stdout = io::stdout().lock();
        for i in 0..poses.len() {
            let data = readers[i % n].recv().map_err(io::Error::other)?;
            stdout.write_all(&data)?;
        }
        Ok(())
    })
}

#[cfg(test)]
mod tests {
    use super::*;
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
