// SPDX-License-Identifier: Apache-2.0
// Harold prototype. Orthographic camera, skinned relief mesh and articulated oral cavity.
// Input: 512 square RGB texture and whitespace-separated pose vectors. Output: raw RGB.
use std::{
    env, fs,
    io::{self, Write},
};
const SIZE: usize = 512;
const SS: usize = 2;
const W: usize = SIZE * SS;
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
        let yb = a.y.max(b.y.max(c.y)).ceil().min(W as f32) as usize;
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
                    let u = (a.u * p + b.u * q + c.u * r).clamp(0., 510.999);
                    let v = (a.v * p + b.v * q + c.v * r).clamp(0., 510.999);
                    let j = (v as usize * 512 + u as usize) * 3;
                    let (tx, ty) = (u.fract(), v.fract());
                    for i in 0..3 {
                        let row = |k| {
                            self.tex[j + i + k] as f32 * (1. - tx)
                                + self.tex[j + i + k + 3] as f32 * tx
                        };
                        color[i] *= row(0usize) * (1. - ty) + row(1536) * ty;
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
        for y in 0..SIZE {
            for x in 0..SIZE {
                let k = 2 * (W * y + x);
                for i in 0..3 {
                    out.push(
                        ((self.rgb[k][i]
                            + self.rgb[k + 1][i]
                            + self.rgb[k + W][i]
                            + self.rgb[k + W + 1][i])
                            * 0.25
                            + 0.5) as u8,
                    );
                }
            }
        }
    }
}
fn render(s: &mut Screen, pose: [f32; 17]) {
    let [jaw, gap, round, show, bite, tongue, seal, blink, nod, yaw, roll, brow, cheeks, widen, shift, rise, gaze] =
        pose;
    s.depth.fill(-1000.);
    s.rgb.fill([255.; 3]);
    let (sn, cn) = nod.sin_cos();
    let (sy, cy) = yaw.sin_cos();
    let (sr, cr) = roll.sin_cos();
    let project = |x: f32, y: f32, z: f32, u: f32, v: f32, c: Color| {
        let weight = smooth((495. - v) / 97.) * smooth((233. - (u - 256.).abs()) / 90.);
        let torso = smooth((521. - v) / 113.);
        let (xx, yy) = (x - 256., y - 270.);
        let (xx1, zz1) = (cy * xx + sy * z, cy * z - sy * xx);
        let (yy1, zz2) = (cn * yy - sn * zz1, sn * yy + cn * zz1);
        V {
            x: 2. * (x + 0.5 + shift * torso + weight * (cr * xx1 - sr * yy1 - xx)),
            y: 2. * (y + 0.5 - rise * torso + weight * (sr * xx1 + cr * yy1 - yy)),
            z: zz2,
            u,
            v,
            c,
        }
    };
    let lip =
        |x: f32| 346.9 - 2.1 * ((x - 262.) / 46.).powi(2).min(1.) + 0.6 * ((x - 260.) / 20.).sin();
    let outward = round.max(0.);
    let voiced = clamp(gap / 12.);
    let half = 40. - 13. * outward - 3.5 * voiced;
    let dome = |x: f32| clamp(1. - ((x - 262.) / half).powi(2)).powf(0.72);
    let base = 347.;
    // Dark oral cavity behind the lips.
    let inside = |x, y, z, c| project(x, y, z, x, y, c);
    s.patch(30, 12, false, |a, b| {
        let x = 262. + (a - 0.5) * 110.;
        inside(
            x,
            331. + b * 54.,
            19.,
            tint([66., 22., 26.], 0.58 + 0.41 * bell((x - 262.) / 25.)),
        )
    });
    // Curved tongue, tip lifting for dental consonants.
    s.patch(48, 16, false, |a, b| {
        let l = 2. * a - 1.;
        let arc = (1. - l * l).sqrt();
        let tip = base + 0.26 * jaw + 1.0 - 3.85 * tongue;
        let y = tip + 7. * (1. - arc) + b * (11. + 0.37 * jaw) * arc;
        let x = 262. + l * (24. - 7. * tongue);
        let shade = (0.62 + 0.24 * tongue + 0.21 * arc)
            * (0.54 + 0.46 * bell((b - 0.40) * 3.8))
            * (1. - 0.10 * bell(l * 9.));
        inside(
            x,
            y,
            43. + arc * 6. + tongue * 21.,
            tint([166., 82., 79.], shade),
        )
    });
    // Separate upper incisors and canines behind a curved inner lip.
    let tooth_y = base + 0.50;
    for side in [-1., 1.] {
        let mut edge = 0.;
        for width in [12.5, 10., 8., 7., 6.] {
            s.patch(12, 8, false, |a, b| {
                let d = edge + a * width;
                let x = 262. + side * d;
                let center = (a - 0.5) * 2.;
                let y = tooth_y - 0.0014 * d * d - 0.65 * center.powi(6) - 13. * (1. - b);
                let shade = (0.9 - 0.48 * (d / 42.).powi(2) - 0.20 * center.powi(8))
                    * (0.50 + 0.50 * b)
                    * (0.76 + 0.24 * clamp(show / 4.));
                inside(
                    x,
                    y,
                    62. - 0.009 * d * d - 1.1 * center * center,
                    tint([228., 210., 192.], shade),
                )
            });
            edge += width;
        }
    }
    // Skin is split along the lip seam. Jaw opens about a hinge near the ears.
    let theta = jaw / 133.;
    let (sj, cj) = theta.sin_cos();
    for bottom in [false, true] {
        let rows = if bottom { 60 } else { 112 };
        s.patch(168, rows, true, |a, b| {
            let u = -6. + 524. * a;
            let mid = lip(u);
            let v = if bottom {
                mid + (517. - mid) * b
            } else {
                -6. + (mid + 6.) * b
            };
            let dx = u - 262.;
            let dy = v - mid;
            let face = clamp(1. - ((u - 254.) / 147.).powi(2) - ((v - 243.) / 211.).powi(2)).sqrt();
            let mut z = 89. * face
                + 27. * bell(dx / 24.) * bell((v - 295.) / 35.)
                + 7. * bell(dx / 55.) * bell(dy / 28.);
            let mut x = u;
            let mut y = v;
            let oral = bell(dx / 68.) * bell(dy / 36.);
            let corner = bell((dx.abs() - 42.) / 23.) * bell(dy / 32.);
            // Skin around the mandible follows a rigid hinge. Keep depth through
            // the chin tip instead of tapering the lever arm to zero at the beard.
            let side = smooth((136. - dx.abs()) / 77.);
            let chin = smooth((v - 339.) / 64.) * side;
            let ramus = smooth((v - 269.) / 96.);
            let center = smooth((v - 313.) / 60.);
            let border = 431. - 54. * (dx.abs() / 102.).min(1.).powi(2);
            let neck = smooth((v - border - 4.) / 59.);
            let mass = (ramus * (1. - side) + center * side)
                * smooth((133. - dx.abs()) / 35.)
                * (1. - neck);
            let depth = (1. - chin) * z + chin * (81. - 0.003 * dx * dx);
            let hinge = v - 267.;
            let jaw_dy = (hinge * (cj - 1.) + (depth + 52.) * sj) * mass;
            let jaw_dz = (-hinge * sj + (depth + 52.) * (cj - 1.)) * mass;
            z += jaw_dz;
            // Slight narrowing as the corners of the jaw recede, with the
            // ear, nose, throat and shirt held outside the bone's influence.
            x -= dx * mass * jaw * 0.00165;
            let arc = dome(u);
            let opening = smooth(gap / 5.);
            let bow = (bell(dx / 6.5) - 0.35 * bell((dx.abs() - 11.) / 6.)) * opening;
            let lift = show * 0.87 + 0.40 * bow - 0.85 * outward;
            let commissure = 0.29 * jaw + 1.7 * outward + 0.5 * seal;
            let joint = commissure * bell(dx / 73.) + 1.1 * seal * arc;
            // Lower lip follows the jaw except for parting, seals and F/V.
            // The upper and lower lips share the same position outside the opening.
            let lip_y = joint * (1. - arc)
                + arc * (1.45 * seal - lift)
                + if bottom { gap * arc } else { 0. };
            let mask = smooth((95. - dx.abs()) / 46.) * bell(dy / if bottom { 31. } else { 20. });
            y += jaw_dy * (1. - mask) + mask * lip_y;
            x -= dx * (0.445 * round + 0.038 * voiced) * oral;
            z += 10. * outward * oral + bite * arc * if bottom { -3. } else { 0.5 };
            // Shadow follows the underside of the jaw and spreads onto the throat.
            let mut shade = 1. + 0.007 * yaw * dx * face;
            shade *= 1. - 0.082 * clamp(jaw / 18.) * bell((v - border - 12.) / 12.) * side;

            let eyes = bell(((u - 214.).abs().min((u - 307.).abs())) / 22.);
            let side_bias = if u < 260. { 1.12 } else { 0.88 };
            let brow_w = side_bias
                * bell((dx.abs() - 48.) / 36.)
                * bell((v - 220.) / 38.)
                * smooth((237. - v) / 13.);
            y -= brow_w * brow;
            let cheek = bell((dx.abs() - 66.) / 34.) * bell((v - 313.) / 39.);
            y += cheek * (0.059 * jaw + 1.15 * round);
            x -= cheek * dx * (0.022 * round + 0.0004 * jaw);
            let line = if u < 260. { 240. } else { 242. };
            // Cheek contraction lifts the cheek pad, lower lid and mouth corners together.
            let pad = bell((dx.abs() - 61.) / 37.) * bell((v - 287.) / 44.);
            let smile = cheeks * (1. - 0.64 * outward);
            y -= smile * (4.2 * pad + 3.2 * corner + 1.2 * cheek);
            x += dx.signum() * smile * (1.65 * corner + 1.0 * pad);
            z += 2.6 * pad * smile;
            shade *= 1. + smile * (0.046 * pad - 0.042 * corner);
            let lid = eyes * blink;
            let rel = v - line;
            let mut sample = v;
            let iris = bell(((u - 214.).abs().min((u - 307.).abs())) / 11.) * bell(rel / 5.);
            let tex_x = u - gaze * iris * (1. - blink);
            y -= eyes
                * (1. - blink)
                * (widen * bell((rel + 5.) / 5.) + 1.3 * cheeks * bell((rel - 7.) / 5.));
            if rel.abs() < 22. {
                // The upper lid covers the iris, then the lower lid rises to meet it.
                let open = 1. - 0.99 * lid;
                let delta = rel - 2. * lid;
                let target = if delta.abs() < 6. * open {
                    delta / open
                } else {
                    delta.signum() * (6. + (delta.abs() - 6. * open) * 0.68)
                };
                sample += smooth((22. - rel.abs()) / 12.) * (target - rel) * smooth(lid * 2.);
                shade *= 1. - 0.16 * lid * bell(delta / 1.65);
            }
            let lip_w = bell(dy / 6.) * arc;
            sample += if bottom { 2.1 } else { -1.3 } * lip_w * clamp(gap / 6.);
            shade *= 1. - 0.086 * outward * corner;
            project(x, y, z, tex_x, sample, [shade; 3])
        });
    }
}
fn main() -> io::Result<()> {
    let args: Vec<_> = env::args().collect();
    let tex = fs::read(&args[1])?;
    assert_eq!(tex.len(), 512 * 512 * 3);
    let mut screen = Screen {
        rgb: vec![[0.; 3]; W * W],
        depth: vec![0.; W * W],
        tex,
    };
    let mut out = Vec::with_capacity(512 * 512 * 3);
    let mut stdout = io::stdout().lock();
    for line in fs::read_to_string(&args[2])?.lines() {
        let pose: Vec<f32> = line
            .split_whitespace()
            .map(|x| x.parse().unwrap())
            .collect();
        render(&mut screen, pose.try_into().unwrap());
        screen.pixels(&mut out);
        stdout.write_all(&out)?;
    }
    Ok(())
}
