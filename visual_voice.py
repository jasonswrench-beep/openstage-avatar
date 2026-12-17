# SPDX-License-Identifier: Apache-2.0
from make_reading import KPipeline,torch,np,Path,json,base
lines=[
  "Please watch my mouth very carefully as I speak.",
  "Every bright purple flower blooms quickly when warm sunshine hits the thick green grass.",
  "Just think about how smooth, loud, and joyful a human voice can sound—shifting easily from a quiet whisper to a booming shout.",
  "Before we move forward, notice how my upper teeth tuck onto my lower lip on words like five, velvet, and vivid.",
  "Then, watch the tip of my tongue press gently between my teeth for these three thick threads.",
  "Next, check the tight, rounded pucker on words like blue, moon, wool, and zoo, contrasted directly against the wide, open jaw drop of father, awesome, and exact.",
  "Now let's test the trickiest transitions.",
  "Measure the sharp, flared shape of judge, treasure, sunshine, and church.",
  "Watch how smoothly my lips glide through double-vowel sounds like boy, toy, cow, cloud, and bright sky.",
  "Finally, I will speed up the pace to check for lip-sync lag:",
  "pa-ta-ka, pa-ta-ka; ooh-ee, ooh-ee;",
  "Bob bought five fresh figs from the busy village market.",
  "Thank you for watching this full visual speech test."
]
voice='af_heart'
speeds=[.98,1.,.98,.98,.96,.97,.99,.96,1.,1.04,1.21,1.23,.99]
if __name__=='__main__':
    out=Path('build/visual_speech')
    out.mkdir(parents=True,exist_ok=True)
    pipe=KPipeline(lang_code='a',repo_id='hexgrad/Kokoro-82M',device='cpu')
    torch.manual_seed(67)
    for index,line in enumerate(lines):
        speed=speeds[index]
        if index==10:
            ps='pˈɑtɑkɑ, pˈɑtɑkɑ; ˈuˈi, ˈuˈi;'
            res=next(pipe.generate_from_tokens(ps,voice=voice,speed=speed))
        else:
            text=line.replace('—',', ').replace('double-vowel','double vowel').replace('lip-sync','lip sync').replace('lag:', 'lag.')
            res=next(pipe(text,voice=voice,speed=speed,split_pattern=None))
        data=res.audio.detach().cpu().numpy().flatten()
        dur=res.pred_dur.tolist(); phones=[]
        assert len(dur)==len(res.phonemes)+2,(index,len(dur),ascii(res.phonemes))
        at=max(0,dur[0]-3)/40
        labels=[]
        for token in res.tokens or []:
            labels.extend([token.text]*len(token.phonemes or ''))
            if token.whitespace:labels.append(' ')
        if index==10:
            labels=[ch for word in ps.split(' ') for ch in [word.rstrip(',;')]*(len(word)+1)]
        for j,ph in enumerate(res.phonemes):
            end=at+dur[j+1]/40
            if ph!=' ':
                phones.append(dict(ph=ph,start=round(at,5),end=round(end,5),word=labels[j]))
            at=end
        print(index,len(data)/24000,ascii(res.phonemes),flush=True)
        np.save(out/f'{index}.npy',data)
        (out/f'{index}.json').write_text(json.dumps(dict(phonemes=phones,text=line,speed=speed,voice=voice)),encoding='utf8')

