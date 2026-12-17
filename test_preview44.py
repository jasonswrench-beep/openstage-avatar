# SPDX-License-Identifier: Apache-2.0
"""Regression checks for uncropped presenter geometry and stock transparency."""
import json, unittest
from pathlib import Path
import numpy as np
import stage44,stock29,studio20 as studio,transparent43,avatar20

class FullPortrait(unittest.TestCase):
    def test_original_fits_at_bottom(self):
        for size in [[3584,4800],[3456,4608]]:
            points=[[0,0]]*3+[[size[0]/2,1551]]
            info=dict(size=size,scale=.55,points=points)
            (w,h,x,y),(sx,sy,ox,oy)=stage44.layout(info)
            self.assertEqual(y+h,1490)
            self.assertGreaterEqual(min(x,y,1200-x-w),30)
            self.assertLess(abs(w/h-size[0]/size[1]),.001)
            self.assertAlmostEqual(589.5*sx+ox,x+(points[3][0]+.5)*w/size[0])
            self.assertAlmostEqual(796.5*sy+oy,y+(points[3][1]+.5)*h/size[1])

    @unittest.skipUnless((stage44.ROOT/'Stage/index.json').is_file(),'Requires prepared stock cutouts')
    def test_catalog_and_thumbnail(self):
        names=stock29.read(stage44.ROOT.parent/'presenters32.json')
        self.assertEqual(len(names),15)
        for slug,row in names.items():
            with self.subTest(name=row['name']):
                folder=stage44.ROOT/'Catalog'/slug
                f=stage44.find(folder)
                self.assertEqual(studio.PRESENTERS[row['name']][1],folder)
                self.assertTrue(transparent43.check_green(row['name']))
                pixels=np.frombuffer(f.read_bytes(),np.uint8).reshape(1490,1200,4)
                alpha=pixels[:,:,3]
                self.assertFalse(alpha[:,:25].any() or alpha[:,-25:].any() or alpha[:25].any())
                self.assertGreater(int(alpha[-1,600]),220)
                thumb=avatar20.portrait(row['name'])
                self.assertEqual(thumb.getpixel((1,thumb.height-2)),stage44.BG)
                self.assertEqual(thumb.getpixel((thumb.width-2,thumb.height-2)),stage44.BG)
                self.assertIsNone(stage44.find(Path('private')/slug))

