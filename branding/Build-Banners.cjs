// Compile the OpenStage Suite template with editable text and portable type outlines.
const fs = require('node:fs'), path = require('node:path')
const { execFileSync } = require('node:child_process')
const { createCanvas, loadImage } = require(process.env.CANVAS_PATH || '@napi-rs/canvas')
const gs = process.env.GS || 'gswin64c'
const brand = __dirname, dir = path.join(brand, 'banners')
fs.mkdirSync(dir,{recursive:true})
const master = fs.readFileSync(path.join(brand,'OpenStage_Avatar.svg'),'utf8')
const base = path.join(dir,'OpenStage_Avatar_Banner')
const template = fs.readFileSync(process.argv[2], 'utf8')
const nested = '<svg x="80" y="186" width="292" height="292" viewBox="0 0 1024 1024">' + master.slice(master.indexOf('<defs>'))
const accent = '#61EBF6'
const editable = template
  .replace(/<g id="Product_Icon">[\s\S]+?<g id="Product_Name_and_Description">/,
    '<g id="Product_Icon">\n    '+nested+'\n    <rect x="80" y="186" width="292" height="292" rx="46.765625" fill="none" stroke="'+accent+'" stroke-width="1.5" stroke-opacity=".22"/>\n  </g>\n  <g id="Product_Name_and_Description">')
  .replace(/<title id="title">.*?<\/title>/, '<title id="title">OpenStage Avatar - OpenStage Suite repository banner</title>')
  .replace(/OpenStage(?=\. Create|<\/text>)/g,'OpenStage Avatar')
  .replace('Create interactive learning experiences.', 'Turn your script into a video with a talking avatar.')
  .replace('>Create interactive learning<','>Turn your script into a video<')
  .replace('>experiences.<','>with a talking avatar.<')
  .replace('>AUTHORING<','>AVATAR VIDEO<')
  .replaceAll('fill="#B18FFC"','fill="'+accent+'"')
  .replace('stroke="#B18FFC"','stroke="'+accent+'"')
if (!editable.includes('>OpenStage Avatar</text>') || !editable.includes('id="speaker"')) throw Error('Template does not match')
fs.writeFileSync(base+'_Editable_Text.svg', editable)
fs.writeFileSync(path.join(brand,'OpenStage_Avatar_Symbol.svg'), master.replace(/  <rect id="Tile".*\/>\s*/, '').replace(' on a rounded navy tile',''))
// Convert the five lines with the same Nimbus Sans outlines used by the suite.
// PostScript receives only a fixed font selection and hex-encoded string data.
function outlines(tag,attrs,txt) {
  const a = Object.fromEntries([...attrs.matchAll(/([\w-]+)="([^"]*)"/g)].map(m=>m.slice(1)))
  if(!/^[ A-Za-z.]+$/.test(txt)) throw Error('Unexpected text')
  const font = a['font-weight']==='700' ? 'Bold' : 'Regular'
  const scale = Number(a['font-size'])/1000
  const tracking = Number(a['letter-spacing'])/scale
  const ps = '/NimbusSans-'+font+' findfont 1000 scalefont setfont\n'+
    '/n {round cvi 20 string cvs print ( ) print} bind def\n'+
    '/pt {exch n n} bind def\n'+
    '0 0 moveto <'+Buffer.from(txt).toString('hex')+'> {1 string dup 0 4 -1 roll put false charpath '+tracking+' 0 rmoveto} forall\n'+
    '{(M) print pt} {(L) print pt} {(C) print 6 array astore {n} forall} {(Z) print} pathforall quit'
  const d = execFileSync(gs,['-q','-dSAFER','-dNODISPLAY','-dBATCH','-c',ps],{encoding:'utf8', windowsHide:true}).trim()
  if(!/^[MLCZ0-9 -]+$/.test(d)) throw Error('Invalid outline '+d.slice(0,100))
  return '<g aria-label="'+txt+'" fill="'+a.fill+'"><title>'+txt+'</title><path transform="translate('+a.x+' '+a.y+') scale('+scale+' -'+scale+')" d="'+d+'"/></g>'
}
const outlined = editable.replace(/<text ([^>]+)>([^<]+)<\/text>/g,outlines)
fs.writeFileSync(base+'.svg',outlined)
async function render() {
  for (const factor of [1,2]) {
    const width = 1280*factor, height = 640*factor
    const source = outlined.replace('width="1280" height="640"', 'width="'+width+'" height="'+height+'"')
    const artwork = await loadImage(Buffer.from(source))
    const canvas = createCanvas(width,height)
    canvas.getContext('2d').drawImage(artwork,0,0)
    fs.writeFileSync(base+(factor===1?'':'_2x')+'.png', canvas.toBuffer('image/png'))
    if (factor===1) fs.writeFileSync(base+'.webp',canvas.toBuffer('image/webp',100))
  }
}
render().catch(e=>{console.error(e);process.exitCode=1})

