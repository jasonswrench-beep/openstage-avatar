from make_reading import KPipeline,torch,np,Path,json,wave,base
segments=[
"Peter Piper’s bold, brave brother Paul packed five fresh, vibrant pheasants before the blizzard.",
"Surely, those six sizzling sausages shouldn’t scorch on the azure stove, yet Xavier’s zealous cousin casually chose to measure the treasure anyway.",
"That thin, thirsty thief thought three thousand feathers floated north through the thick fog—while his mother, father, and brother gathered together beneath the weather.",
"Quickly! Grab the giant, jagged quartz rock and kick it across the wet grass before the young knight rings the loud gong.",
"Look at how the brown cow loiters near the moist soil, enjoying a joyful, noisy voice while the cool blue moon rises high above the bright, wide sky.",
"Zero.",
"Ahh.", "Ha, ha!", "Hmm.", "Ahem."]
if __name__=='__main__':
    out=Path('build/phrases')
    out.mkdir(parents=True,exist_ok=True)
    pipe=KPipeline(lang_code='a',repo_id='hexgrad/Kokoro-82M',device="cpu")
    torch.manual_seed(22)
    for index, line in enumerate(segments):
        text=line.replace('’',"'").replace('—',', ')
        speed=[.97,.97,.98,1.02,.97,.9,1,1.08,1,1.05][index]
        result=list(pipe(text,voice='am_michael',speed=speed,split_pattern=None))
        assert len(result)==1
        res=result[0]
        data=res.audio.detach().cpu().numpy().flatten()
        pos=1; dur=res.pred_dur.tolist(); phones=[]
        for token in res.tokens:
            syms=token.phonemes or ''
            if not syms:
                pos+=2 if token.whitespace else 0
                continue
            at=token.start_ts
            for ph in syms:
                end=at+dur[pos]/40
                phones.append(dict(ph=ph,start=round(at,5),end=round(end,5),word=token.text))
                at=end;pos+=1
            pos+=int(bool(token.whitespace))
        print(index,len(data)/24000,ascii(res.phonemes),len(dur),pos,phones[-1],flush=True)
        np.save(out/f'{index}.npy',data)
        (out/f'{index}.json').write_text(json.dumps(dict(phonemes=phones,text=line,speed=speed)),encoding='utf8')

