# SPDX-License-Identifier: Apache-2.0
"""Screen a portrait folder locally. Keep only overlays and small profiles."""
from pathlib import Path
from PIL import Image,ImageDraw,ImageFont
from fit08 import fit
import argparse, csv, tempfile, shutil

def screen(source,output,limit=None):
    if not source.is_dir():raise NotADirectoryError(source)
    photos=sorted(p for p in source.iterdir() if p.is_file() and p.suffix.lower() in {'.jpg','.jpeg','.png'})
    if limit is not None:
        if limit<1:raise ValueError('Limit must be positive')
        photos=photos[:limit]
    if not photos:raise ValueError('No supported portraits')
    output.mkdir(exist_ok=False,parents=True)
    try:font=ImageFont.truetype('C:/Windows/Fonts/segoeui.ttf',15)
    except OSError:font=ImageFont.load_default()
    passed=0
    with (output/'screen.csv').open('w',encoding='utf-8-sig',newline='') as f:
        rows=csv.writer(f)
        rows.writerow(['index','photo','screen','reason','left_score','right_score'])
        for i,path in enumerate(photos):
            n=i+1
            if i%12==0:
                sheet=Image.new('RGB',(1080,310*((min(12,len(photos)-i)+3)//4)),'#0c1a2e')
                draw=ImageDraw.Draw(sheet)
            x,y=i%4*270,(i%12)//4*310
            with tempfile.TemporaryDirectory() as tmp:
                try:
                    info=fit(path,tmp)
                except (ValueError,OSError,Image.DecompressionBombError) as err:
                    rows.writerow([n,path.name,'reject',str(err),'',''])
                    draw.text((x+16,y+115),'Review source photo',fill='#ffab97',font=font)
                    draw.text((x+16,y+142),'See screen.csv for reason',fill='white',font=font)
                else:
                    with Image.open(Path(tmp)/'landmarks.png') as face:
                        sheet.paste(face.resize((250,250)),(x+10,y+12))
                    for name in ['fit.json','profile.txt']:
                        shutil.copyfile(Path(tmp)/name,output/f'{n:04d}_{name}')
                    rows.writerow([n,path.name,'candidate','',*info['eye_scores']])
                    passed+=1
            draw.text((x+10,y+270),f'{n:04d}    {path.stem[:19]}',fill='#93e6d6',font=font)
            if n%12==0 or n==len(photos):sheet.save(output/f'sheet_{i//12+1:03d}.png')
    print(f'{passed} candidates from {len(photos)} portraits. Inspect each overlay before rendering.')

if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('source',type=Path)
    parser.add_argument('output',type=Path)
    parser.add_argument('--limit',type=int)
    args=parser.parse_args()
    screen(args.source,args.output,args.limit)

